# LCA & LCI YouTube Investment Advisor — AI Coding Agent Instructions

This is a standalone Python 3.11+ **Google ADK 2.x + Model Context Protocol (MCP)** multi-agent project modeled after `bacen-financial-advisor`, specialized in **weekly analysis of Brazilian YouTube fixed-income videos** to identify, score, and audit the best **LCA (Letra de Crédito do Agronegócio)** and **LCI (Letra de Crédito Imobiliário)** investments across 4 pillars.

## 1. Environment & Commands

Always execute Python, pytest, ruff, and ADK commands through the local virtual environment `.venv`:

- **Run all offline unit & MCP tests**:
  ```bash
  .venv/bin/python3 -m pytest tests/unit -q
  PYTHONPATH=mcp_youtube_lca_lci .venv/bin/python3 -m pytest mcp_youtube_lca_lci/tests -q
  ```
  *(or `make test`)*
- **Run static lint checks**:
  ```bash
  .venv/bin/python3 -m ruff check lca_lci_advisor mcp_youtube_lca_lci tests scripts deployment
  ```
  *(or `make lint`)*
- **Generate the weekly LCA/LCI digest (`reports/weekly/`)**:
  ```bash
  make weekly-report
  # or live YouTube + BCB SGS fetch:
  make weekly-report-live
  ```
- **Start local MCP server (`18081`) + Executive Web UI (`/app` on `18000`) + ADK Dev UI (`/dev-ui` on `18000`)**:
  ```bash
  bash scripts/start_local.sh
  ```
  *(or `make ui`)*

## 2. Project Architecture

- `lca_lci_advisor/`: Multi-agent ADK 2.x package (`lca_lci_coordinator` -> `knowledge_agent`, `quick_data_agent`, and 4-stage `report_pipeline`: `youtube_data_collector` -> `fixed_income_analyst` [Gemini Pro] -> `quality_critic` [LLM-as-Judge] -> `report_publisher`).
- `lca_lci_advisor/plugins/`: Defense-in-depth plugins (`ObservabilityPlugin` first, `GuardrailsPlugin`, `ToolGuardPlugin`, `MemoryPlugin`).
- `lca_lci_advisor/pii.py`: Regex + Google Cloud DLP redaction of CPF, CNPJ, credit cards, phone numbers, and emails before logs and Memory Bank.
- `mcp_youtube_lca_lci/`: Stateless `StreamableHTTP` (`/mcp`) FastAPI + `MCPServer` + **Polars** in-memory engine serving 7 tools across the 4 LCA/LCI pillars:
  1. Weekly YouTube Videos & Transcripts (`consultar_videos_youtube_lca_lci`)
  2. Net Yield & CDB Tax Gross-Up (`consultar_ofertas_lca_lci`)
  3. Issuer Financial Health, Basileia & FGC (`consultar_solidez_emissores_fgc`)
  4. CMN 5.119/2024 Lockup & Liquidity (`consultar_liquidez_carencia_cmn`)
  + Consolidated 4-Pillar Ranking (`comparar_melhores_lca_lci_semana`), Sources Catalog (`buscar_canais_fontes_youtube_lca_lci`), and Regulatory Glossary (`consultar_glossario_lca_lci_fgc`).
- `scripts/run_weekly_digest.py` & `.github/workflows/weekly_digest.yaml`: Automated weekly execution (every Monday 08:00 BRT) saving audited digests to `reports/weekly/`.
- `.ui/`: Executive End-User Web UI (`/app`) that hides intermediate drafts and raw `CriticVerdict` JSON behind an audit badge and collapsible drawer.

## 3. Guardrails for Future Edits

- Never commit or hardcode API keys (`GEMINI_API_KEY`, `YOUTUBE_API_KEY`) or `.env` secrets.
- Keep `ObservabilityPlugin()` as the **first** plugin in `lca_lci_advisor/agent.py` (ADK stops at the first plugin returning a value).
- Keep `_NO_TRANSFER = {"disallow_transfer_to_parent": True, "disallow_transfer_to_peers": True}` on every specialist sub-agent so only `lca_lci_coordinator` routes.
- Whenever adding or modifying an MCP tool in `mcp_youtube_lca_lci/src/api/mcp_server.py`, update its Pydantic input schema in `lca_lci_advisor/schemas.py` (`MCP_ARG_SCHEMAS` and `TOOL_JSON_SCHEMAS`) and run `make test`.
- Never remove the educational/CVM compliance disclaimer or FGC/credit-risk checks from prompts and `quality_critic`.
