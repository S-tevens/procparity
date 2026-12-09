PYTHON ?= python3

.PHONY: up eval eval-live test
up:
	docker compose up --build

eval:
	docker compose up -d --build --wait
	mkdir -p eval/results
	status=0; docker compose exec -T app python eval/run_eval.py --mode demo --output /app/var/evaluation-demo || status=$$?; \
		docker compose cp app:/app/var/evaluation-demo/. eval/results/ && exit $$status

eval-live:
	docker compose up -d --build --wait
	mkdir -p eval/results/live
	status=0; docker compose exec -T app python eval/run_eval.py --mode gemini --output /app/var/evaluation-live || status=$$?; \
		docker compose cp app:/app/var/evaluation-live/. eval/results/live/ && exit $$status

test:
	$(PYTHON) -m pytest
