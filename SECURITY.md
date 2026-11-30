# Security & Compliance Policy — LCA & LCI YouTube Investment Advisor

## Security Design Matrix

| Area | Control |
|---|---|
| **Zero Hardcoded Secrets** | `GEMINI_API_KEY`, `YOUTUBE_API_KEY` and `LCA_LCI_MCP_URL` are resolved via environment variables locally, GitHub Actions Secrets in weekly cron jobs, or Google Secret Manager (`lca-lci-mcp-url`) in managed GCP runtime. Local overrides (`LCA_LCI_MCP_URL`, `MCP_ID_TOKEN`) are ignored when `K_SERVICE` or `GOOGLE_CLOUD_AGENT_ENGINE_ID` is set. |
| **Service-to-Service Auth** | Private Cloud Run MCP service (`--no-allow-unauthenticated`) authenticated with cached Google-signed OIDC ID tokens scoped to the service URL audience. |
| **Prompt & Output Guardrails** | `GuardrailsPlugin` screens every user prompt and model response using deterministic injection/leak rules plus optional **Google Cloud Model Armor** (`SanitizeUserPrompt` / `SanitizeModelResponse`). |
| **Tool Input/Output Safety** | `ToolGuardPlugin` enforces strict Pydantic validation (`extra="forbid"`) before network calls and attaches safe `recovery_hint` instructions on empty or failed responses so the LLM never fabricates yields, Basileia ratios, or YouTube videos. |
| **Human-in-the-Loop (HITL)** | `export_report_to_gcs` is wrapped with `require_confirmation=True` and attached exclusively to `lca_lci_coordinator`. |
| **PII & Investor Privacy (LGPD)** | `pii.py` scrubs Brazilian CPF, CNPJ, credit card numbers, phone numbers, and emails via local regex + optional Cloud Sensitive Data Protection (DLP) before structured logging and before long-term Memory Bank storage. |
| **Telemetry Privacy** | Prompts, model answers, and raw tool payloads are excluded from OpenTelemetry spans (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`). |
| **Financial Regulatory Compliance (CVM / FGC / CMN)** | `CONSTITUTION` and `quality_critic` enforce an explicit educational/informational scope (not individualized investment advice under CVM Resolution nº 20/2021), verify FGC limits (R$ 250k per CPF/conglomerate, R$ 1M cap every 4 years), and flag outlier yields from lower-solvency issuers. |
