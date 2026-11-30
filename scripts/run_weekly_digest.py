"""Automated weekly runner that analyzes Brazilian YouTube videos for top LCA & LCI investments.

Supports two execution modes:
- ``agent``: starts the local MCP server (if needed) and runs the full 4-stage Google ADK
  multi-agent pipeline (youtube_data_collector -> fixed_income_analyst [Gemini Pro] ->
  quality_critic [LLM-as-Judge] -> report_publisher).
- ``mcp-only``: runs the 4-pillar Polars MCP engine directly without requiring LLM credentials
  (used in offline CI/tests or before GEMINI_API_KEY is configured).
- ``auto`` (default): selects ``agent`` when GEMINI_API_KEY or Vertex AI credentials are
  configured, otherwise falls back cleanly to ``mcp-only``.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MCP_DIR = ROOT / "mcp_youtube_lca_lci"
for p in (str(ROOT), str(MCP_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _has_llm_credentials() -> bool:
    if os.getenv("GEMINI_API_KEY"):
        return True
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    return bool(use_vertex and os.getenv("GOOGLE_CLOUD_PROJECT"))


def _iso_week_label(today: dt.date | None = None) -> str:
    ref = today or dt.date.today()
    iso = ref.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def build_deterministic_markdown_digest(
    *,
    week_label: str,
    janela_dias: int,
    tipo_ativo: str,
    indexador: str,
    perfil_risco: str,
    ranking_res: dict[str, Any],
    videos_res: dict[str, Any],
) -> str:
    """Formats a grounded Markdown weekly digest directly from the 4-pillar MCP tool outputs."""
    stats = ranking_res.get("estatisticas_agregadas", {})
    macro = stats.get("referencia_macro_bcb", {})
    meta = ranking_res.get("metadados_fonte", {})
    offers = ranking_res.get("registros", [])
    videos = videos_res.get("registros", [])

    lines: list[str] = [
        f"# Boletim Semanal LCA & LCI — Semana {week_label}",
        "",
        f"> **Janela analisada:** últimos {janela_dias} dias | **Tipo:** `{tipo_ativo}` | "
        f"**Indexador:** `{indexador}` | **Perfil:** `{perfil_risco}` | "
        f"**Origem dos dados:** `{meta.get('origem_leitura', 'desconhecida')}`",
        "",
        "## 1. Resumo Executivo",
        "",
        ranking_res.get("resumo_executivo", "Sem resumo disponível."),
        "",
        (
            f"**Referências Macro (BCB SGS):** Selic `{macro.get('selic_anual_pct', 'N/D')}% a.a.` · "
            f"CDI `{macro.get('cdi_anual_pct', 'N/D')}% a.a.` · "
            f"IPCA 12m `{macro.get('ipca_12m_pct', 'N/D')}%`"
        ),
        "",
        "## 2. Ranking Consolidado dos 4 Pilares (Melhores LCAs e LCIs da Semana)",
        "",
        "| # | Ativo | Emissor | Taxa Anunciada | Equiv. CDB (% CDI) | Líq. Anual Est. | Prazo / Carência | Liquidez | Basileia / Rating | Menções YT | Score (0–10) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    for row in offers:
        lines.append(
            f"| {row.get('posicao_ranking')} | **{row.get('tipo_ativo')}** | {row.get('emissor')} | "
            f"{row.get('taxa_formatada')} | **{row.get('equivalente_cdb_cdi_pct')}%** | "
            f"{row.get('rentabilidade_liquida_anual_est_pct')}% a.a. | "
            f"{row.get('prazo_dias')}d / {row.get('carencia_dias')}d | "
            f"{row.get('liquidez_tipo')} | "
            f"{row.get('indice_basileia_pct')}% ({row.get('rating_credito')}) | "
            f"{row.get('mencoes_videos_semana')}x | **{row.get('score_consolidado_lca_lci_0_10')}** |"
        )

    lines.extend(
        [
            "",
            "## 3. Alertas de Risco de Emissor & FGC",
            "",
        ]
    )
    risky = [
        o for o in offers if o.get("perfil_risco_emissor") == "ARROJADO" or float(o.get("indice_basileia_pct", 15)) < 13.5
    ]
    if risky:
        for o in risky:
            lines.append(
                f"- **{o['tipo_ativo']} {o['emissor']} ({o['taxa_formatada']})**: "
                f"Basileia `{o['indice_basileia_pct']}%`, Rating `{o['rating_credito']}`. "
                f"{o.get('alerta_risco', '')}"
            )
    else:
        lines.append(
            "- Nenhuma oferta de perfil arrojado (Basileia < 13,5%) presente no recorte atual."
        )
    lines.append(
        "- **Lembrete FGC**: cobertura de até **R$ 250.000,00** por CPF/conglomerado financeiro "
        "(incluindo juros acumulados até o vencimento), com teto global de **R$ 1.000.000,00** a cada 4 anos."
    )

    lines.extend(
        [
            "",
            "## 4. Vídeos do YouTube Analisados na Semana",
            "",
            "| Data | Canal | Título do Vídeo | Ofertas Citadas | Link |",
            "|---|---|---|---|---|",
        ]
    )
    for v in videos:
        lines.append(
            f"| {v.get('data_publicacao')} | {v.get('canal_youtube')} | "
            f"{str(v.get('titulo_video', '')).replace('|', '/')} | "
            f"{v.get('ofertas_citadas_count', 0)} | [Assistir]({v.get('url_video')}) |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "**Aviso Educacional (Compliance CVM):** Este boletim tem caráter estritamente "
            "informativo e educacional, consolidando dados públicos extraídos de vídeos do YouTube "
            "e referências do BCB/FGC. Não constitui consultoria ou recomendação individualizada "
            "de valores mobiliários nos termos da Resolução CVM nº 20/2021. Taxas e disponibilidade "
            "de LCAs e LCIs variam diariamente nas corretoras e bancos.",
            "",
        ]
    )
    return "\n".join(lines)


def _start_local_mcp_server(port: int) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["PYTHONPATH"] = str(MCP_DIR)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    import httpx

    health_url = f"http://127.0.0.1:{port}/healthz"
    for _ in range(30):
        try:
            r = httpx.get(health_url, timeout=1.0)
            if r.status_code == 200:
                return proc
        except Exception:  # noqa: BLE001
            time.sleep(0.3)
    proc.terminate()
    raise RuntimeError(f"Local MCP server failed to become healthy on {health_url}")


async def _run_full_adk_pipeline(
    *,
    janela_dias: int,
    tipo_ativo: str,
    indexador: str,
    perfil_risco: str,
) -> tuple[str, dict[str, Any] | None]:
    """Runs the 4-stage Google ADK multi-agent pipeline and returns (final_report, critic_verdict)."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    from lca_lci_advisor.agent import app

    session_service = InMemorySessionService()
    runner = Runner(app=app, session_service=session_service)
    session = await session_service.create_session(app_name=app.name, user_id="weekly_scheduler")

    prompt = (
        f"Gere o Boletim Semanal completo dos melhores investimentos em LCA e LCI no mercado "
        f"brasileiro analisando os vídeos do YouTube dos últimos {janela_dias} dias. "
        f"Filtros: tipo_ativo={tipo_ativo}, indexador={indexador}, perfil_risco={perfil_risco}. "
        f"Cruze os 4 pilares (Radar YouTube, Rentabilidade Líquida/Gross-Up CDB, Solidez/Basileia/FGC "
        f"e Liquidez/Carência CMN 5.119/2024), destaque alertas de risco e cite todos os vídeos analisados."
    )

    final_report = ""
    critic_verdict: dict[str, Any] | None = None
    async for event in runner.run_async(
        user_id="weekly_scheduler",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.actions and event.actions.state_delta:
            if "critic_verdict" in event.actions.state_delta:
                critic_verdict = event.actions.state_delta["critic_verdict"]
            if "final_report" in event.actions.state_delta:
                final_report = str(event.actions.state_delta["final_report"])
        if event.author == "report_publisher" and event.content and event.content.parts:
            text = "\n".join(p.text for p in event.content.parts if p.text and not p.thought).strip()
            if text:
                final_report = text

    return final_report, critic_verdict


async def generate_weekly_digest(
    *,
    janela_dias: int = 7,
    tipo_ativo: str = "TODOS",
    indexador: str = "TODOS",
    perfil_risco: str = "TODOS",
    output_dir: Path = ROOT / "reports" / "weekly",
    mode: str = "auto",
) -> dict[str, Any]:
    """Executes the weekly analysis and persists Markdown + JSON artifacts."""
    from src.application.lca_lci_service import lca_lci_service

    week_label = _iso_week_label()
    effective_mode = (
        ("agent" if _has_llm_credentials() else "mcp-only") if mode == "auto" else mode
    )

    ranking_res = await lca_lci_service.comparar_melhores_lca_lci_semana(
        tipo_ativo=tipo_ativo,
        indexador=indexador,
        perfil_risco=perfil_risco,
        janela_dias=janela_dias,
        limite=12,
    )
    videos_res = await lca_lci_service.consultar_videos_youtube_lca_lci(
        janela_dias=janela_dias, limite=25
    )

    critic_verdict: dict[str, Any] | None = None
    markdown_report = ""

    if effective_mode == "agent":
        mcp_proc: subprocess.Popen[str] | None = None
        if not os.getenv("LCA_LCI_MCP_URL"):
            port = int(os.getenv("MCP_PORT", "18081"))
            mcp_proc = _start_local_mcp_server(port)
            os.environ["LCA_LCI_MCP_URL"] = f"http://127.0.0.1:{port}/mcp"
        try:
            markdown_report, critic_verdict = await _run_full_adk_pipeline(
                janela_dias=janela_dias,
                tipo_ativo=tipo_ativo,
                indexador=indexador,
                perfil_risco=perfil_risco,
            )
        finally:
            if mcp_proc is not None:
                mcp_proc.terminate()
                mcp_proc.wait(timeout=5)

    if not markdown_report.strip():
        effective_mode = "mcp-only"
        markdown_report = build_deterministic_markdown_digest(
            week_label=week_label,
            janela_dias=janela_dias,
            tipo_ativo=tipo_ativo,
            indexador=indexador,
            perfil_risco=perfil_risco,
            ranking_res=ranking_res,
            videos_res=videos_res,
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    weekly_md = output_dir / f"{week_label}.md"
    latest_md = output_dir / "latest.md"
    latest_json = output_dir / "latest.json"

    weekly_md.write_text(markdown_report, encoding="utf-8")
    latest_md.write_text(markdown_report, encoding="utf-8")

    payload = {
        "week_label": week_label,
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "execution_mode": effective_mode,
        "filters": {
            "janela_dias": janela_dias,
            "tipo_ativo": tipo_ativo,
            "indexador": indexador,
            "perfil_risco": perfil_risco,
        },
        "critic_verdict": critic_verdict,
        "ranking": ranking_res,
        "videos": videos_res,
    }
    latest_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "week_label": week_label,
        "execution_mode": effective_mode,
        "weekly_md": str(weekly_md),
        "latest_md": str(latest_md),
        "latest_json": str(latest_json),
        "total_offers": len(ranking_res.get("registros", [])),
        "total_videos": len(videos_res.get("registros", [])),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run weekly YouTube LCA & LCI multi-agent investment digest."
    )
    parser.add_argument("--janela-dias", type=int, default=7)
    parser.add_argument("--tipo-ativo", default="TODOS")
    parser.add_argument("--indexador", default="TODOS")
    parser.add_argument("--perfil-risco", default="TODOS")
    parser.add_argument("--output-dir", default=str(ROOT / "reports" / "weekly"))
    parser.add_argument("--mode", choices=["auto", "agent", "mcp-only"], default="auto")
    args = parser.parse_args()

    result = asyncio.run(
        generate_weekly_digest(
            janela_dias=args.janela_dias,
            tipo_ativo=args.tipo_ativo,
            indexador=args.indexador,
            perfil_risco=args.perfil_risco,
            output_dir=Path(args.output_dir),
            mode=args.mode,
        )
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
