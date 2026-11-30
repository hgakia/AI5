"""Response entities shared by every YouTube LCA/LCI MCP tool (wire contract)."""

from typing import Any

from pydantic import BaseModel, Field


class FonteMetadados(BaseModel):
    """Provenance metadata for the YouTube / BCB SGS / FGC data source behind a response."""

    pilar: str = Field(description="LCA/LCI analytical pillar that was queried")
    url_fonte_principal: str = Field(
        description="Primary API / feed / regulatory URL backing this pillar"
    )
    origem_leitura: str = Field(
        description=(
            "Effective data origin: 'http_youtube_api_v3', 'http_youtube_rss', "
            "'http_bcb_sgs', 'cache_ram_http', 'fallback_seed_ram' or 'memoria_interna'"
        )
    )
    filtros_aplicados: dict[str, Any] = Field(default_factory=dict)
    total_registros_encontrados: int = Field(description="Total rows matched before pagination")
    registros_retornados: int = Field(description="Rows returned in this response")


class RespostaPadraoLcaLci(BaseModel):
    """Standard JSON output of every YouTube LCA/LCI MCP tool."""

    resumo_executivo: str = Field(
        description="Direct analytical summary answering the query with the main highlights"
    )
    estatisticas_agregadas: dict[str, Any] = Field(
        description="Consolidated metrics (averages, top offers, macro rates, risk summary)"
    )
    registros: list[dict[str, Any]] = Field(
        description="Main filtered and sorted rows (limited to 25-50 rows)"
    )
    tabela_markdown: str = Field(
        description="Markdown table ready to be shown to the user"
    )
    metadados_fonte: FonteMetadados = Field(
        description="Source metadata, in-memory cache state and applied filters"
    )
