# Boletins Semanais Automáticos — LCA & LCI YouTube Advisor

Este diretório armazena os relatórios semanais gerados automaticamente pelo workflow GitHub Actions [`.github/workflows/weekly_digest.yaml`](../../.github/workflows/weekly_digest.yaml) (agendado toda segunda-feira às **08:00 BRT**) ou executados manualmente via:

```bash
make weekly-report        # Modo offline/auto (usa Gemini ADK se GEMINI_API_KEY estiver configurada)
make weekly-report-live   # Coleta ao vivo no YouTube (API v3 ou RSS + legendas) + taxas BCB SGS
```

## Arquivos Gerados

- `YYYY-Www.md`: histórico imutável de cada semana ISO analisada (ex.: `2026-W49.md`).
- `latest.md`: último boletim semanal consolidado e auditado pelo *Quality Critic (LLM-as-Judge)*.
- `latest.json`: dados estruturados da semana (ofertas ranqueadas nos 4 pilares, taxas BCB SGS, lista de vídeos do YouTube e veredito do *Quality Critic*).
