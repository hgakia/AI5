"""Local deterministic function tools used by the LCA & LCI analysis and reporting agents."""

from __future__ import annotations

import datetime as dt
import logging
import re
import uuid

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext
from pydantic import ValidationError

from ..config import get_settings
from ..observability.tracing import get_tracer
from ..pii import redact
from ..schemas import (
    ASSET_TYPE_ALIASES,
    GLOSSARY_TOPICS,
    INDEXER_ALIASES,
    KNOWN_ISSUERS,
    LIQUIDITY_ALIASES,
    RISK_PROFILE_ALIASES,
    CdbEquivalenceInput,
    CdbEquivalenceResult,
    ExportReportResult,
    InvestmentRankingResult,
    InvestmentRankingWeights,
    OfferPillarScores,
    RankedOffer,
    SupportedLcaLciFiltersResult,
    normalize_indexer,
)

logger = logging.getLogger(__name__)
_MAX_REPORT_CHARS = 200_000


def _ir_rate_for_days(prazo_dias: int) -> float:
    if prazo_dias <= 180:
        return 0.225
    if prazo_dias <= 360:
        return 0.200
    if prazo_dias <= 720:
        return 0.175
    return 0.150


def _compound_gross_up(net_annual_pct: float, prazo_dias: int, ir_rate: float) -> float:
    years = max(prazo_dias / 365.0, 1.0 / 365.0)
    net_factor = (1.0 + net_annual_pct / 100.0) ** years
    gross_gain = (net_factor - 1.0) / (1.0 - ir_rate)
    return ((1.0 + gross_gain) ** (1.0 / years) - 1.0) * 100.0


def list_supported_lca_lci_filters() -> dict:
    """Lists all filter vocabularies accepted by the YouTube LCA & LCI MCP tools."""
    return SupportedLcaLciFiltersResult(
        emissores=list(KNOWN_ISSUERS),
        tipos_ativo=ASSET_TYPE_ALIASES,
        indexadores=INDEXER_ALIASES,
        perfis_risco=RISK_PROFILE_ALIASES,
        tipos_liquidez=LIQUIDITY_ALIASES,
        topicos_glossario=list(GLOSSARY_TOPICS),
        janela_dias_padrao=7,
    ).model_dump()


def calculate_lca_lci_cdb_equivalence(
    indexador: str,
    taxa_valor: float,
    prazo_dias: int,
    cdi_anual_pct: float = 14.15,
    ipca_anual_pct: float = 4.85,
) -> dict:
    """Computes exact IR-exempt LCA/LCI net yield and equivalent taxed CDB rate (gross-up).

    Supports ``CDI`` (e.g. 93.5 for 93.5% CDI), ``IPCA`` (e.g. 7.15 for IPCA+7.15% a.a.) and
    ``PREFIXADO`` (e.g. 12.85 for 12.85% a.a.) using Brazil's progressive fixed-income IR table.
    """
    try:
        idx = normalize_indexer(indexador)
        if idx not in ("CDI", "IPCA", "PREFIXADO"):
            raise ValueError("indexador must be CDI, IPCA or PREFIXADO.")
        inp = CdbEquivalenceInput(
            indexador=idx,  # type: ignore[arg-type]
            taxa_valor=taxa_valor,
            prazo_dias=prazo_dias,
            cdi_anual_pct=cdi_anual_pct,
            ipca_anual_pct=ipca_anual_pct,
        )
    except (ValidationError, ValueError) as exc:
        return CdbEquivalenceResult(
            status="error",
            error_message=f"Invalid gross-up input: {exc}",
            recovery_hint=(
                "Pass indexador in {'CDI', 'IPCA', 'PREFIXADO'}, taxa_valor > 0 and prazo_dias >= 90."
            ),
        ).model_dump()

    ir_rate = _ir_rate_for_days(inp.prazo_dias)
    if inp.indexador == "CDI":
        net_annual = (inp.taxa_valor / 100.0) * inp.cdi_anual_pct
        eq_cdb_cdi = inp.taxa_valor / (1.0 - ir_rate)
        eq_cdb_annual = (eq_cdb_cdi / 100.0) * inp.cdi_anual_pct
        eq_ipca_spread = None
    elif inp.indexador == "IPCA":
        net_annual = (
            (1.0 + inp.ipca_anual_pct / 100.0) * (1.0 + inp.taxa_valor / 100.0) - 1.0
        ) * 100.0
        eq_cdb_annual = _compound_gross_up(net_annual, inp.prazo_dias, ir_rate)
        eq_cdb_cdi = (eq_cdb_annual / inp.cdi_anual_pct) * 100.0
        eq_ipca_spread = (
            (1.0 + eq_cdb_annual / 100.0) / (1.0 + inp.ipca_anual_pct / 100.0) - 1.0
        ) * 100.0
    else:
        net_annual = inp.taxa_valor
        eq_cdb_annual = _compound_gross_up(net_annual, inp.prazo_dias, ir_rate)
        eq_cdb_cdi = (eq_cdb_annual / inp.cdi_anual_pct) * 100.0
        eq_ipca_spread = None

    with get_tracer().start_as_current_span("lca_lci.tool.calculate_cdb_equivalence"):
        return CdbEquivalenceResult(
            status="success",
            indexador=inp.indexador,
            taxa_valor=round(inp.taxa_valor, 2),
            prazo_dias=inp.prazo_dias,
            aliquota_ir_cdb_pct=round(ir_rate * 100.0, 1),
            rentabilidade_liquida_anual_est_pct=round(net_annual, 2),
            equivalente_cdb_bruto_anual_pct=round(eq_cdb_annual, 2),
            equivalente_cdb_cdi_pct=round(eq_cdb_cdi, 2),
            equivalente_cdb_ipca_spread_pct=(
                round(eq_ipca_spread, 2) if eq_ipca_spread is not None else None
            ),
        ).model_dump()


def calculate_weighted_investment_ranking(
    offers: list[OfferPillarScores],
    weights: InvestmentRankingWeights | None = None,
) -> dict:
    """Ranks LCA & LCI offers with custom weights across the 4 analytical pillars.

    Default weights: rentabilidade 35%, solidez_fgc 30%, liquidez_cmn 20%, consenso_youtube 15%.
    """
    try:
        parsed_offers = [
            o if isinstance(o, OfferPillarScores) else OfferPillarScores.model_validate(o)
            for o in offers
        ]
        w = (
            weights
            if isinstance(weights, InvestmentRankingWeights)
            else InvestmentRankingWeights.model_validate(weights or {})
        )
    except ValidationError as exc:
        return InvestmentRankingResult(
            status="error",
            error_message=f"Invalid input: {exc.errors()[0]['msg']}",
            recovery_hint=(
                "Pass verbatim 0-10 pillar scores from comparar_melhores_lca_lci_semana: "
                "nota_rentabilidade_0_10, nota_solidez_0_10, nota_liquidez_cmn_0_10, nota_consenso_youtube_0_10."
            ),
        ).model_dump()

    if not parsed_offers:
        return InvestmentRankingResult(
            status="error",
            error_message="No offers provided.",
            recovery_hint="Call comparar_melhores_lca_lci_semana first and pass its records.",
        ).model_dump()

    total = w.rentabilidade + w.solidez_fgc + w.liquidez_cmn + w.consenso_youtube
    if total <= 0:
        return InvestmentRankingResult(
            status="error",
            error_message="All weights are zero.",
            recovery_hint="Provide at least one positive weight.",
        ).model_dump()

    norm = {
        "rentabilidade": w.rentabilidade / total,
        "solidez_fgc": w.solidez_fgc / total,
        "liquidez_cmn": w.liquidez_cmn / total,
        "consenso_youtube": w.consenso_youtube / total,
    }

    scored: list[tuple[OfferPillarScores, float, list[str]]] = []
    for item in parsed_offers:
        pillars = {
            "rentabilidade": item.nota_rentabilidade_0_10,
            "solidez_fgc": item.nota_solidez_0_10,
            "liquidez_cmn": item.nota_liquidez_cmn_0_10,
            "consenso_youtube": item.nota_consenso_youtube_0_10,
        }
        available = {k: v for k, v in pillars.items() if v is not None and norm[k] > 0}
        if not available:
            continue
        weight_sum = sum(norm[k] for k in available)
        score = sum(v * norm[k] for k, v in available.items()) / weight_sum
        scored.append((item, round(score, 2), sorted(available)))

    if not scored:
        return InvestmentRankingResult(
            status="error",
            error_message="No offer has scores for the selected weights.",
            recovery_hint="Fetch 4-pillar scores via comparar_melhores_lca_lci_semana first.",
        ).model_dump()

    scored.sort(key=lambda t: t[1], reverse=True)
    ranking = [
        RankedOffer(
            position=idx + 1,
            oferta_id=item.oferta_id,
            emissor=item.emissor.upper(),
            tipo_ativo=item.tipo_ativo.upper(),
            taxa_formatada=item.taxa_formatada,
            weighted_score_0_10=score,
            pillars_used=used,
        )
        for idx, (item, score, used) in enumerate(scored)
    ]
    with get_tracer().start_as_current_span("lca_lci.tool.calculate_weighted_investment_ranking"):
        return InvestmentRankingResult(
            status="success",
            ranking=ranking,
            weights_normalized={k: round(v, 3) for k, v in norm.items()},
        ).model_dump()


def export_report_to_gcs(title: str, markdown_report: str, tool_context: ToolContext) -> dict:
    """Publishes the final, critic-approved LCA/LCI weekly Markdown report to Cloud Storage (HITL)."""
    settings = get_settings()
    if not settings.reports_bucket:
        return ExportReportResult(
            status="error",
            error_message="REPORTS_BUCKET is not configured.",
            recovery_hint="Tell the user export is unavailable in this local environment and keep the report inline.",
        ).model_dump()
    if not title.strip() or not markdown_report.strip():
        return ExportReportResult(
            status="error",
            error_message="Empty title or report.",
            recovery_hint="Pass non-empty title and markdown_report.",
        ).model_dump()
    if len(markdown_report) > _MAX_REPORT_CHARS:
        return ExportReportResult(
            status="error",
            error_message="Report too large.",
            recovery_hint="Summarize below 200,000 chars.",
        ).model_dump()

    report_id = f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    user_id = re.sub(
        r"[^A-Za-z0-9_-]", "_", getattr(tool_context, "user_id", None) or "anonymous"
    )[:64]
    blob_name = f"lca_lci_weekly_reports/{user_id}/{report_id}.md"
    body = f"# {title}\n\n{markdown_report}\n"
    try:
        from google.cloud import storage

        blob = (
            storage.Client(project=settings.project_id)
            .bucket(settings.reports_bucket)
            .blob(blob_name)
        )
        blob.metadata = {"title": redact(title) or "", "report_id": report_id}
        blob.upload_from_string(redact(body) or "", content_type="text/markdown; charset=utf-8")
    except Exception as exc:  # noqa: BLE001
        logger.error("lca_lci_report_export_failed", extra={"report_id": report_id, "error": str(exc)})
        return ExportReportResult(
            status="error",
            report_id=report_id,
            error_message=f"Upload failed: {exc}",
            recovery_hint="Show the report inline and tell the user export failed.",
        ).model_dump()

    uri = f"gs://{settings.reports_bucket}/{blob_name}"
    tool_context.state["last_report_uri"] = uri
    return ExportReportResult(status="success", gcs_uri=uri, report_id=report_id).model_dump()


list_supported_lca_lci_filters_tool = FunctionTool(list_supported_lca_lci_filters)
calculate_lca_lci_cdb_equivalence_tool = FunctionTool(calculate_lca_lci_cdb_equivalence)
calculate_weighted_investment_ranking_tool = FunctionTool(calculate_weighted_investment_ranking)
export_report_to_gcs_tool = FunctionTool(export_report_to_gcs, require_confirmation=True)
