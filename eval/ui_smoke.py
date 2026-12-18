"""Browser smoke test: start a sample in the UI, open every review step, accept, and fetch the bundle.

    pip install "playwright>=1.45,<2" && python -m playwright install --with-deps chromium
    python eval/ui_smoke.py            # against http://127.0.0.1:8501, or set PROCPARITY_URL

Fails on any page error or console error, so a broken script or a missing asset shows up in CI.
"""
import io
import os
import re
import sys
import zipfile

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("PROCPARITY_URL", "http://127.0.0.1:8501").rstrip("/")
SAMPLE = os.getenv("PROCPARITY_UI_SAMPLE", "half_cent_fee")
REVIEWER = "UI smoke reviewer"


def step(nav, name):
    button = nav.get_by_role("button", name=re.compile(rf"^{re.escape(name)}"))
    button.click()
    expect(button).to_have_attribute("aria-current", "step")


def main():
    problems = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda exc: problems.append(f"page error: {exc}"))
        page.on("console", lambda message: problems.append(f"console: {message.text}") if message.type == "error" else None)
        page.set_default_timeout(15_000)

        page.goto(BASE)
        expect(page.get_by_role("heading", name="Does the Python do what the SQL did?")).to_be_visible()

        # Start a prepared run of one sample, without mutation testing to keep CI quick.
        page.locator("#new").click()
        page.locator(f'input[name="sample"][value="{SAMPLE}"]').check()
        page.locator("#mode-demo").check()
        page.locator("#mutations").uncheck()
        page.locator("#start").click()
        nav = page.get_by_role("navigation", name="Review steps")
        expect(nav).to_be_visible(timeout=120_000)
        print("Run finished and the review opened.")

        step(nav, "Code")
        expect(page.locator(".code-panel.sql")).to_be_visible()
        expect(page.locator(".code-panel.py")).to_be_visible()

        step(nav, "Tests")
        rows = page.locator("table tbody tr")
        expect(rows.first).to_be_visible()
        page.locator(".record-toggle summary").first.click()
        expect(page.locator(".record-row").first).to_be_visible()
        print(f"Tests step lists {rows.count()} rows; a full record opens.")

        step(nav, "Differences")
        expect(page.get_by_role("heading", name="Where the Python and the SQL disagree")).to_be_visible()
        if page.locator(".diff-case").count():
            expect(page.locator(".why")).to_be_visible()
            print("Differences step shows a likely cause.")

        step(nav, "How it got here")
        expect(page.get_by_role("heading", name=re.compile("How the Python got here"))).to_be_visible()

        step(nav, "Decision")
        page.locator("#reviewer").fill(REVIEWER)
        for box in page.locator('.flag input[type="checkbox"]').all():
            box.check()
        accept = page.get_by_role("button", name="Accept this Python")
        expect(accept).to_be_enabled()
        accept.click()
        expect(page.locator("#run-view").get_by_text(f"Accepted by {REVIEWER}").first).to_be_visible()
        print("Accepted from the Decision step.")

        link = page.locator('a[href*="/export?format=md"]')
        expect(link).to_be_visible()
        response = page.request.get(BASE + link.get_attribute("href"))
        assert response.ok, f"bundle download returned HTTP {response.status}"
        names = set(zipfile.ZipFile(io.BytesIO(response.body())).namelist())
        expected = {"evidence.md", "release.json", "cases.json", f"{SAMPLE}_migrated.py", f"test_{SAMPLE}_parity.py"}
        assert expected <= names, f"bundle is missing {sorted(expected - names)}"
        print(f"Bundle downloads with {len(names)} files.")

        ref = page.locator("#run-view .run-head .run-ref").first.inner_text().strip()
        assert len(ref) == 7, f"run ID should be 7 characters, got {ref!r}"
        search = page.locator("#run-search")
        search.fill(f'decided-by:"{REVIEWER}" is:accepted')
        expect(page.locator("#runs .run-link").first).to_contain_text(ref)
        search.fill(ref)
        expect(page.locator("#runs .run-link")).to_have_count(1)
        search.fill("reviewer:nobody-has-this-name")
        expect(page.locator("#runs .empty-history")).to_contain_text("reviewer is")
        search.fill("")
        print(f"Search finds run {ref} by ID and by who decided it.")

        page.goto(BASE + "/?page=repos")
        page.locator("#repo-url").fill("https://github.com/S-tevens/procparity")
        page.get_by_role("button", name="Scan repository").click()
        expect(page.locator(".repo-table")).to_be_visible(timeout=60_000)
        row = page.locator(".repo-table tr", has_text="split_units")
        row.locator('input[type="checkbox"]').check()
        page.locator("#repo-mode").select_option("demo")
        page.get_by_role("button", name="Migrate selected").click()
        row = page.locator(".repo-table tr", has_text="split_units")
        expect(row.get_by_role("button", name="Waiting for a decision")).to_be_visible(timeout=60_000)
        row.get_by_role("button", name="Waiting for a decision").click()
        page.locator("#reviewer").fill(REVIEWER)
        for box in page.locator('.flag input[type="checkbox"]').all():
            box.check()
        page.get_by_role("button", name="Accept this Python").click()
        expect(page.locator("#run-view").get_by_text(f"Accepted by {REVIEWER}").first).to_be_visible()
        page.locator(".people").get_by_role("button", name=re.compile("split_units.sql")).click()
        expect(page.locator(".repo-tree").get_by_role("button", name="split_units_migrated.py")).to_be_visible()
        patch = page.request.get(BASE + page.locator('a[href$="/patch"]').get_attribute("href"))
        assert patch.ok and "split_units_migrated.py" in patch.text(), "repository patch is missing the accepted routine"
        print("Repository import: scanned, migrated split_units, accepted it, and the patch includes it.")

        page.goto(BASE + "/safety")
        expect(page.get_by_role("heading", name="How we keep generated code safe")).to_be_visible()
        browser.close()

    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("UI smoke: started a run, opened every step, accepted and downloaded the bundle.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
