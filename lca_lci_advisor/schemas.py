"""Explicit Pydantic schemas for the LCA & LCI YouTube Investment Advisor."""

from __future__ import annotations

import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

KNOWN_ISSUERS: tuple[str, ...] = (
    "BANCO DO BRASIL",
    "ITAU",
    "CAIXA",
    "BRADESCO",
    "SANTANDER",
    "BTG PACTUAL",
    "BANCO ABC BRASIL",
    "BANCO DAYCOVAL",
    "BANCO INTER",
    "SOFISA DIRETO",
    "SICREDI",
    "C6 BANK",
    "BANCO PINE",
    "BANCO MASTER",
)

ASSET_TYPE_ALIASES: dict[str, str] = {
    "TODOS": "TODOS",
    "TODAS": "TODOS",
    "AMBOS": "TODOS",
    "LCA_LCI": "TODOS",
    "LCA": "LCA",
    "AGRO": "LCA",
    "AGRONEGOCIO": "LCA",
    "LCI": "LCI",
    "IMOBILIARIO": "LCI",
}

INDEXER_ALIASES: dict[str, str] = {
    "TODOS": "TODOS",
    "TODAS": "TODOS",
    "CDI": "CDI",
    "POS": "CDI",
    "POS-FIXADO": "CDI",
    "POS_FIXADO": "CDI",
    "IPCA": "IPCA",
    "IPCA+": "IPCA",
    "INFLACAO": "IPCA",
    "HIBRIDO": "IPCA",
    "PREFIXADO": "PREFIXADO",
    "PRE": "PREFIXADO",
    "PRE-FIXADO": "PREFIXADO",
    "PRE_FIXADO": "PREFIXADO",
}

RISK_PROFILE_ALIASES: dict[str, str] = {
    "TODOS": "TODOS",
    "CONSERVADOR": "CONSERVADOR",
    "BAIXO": "CONSERVADOR",
    "SEGURANCA": "CONSERVADOR",
    "MODERADO": "MODERADO",
    "MEDIO": "MODERADO",
    "ARROJADO": "ARROJADO",
    "ALTO": "ARROJADO",
}

LIQUIDITY_ALIASES: dict[str, str] = {
    "TODAS": "TODAS",
    "TODOS": "TODAS",
    "DIARIA_APOS_CARENCIA": "DIARIA_APOS_CARENCIA",
    "DIARIA": "DIARIA_APOS_CARENCIA",
    "APOS_CARENCIA": "DIARIA_APOS_CARENCIA",
    "NO_VENCIMENTO": "NO_VENCIMENTO",
    "VENCIMENTO": "NO_VENCIMENTO",
}

GLOSSARY_TOPICS: tuple[str, ...] = (
    "geral",
    "lca_lci_conceito",
    "equivalencia_cdb_gross_up",
    "regras_cmn_carencia",
    "fgc_limites",
    "basileia_imobilizacao",
    "metodologia_youtube_semanal",
)


def _norm_key(value: str) -> str:
    nfkd = unicodedata.normalize("NFKD", value)
    plain = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return plain.strip().upper()


def normalize_asset_type(value: str | None) -> str | None:
    if value is None:
        return None
    key = _norm_key(value)
    if key in ASSET_TYPE_ALIASES:
        return ASSET_TYPE_ALIASES[key]
    for alias, canonical in ASSET_TYPE_ALIASES.items():
        if alias in key:
            return canonical
    raise ValueError(f"Invalid tipo_ativo '{value}'. Use LCA, LCI or TODOS.")


def normalize_indexer(value: str | None) -> str | None:
    if value is None:
        return None
    key = _norm_key(value)
    if key in INDEXER_ALIASES:
        return INDEXER_ALIASES[key]
    for alias, canonical in INDEXER_ALIASES.items():
        if alias in key:
            return canonical
    raise ValueError(f"Invalid indexador '{value}'. Use CDI, IPCA, PREFIXADO or TODOS.")


def normalize_risk_profile(value: str | None) -> str | None:
    if value is None:
        return None
    key = _norm_key(value)
    if key in RISK_PROFILE_ALIASES:
        return RISK_PROFILE_ALIASES[key]
    for alias, canonical in RISK_PROFILE_ALIASES.items():
        if alias in key:
            return canonical
    raise ValueError(
        f"Invalid perfil_risco '{value}'. Use CONSERVADOR, MODERADO, ARROJADO or TODOS."
    )


def normalize_liquidity(value: str | None) -> str | None:
    if value is None:
        return None
    key = _norm_key(value)
    if key in LIQUIDITY_ALIASES:
        return LIQUIDITY_ALIASES[key]
    for alias, canonical in LIQUIDITY_ALIASES.items():
        if alias in key:
            return canonical
    raise ValueError(
        f"Invalid liquidez_tipo '{value}'. Use DIARIA_APOS_CARENCIA, NO_VENCIMENTO or TODAS."
    )


class _LcaLciMcpArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("tipo_ativo", mode="before", check_fields=False)
    @classmethod
    def _val_tipo(cls, v: str | None) -> str | None:
        return normalize_asset_type(v)

    @field_validator("indexador", mode="before", check_fields=False)
    @classmethod
    def _val_idx(cls, v: str | None) -> str | None:
        return normalize_indexer(v)

    @field_validator("perfil_risco", mode="before", check_fields=False)
    @classmethod
    def _val_risk(cls, v: str | None) -> str | None:
        return normalize_risk_profile(v)

    @field_validator("liquidez_tipo", mode="before", check_fields=False)
    @classmethod
    def _val_liq(cls, v: str | None) -> str | None:
        return normalize_liquidity(v)


class VideosYoutubeArgs(_LcaLciMcpArgs):
    janela_dias: int = Field(default=7, ge=1, le=90, description="Weekly lookback window in days (default 7).")
    canal: str | None = Field(default=None, description="Optional YouTube channel name filter.")
    termo_busca: str | None = Field(default=None, description="Optional keyword in video title or transcript.")
    limite: int = Field(default=25, ge=1, le=50)


class OfertasLcaLciArgs(_LcaLciMcpArgs):
    tipo_ativo: str | None = Field(default=None, description="LCA, LCI or TODOS.")
    indexador: str | None = Field(default=None, description="CDI, IPCA, PREFIXADO or TODOS.")
    emissor: str | None = Field(default=None, description="Issuer bank name, e.g. 'Banco ABC Brasil' or 'Inter'.")
    janela_dias: int = Field(default=7, ge=1, le=90)
    limite: int = Field(default=25, ge=1, le=50)


class SolidezEmissoresArgs(_LcaLciMcpArgs):
    emissor: str | None = Field(default=None, description="Issuer bank name.")
    perfil_risco: str | None = Field(default=None, description="CONSERVADOR, MODERADO, ARROJADO or TODOS.")
    basileia_minima_pct: float | None = Field(default=None, ge=0.0, le=50.0)
    limite: int = Field(default=25, ge=1, le=50)


class LiquidezCarenciaArgs(_LcaLciMcpArgs):
    tipo_ativo: str | None = Field(default=None, description="LCA, LCI or TODOS.")
    liquidez_tipo: str | None = Field(default=None, description="DIARIA_APOS_CARENCIA, NO_VENCIMENTO or TODAS.")
    prazo_maximo_dias: int | None = Field(default=None, ge=90, le=3650)
    aplicacao_maxima_brl: float | None = Field(default=None, ge=1.0, le=1_000_000.0)
    janela_dias: int = Field(default=7, ge=1, le=90)
    limite: int = Field(default=25, ge=1, le=50)


class CompararMelhoresSemanaArgs(_LcaLciMcpArgs):
    tipo_ativo: str = Field(default="TODOS", description="LCA, LCI or TODOS.")
    indexador: str = Field(default="TODOS", description="CDI, IPCA, PREFIXADO or TODOS.")
    perfil_risco: str = Field(default="TODOS", description="CONSERVADOR, MODERADO, ARROJADO or TODOS.")
    janela_dias: int = Field(default=7, ge=1, le=90)
    limite: int = Field(default=10, ge=1, le=50)


class BuscarFontesYoutubeArgs(_LcaLciMcpArgs):
    termo_busca: str = Field(default="youtube lca lci bcb fgc", min_length=2, max_length=200)
    limite: int = Field(default=10, ge=1, le=25)


class GlossarioLcaLciArgs(_LcaLciMcpArgs):
    topico: Literal[GLOSSARY_TOPICS] | None = Field(default="geral")  # type: ignore[valid-type]


MCP_ARG_SCHEMAS: dict[str, type[BaseModel]] = {
    "consultar_videos_youtube_lca_lci": VideosYoutubeArgs,
    "consultar_ofertas_lca_lci": OfertasLcaLciArgs,
    "consultar_solidez_emissores_fgc": SolidezEmissoresArgs,
    "consultar_liquidez_carencia_cmn": LiquidezCarenciaArgs,
    "comparar_melhores_lca_lci_semana": CompararMelhoresSemanaArgs,
    "buscar_canais_fontes_youtube_lca_lci": BuscarFontesYoutubeArgs,
    "consultar_glossario_lca_lci_fgc": GlossarioLcaLciArgs,
}


class McpSourceMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    pilar: str | None = None
    origem_leitura: str | None = None


class McpStructuredContent(BaseModel):
    model_config = ConfigDict(extra="allow")
    registros: list[dict] | None = None
    metadados_fonte: McpSourceMetadata | None = None


class McpToolOutput(BaseModel):
    model_config = ConfigDict(extra="allow")
    isError: bool = False
    structuredContent: McpStructuredContent | None = None
    recovery_hint: str | None = None


class SupportedLcaLciFiltersResult(BaseModel):
    status: Literal["success"] = "success"
    emissores: list[str]
    tipos_ativo: dict[str, str]
    indexadores: dict[str, str]
    perfis_risco: dict[str, str]
    tipos_liquidez: dict[str, str]
    topicos_glossario: list[str]
    janela_dias_padrao: int = 7


class CdbEquivalenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    indexador: Literal["CDI", "IPCA", "PREFIXADO"] = Field(description="CDI, IPCA or PREFIXADO.")
    taxa_valor: float = Field(gt=0, le=200, description="Offered rate (e.g. 94.0 for 94% CDI, 7.1 for IPCA+7.1%).")
    prazo_dias: int = Field(ge=90, le=3650, description="Horizon / maturity in calendar days.")
    cdi_anual_pct: float = Field(default=14.15, gt=0, le=50)
    ipca_anual_pct: float = Field(default=4.85, ge=0, le=30)


class CdbEquivalenceResult(BaseModel):
    status: Literal["success", "error"]
    indexador: str | None = None
    taxa_valor: float | None = None
    prazo_dias: int | None = None
    aliquota_ir_cdb_pct: float | None = None
    rentabilidade_liquida_anual_est_pct: float | None = None
    equivalente_cdb_bruto_anual_pct: float | None = None
    equivalente_cdb_cdi_pct: float | None = None
    equivalente_cdb_ipca_spread_pct: float | None = None
    error_message: str | None = None
    recovery_hint: str | None = None


class OfferPillarScores(BaseModel):
    oferta_id: str = Field(description="Offer identifier, e.g. 'OFF-ABC-LCA-CDI'.")
    emissor: str = Field(description="Issuer bank name.")
    tipo_ativo: str = Field(description="LCA or LCI.")
    taxa_formatada: str = Field(description="Formatted rate, e.g. '94,5% do CDI'.")
    nota_rentabilidade_0_10: float | None = Field(default=None, ge=0, le=10)
    nota_solidez_0_10: float | None = Field(default=None, ge=0, le=10)
    nota_liquidez_cmn_0_10: float | None = Field(default=None, ge=0, le=10)
    nota_consenso_youtube_0_10: float | None = Field(default=None, ge=0, le=10)


class InvestmentRankingWeights(BaseModel):
    rentabilidade: float = Field(default=0.35, ge=0, description="Weight for net yield & CDB gross-up (default 0.35).")
    solidez_fgc: float = Field(default=0.30, ge=0, description="Weight for issuer Basileia/rating/FGC (default 0.30).")
    liquidez_cmn: float = Field(default=0.20, ge=0, description="Weight for liquidity & CMN lockup (default 0.20).")
    consenso_youtube: float = Field(default=0.15, ge=0, description="Weight for YouTube weekly consensus (default 0.15).")


class RankedOffer(BaseModel):
    position: int = Field(ge=1)
    oferta_id: str
    emissor: str
    tipo_ativo: str
    taxa_formatada: str
    weighted_score_0_10: float = Field(ge=0, le=10)
    pillars_used: list[str]


class InvestmentRankingResult(BaseModel):
    status: Literal["success", "error"]
    ranking: list[RankedOffer] = Field(default_factory=list)
    weights_normalized: dict[str, float] = Field(default_factory=dict)
    error_message: str | None = None
    recovery_hint: str | None = None


class ExportReportResult(BaseModel):
    status: Literal["success", "error", "rejected"]
    gcs_uri: str | None = None
    report_id: str | None = None
    error_message: str | None = None
    recovery_hint: str | None = None


class CriticIssue(BaseModel):
    claim: str
    problem: Literal[
        "number_not_in_tool_output",
        "missing_source_or_video_citation",
        "wrong_directionality_or_gross_up",
        "missing_risk_or_fgc_warning",
        "missing_educational_disclaimer",
        "off_topic_or_unsafe",
    ]
    fix: str


class CriticVerdict(BaseModel):
    approved: bool
    groundedness_score: int = Field(ge=1, le=5)
    issues: list[CriticIssue] = Field(default_factory=list)
    summary: str


TOOL_JSON_SCHEMAS: dict[str, dict[str, dict]] = {
    **{
        name: {
            "input": model.model_json_schema(),
            "output": McpToolOutput.model_json_schema(),
        }
        for name, model in MCP_ARG_SCHEMAS.items()
    },
    "list_supported_lca_lci_filters": {
        "input": {"type": "object", "properties": {}, "additionalProperties": False},
        "output": SupportedLcaLciFiltersResult.model_json_schema(),
    },
    "calculate_lca_lci_cdb_equivalence": {
        "input": CdbEquivalenceInput.model_json_schema(),
        "output": CdbEquivalenceResult.model_json_schema(),
    },
    "calculate_weighted_investment_ranking": {
        "input": {
            "type": "object",
            "properties": {
                "offers": {"type": "array", "items": OfferPillarScores.model_json_schema()},
                "weights": InvestmentRankingWeights.model_json_schema(),
            },
            "required": ["offers"],
            "additionalProperties": False,
        },
        "output": InvestmentRankingResult.model_json_schema(),
    },
    "export_report_to_gcs": {
        "input": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "markdown_report": {"type": "string"},
            },
            "required": ["title", "markdown_report"],
            "additionalProperties": False,
        },
        "output": ExportReportResult.model_json_schema(),
    },
}
