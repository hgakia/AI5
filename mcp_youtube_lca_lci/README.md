# MCP YouTube LCA & LCI Server (`mcp_youtube_lca_lci`)

Servidor **Model Context Protocol (MCP)** (`StreamableHTTP /mcp` + **Polars** em RAM) que expõe **7 ferramentas tipadas** cobrindo os **4 Pilares de Análise Semanal de LCA & LCI** a partir de vídeos brasileiros do YouTube e referências do Banco Central (BCB SGS / IF.data) e FGC:

1. `consultar_videos_youtube_lca_lci` — Pilar 1: Vídeos semanais do YouTube (API v3 / RSS + legendas PT-BR).
2. `consultar_ofertas_lca_lci` — Pilar 2: Ofertas LCA/LCI extraídas + cálculo exato de equivalência CDB (Gross-Up de IR).
3. `consultar_solidez_emissores_fgc` — Pilar 3: Índice de Basileia, Imobilização, rating, lucro e cobertura FGC.
4. `consultar_liquidez_carencia_cmn` — Pilar 4: Prazo, carência mínima legal (CMN 5.119/2024), liquidez pós-carência e aplicação mínima.
5. `comparar_melhores_lca_lci_semana` — Join dos 4 pilares em Polars com Score Consolidado (0 a 10).
6. `buscar_canais_fontes_youtube_lca_lci` — Catálogo de canais monitorados e APIs oficiais do BCB SGS.
7. `consultar_glossario_lca_lci_fgc` — Glossário regulatório LCA/LCI, CMN 5.119, FGC, Basileia e Gross-Up IR.

## Execução Local

```bash
PYTHONPATH=mcp_youtube_lca_lci .venv/bin/python3 -m uvicorn src.main:app --host 127.0.0.1 --port 18081
curl -fsS http://127.0.0.1:18081/healthz
```
