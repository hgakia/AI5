PROJECT_ID ?= nprod-demo
REGION     ?= us-central1
PY         ?= .venv/bin/python3
GCLOUD     ?= gcloud

.PHONY: install lint test mcp-test mcp-run ui weekly-report weekly-report-live mcp-deploy eval adk-eval playground playground-otel run deploy adk-deploy deploy-test destroy

install:            ## Create venv and install deps
	uv venv .venv --python 3.12 && uv pip install --python $(PY) -e ".[dev]"

lint:               ## Static checks (ADK agents + YouTube/LCA-LCI MCP server + scripts + tests)
	$(PY) -m ruff check lca_lci_advisor mcp_youtube_lca_lci tests scripts deployment

test:               ## Unit tests (offline: ADK agents + YouTube/LCA-LCI MCP server)
	$(PY) -m pytest tests/unit -q
	PYTHONPATH=mcp_youtube_lca_lci $(PY) -m pytest mcp_youtube_lca_lci/tests -q

mcp-test:           ## Run YouTube/LCA-LCI MCP server unit & StreamableHTTP tests
	PYTHONPATH=mcp_youtube_lca_lci $(PY) -m pytest mcp_youtube_lca_lci/tests -v

mcp-run:            ## Start local YouTube/LCA-LCI MCP server on http://127.0.0.1:18081/mcp
	PYTHONPATH=mcp_youtube_lca_lci $(PY) -m uvicorn src.main:app --host 0.0.0.0 --port 18081

ui:                 ## Start MCP server + Executive End-User UI (/app) + ADK Dev UI (/dev-ui)
	bash scripts/start_local.sh

weekly-report:      ## Run weekly LCA & LCI YouTube analysis (auto mode: ADK if key/ADC available, else deterministic MCP)
	PYTHONPATH=mcp_youtube_lca_lci:. $(PY) scripts/run_weekly_digest.py --janela-dias 7

weekly-report-live: ## Run weekly LCA & LCI analysis fetching live YouTube videos + BCB SGS macro rates
	ENABLE_LIVE_HTTP_FETCH=true PYTHONPATH=mcp_youtube_lca_lci:. $(PY) scripts/run_weekly_digest.py --janela-dias 7

mcp-deploy:         ## Deploy/update the YouTube LCA/LCI MCP server on Cloud Run
	PROJECT_ID=$(PROJECT_ID) REGION=$(REGION) GCLOUD=$(GCLOUD) bash mcp_youtube_lca_lci/scripts/deploy_cloud_run.sh

eval:               ## Golden-dataset evaluation (Gemini + live MCP)
	$(PY) -m pytest tests/eval -m eval -q

adk-eval:           ## Golden-dataset evaluation via ADK CLI
	.venv/bin/adk eval lca_lci_advisor tests/eval/data/lca_lci_golden.evalset.json --config_file_path tests/eval/data/test_config.json

playground:         ## ADK dev UI with persistent local sessions + memory
	.venv/bin/adk web --session_service_uri sqlite:///.adk/sessions.db .

playground-otel:    ## Same, exporting OpenTelemetry traces + logs to Google Cloud Observability
	.venv/bin/adk web --otel_to_cloud --session_service_uri sqlite:///.adk/sessions.db .

run:                ## CLI chat
	.venv/bin/adk run lca_lci_advisor

deploy:             ## Deploy/update on Agent Runtime (Gemini Enterprise Agent Platform)
	GOOGLE_CLOUD_PROJECT=$(PROJECT_ID) $(PY) deployment/deploy.py

adk-deploy:         ## Deploy via ADK CLI (`adk deploy agent_engine`)
	.venv/bin/adk deploy agent_engine --project=$(PROJECT_ID) --region=$(REGION) --staging_bucket=gs://$(PROJECT_ID)-lca-lci-advisor-staging --display_name=lca-lci-youtube-advisor lca_lci_advisor

deploy-test:        ## Smoke-test the deployed agent
	GOOGLE_CLOUD_PROJECT=$(PROJECT_ID) $(PY) deployment/deploy.py --test "Quais são as melhores LCAs e LCIs desta semana segundo os vídeos do YouTube?"

destroy:            ## Delete the Agent Runtime instance
	GOOGLE_CLOUD_PROJECT=$(PROJECT_ID) $(PY) deployment/deploy.py --delete
