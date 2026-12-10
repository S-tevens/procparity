const byId = (id) => document.getElementById(id);
const runButton = byId("run");
const accept = byId("accept");
const download = byId("download");
const progress = byId("progress");
let current;

async function request(path, payload) {
  const response = await fetch(path, payload ? {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  } : undefined);
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Request failed.");
  return body;
}

function card(title, value, detail, kind) {
  const element = document.createElement("article");
  element.className = `proof ${kind}`;
  for (const [tag, text] of [["h3", title], ["strong", value ?? "—"], ["p", detail]]) {
    const child = document.createElement(tag);
    child.textContent = text;
    element.append(child);
  }
  return element;
}

function show(result) {
  const repaired = result.tests.find((row) => row.args[0] === "0.10");
  const baseline = result.baseline_tests.find((row) => row.id === repaired.id);
  const held = result.tests.filter((row) => row.group === "B");
  const passed = result.tests.filter((row) => row.passed).length;
  byId("comparison").replaceChildren(
    card("Original PostgreSQL", repaired.expected.result, "What the routine charges today.", "sql"),
    card("One-shot Python", baseline.actual.result, baseline.passed ? "Same as the original." : "Different from the original: a cent lost on every tie.", `py ${baseline.passed ? "same" : "differ"}`),
    card("Corrected Python", repaired.actual.result, repaired.passed ? "Same as the original." : "Still different from the original.", `py ${repaired.passed ? "same" : "differ"}`),
  );
  const heldPassed = held.filter((row) => row.passed).length;
  byId("gate").textContent = passed === result.tests.length
    ? `The corrected Python gave the same result as PostgreSQL on all ${result.tests.length} tests, including ${heldPassed} of ${held.length} that were kept back while it was written.`
    : `${result.tests.length - passed} of ${result.tests.length} tests still differ, so it cannot be accepted.`;
  accept.disabled = !held.length || passed !== result.tests.length || result.flags.some((flag) => flag.required);
  byId("results").hidden = false;
}

async function waitForRun(id) {
  for (let attempt = 0; attempt < 90; attempt++) {
    const record = await request(`/api/runs/${id}`);
    if (record.state === "complete") return record;
    if (record.state === "failed") throw new Error(record.error);
    progress.textContent = record.stage;
    await new Promise((resolve) => setTimeout(resolve, 750));
  }
  throw new Error("The run is taking longer than expected. Open the workspace to follow it.");
}

runButton.addEventListener("click", async () => {
  runButton.disabled = true;
  download.hidden = true;
  byId("results").hidden = true;
  progress.textContent = "Running both versions on PostgreSQL…";
  try {
    const created = await request("/api/runs", { sample_id: "half_cent_fee", mode: "demo", mutations: false });
    current = await waitForRun(created.id);
    byId("open-run").href = `/?run=${current.id}&view=impact`;
    show(current.result);
    progress.textContent = "Done. Both versions ran on a real PostgreSQL database.";
  } catch (error) {
    progress.textContent = error.message;
  } finally {
    runButton.disabled = false;
  }
});

accept.addEventListener("click", async () => {
  accept.disabled = true;
  runButton.disabled = true;
  try {
    await request(`/api/runs/${current.id}/review`, { action: "accept", revision: current.result.revision });
    byId("gate").textContent = "Accepted. The evidence download has the SQL, the Python and every test, so anyone can replay it.";
    download.href = `/api/runs/${current.id}/export?format=md`;
    download.hidden = false;
  } catch (error) {
    byId("gate").textContent = error.message;
    accept.disabled = false;
  } finally {
    runButton.disabled = false;
  }
});
