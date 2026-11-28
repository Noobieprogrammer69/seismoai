PYTHON := .venv/bin/python
export NEXT_TELEMETRY_DISABLED := 1
export OMP_NUM_THREADS := 2
export MKL_NUM_THREADS := 2
export OPENBLAS_NUM_THREADS := 2
.PHONY: setup bootstrap dev data-sync data-history data-status features train-baseline train-ml train-dl train backtest forecast evaluate test test-docker test-e2e lint status worker stations backup build research-v2 checkpoint
setup:
	./scripts/setup.sh
bootstrap:
	$(PYTHON) -m seismoai.cli bootstrap
dev:
	./scripts/dev.sh
data-sync:
	$(PYTHON) -m seismoai.cli sync
data-history:
	$(PYTHON) -m seismoai.cli sync --start 1900-01-01
data-status status:
	$(PYTHON) -m seismoai.cli status
features:
	$(PYTHON) -m seismoai.cli features
train-baseline:
	$(PYTHON) -m seismoai.cli train --mode baseline
train-ml:
	$(PYTHON) -m seismoai.cli train --mode ml
train-dl:
	$(PYTHON) -m seismoai.cli train --mode dl
train:
	$(PYTHON) -m seismoai.cli train --mode all
backtest:
	$(PYTHON) -m seismoai.cli backtest
forecast:
	$(PYTHON) -m seismoai.cli forecast
evaluate:
	$(PYTHON) -m seismoai.cli evaluate
worker:
	$(PYTHON) -m seismoai.cli scheduler
stations:
	$(PYTHON) -m seismoai.cli stations
backup:
	$(PYTHON) -m seismoai.cli backup
research-v2:
	$(PYTHON) -m seismoai.cli research-v2 --benchmark --repeats 128
checkpoint:
	$(PYTHON) scripts/checkpoint_source.py "Verified SeismoAI source milestone"
test-docker:
	docker compose run --rm --no-deps --volume "$(CURDIR):/workspace" --workdir /workspace api python -m pytest -q
test:
	$(PYTHON) -m pytest -q
test-e2e:
	npm run test:e2e --prefix apps/web
lint:
	.venv/bin/ruff check seismoai tests scripts infrastructure/migrations
	npm run lint --prefix apps/web
	npm run typecheck --prefix apps/web
build:
	npm run build --prefix apps/web

.PHONY: geology
geology:
	$(PYTHON) scripts/acquire_geology.py

.PHONY: global-sync global-history global-layers
global-sync:
	$(PYTHON) -m seismoai.cli global-sync
global-history:
	$(PYTHON) -m seismoai.cli global-history --start 1970 --max-records 30000
global-layers:
	$(PYTHON) scripts/acquire_global_layers.py

.PHONY: geology-europe
geology-europe:
	$(PYTHON) scripts/acquire_efsm20.py

.PHONY: competition-register competition-issue competition-evaluate
competition-register:
	$(PYTHON) -m seismoai.cli competition-register
competition-issue:
	$(PYTHON) -m seismoai.cli competition-issue
competition-evaluate:
	$(PYTHON) -m seismoai.cli competition-evaluate

# Private development control center; no production dependencies or startup service.
.PHONY: office-setup office office-status office-stop office-open office-doctor office-dry-run office-integrate-plan office-integrate-codex office-observe office-observer-status office-observer-stop team-status team-next team-review team-resume team-pause team-run team-stop team-install-plan team-install-codex
office-setup:
	npm ci --prefix tools/agent-office --ignore-scripts --omit=optional --no-fund --no-audit
office:
	$(PYTHON) -m scripts.office start
office-status:
	$(PYTHON) -m scripts.office status
office-stop:
	$(PYTHON) -m scripts.office stop
office-open:
	$(PYTHON) -m scripts.office open
office-doctor:
	$(PYTHON) -m scripts.office doctor
office-dry-run:
	$(PYTHON) -m scripts.office dry-run
office-integrate-plan:
	$(PYTHON) -m scripts.configure_office
office-integrate-codex:
	$(PYTHON) -m scripts.configure_office --apply
office-observe:
	install -d -m 700 .local/agent-office
	docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office up -d
office-observer-status:
	docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office ps
office-observer-stop:
	docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office down
team-status:
	$(PYTHON) -m scripts.team init
	$(PYTHON) -m scripts.team status
team-next:
	$(PYTHON) -m scripts.team next
team-review:
	$(PYTHON) -m scripts.team $(if $(TASK),history $(TASK),reviews)
team-resume:
	$(PYTHON) -m scripts.team resume
	$(PYTHON) -m scripts.team status
team-pause:
	$(PYTHON) -m scripts.team pause
team-run:
	$(PYTHON) -m scripts.team run $(TASK)
team-stop:
	$(PYTHON) -m scripts.team stop $(TASK)
team-install-plan:
	$(PYTHON) -m scripts.install_team_agents
team-install-codex:
	$(PYTHON) -m scripts.install_team_agents --apply
