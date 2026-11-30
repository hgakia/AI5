import json
from typing import Any

from mcp.server.mcpserver import MCPServer

from src.application.lca_lci_service import lca_lci_service
from src.core.observability import ObservabilityMiddleware
from src.domain.glossary import get_glossary_content
from src.infrastructure.fallback_seed import CURATED_YOUTUBE_SOURCES

mcp = MCPServer(
    name="mcp-youtube-lca-lci",
    instructions=(
        "Servidor MCP especialista na análise semanal de vídeos do YouTube brasileiro sobre "
        "investimentos em LCA (Letra de Crédito do Agronegócio) e LCI (Letra de Crédito Imobiliário), "
        "cruzando os 4 pilares: (1) Coleta Semanal de Vídeos/Transcrições YouTube, (2) Rentabilidade "
        "Líquida e Equivalência CDB via Gross-Up de IR + BCB SGS, (3) Solidez do Emissor (Basileia, "
        "Imobilização, Rating e FGC) e (4) Liquidez & Carência Regulatória (Resolução CMN 5.119/2024)."
    ),
    middleware=[ObservabilityMiddleware()],
)


@mcp.tool(
    name="consultar_videos_youtube_lca_lci",
    description=(
        "Pilar 1 — Consulta os vídeos brasileiros publicados no YouTube sobre LCA e LCI na janela "
        "semanal escolhida (padrão 7 dias), retornando título, canal, data de publicação, "
        "visualizações, resumo de transcrição e link direto. Filtra por janela_dias (1-90), "
        "canal e termo_busca."
    ),
)
async def consultar_videos_youtube_lca_lci(
    janela_dias: int = 7,
    canal: str | None = None,
    termo_busca: str | None = None,
    limite: int = 25,
) -> dict[str, Any]:
    return await lca_lci_service.consultar_videos_youtube_lca_lci(
        janela_dias=janela_dias,
        canal=canal,
        termo_busca=termo_busca,
        limite=limite,
    )


@mcp.tool(
    name="consultar_ofertas_lca_lci",
    description=(
        "Pilar 2 — Consulta as ofertas de LCA e LCI extraídas dos vídeos do YouTube com cálculo "
        "automático de rentabilidade líquida anual estimada e Equivalência CDB (Gross-Up de IR "
        "pela tabela regressiva) usando taxas CDI/IPCA do BCB SGS. Filtra por tipo_ativo (LCA, LCI, TODOS), "
        "indexador (CDI, IPCA, PREFIXADO, TODOS), emissor e janela_dias."
    ),
)
async def consultar_ofertas_lca_lci(
    tipo_ativo: str | None = None,
    indexador: str | None = None,
    emissor: str | None = None,
    janela_dias: int = 7,
    limite: int = 25,
) -> dict[str, Any]:
    return await lca_lci_service.consultar_ofertas_lca_lci(
        tipo_ativo=tipo_ativo,
        indexador=indexador,
        emissor=emissor,
        janela_dias=janela_dias,
        limite=limite,
    )


@mcp.tool(
    name="consultar_solidez_emissores_fgc",
    description=(
        "Pilar 3 — Consulta indicadores de solidez financeira dos bancos emissores de LCA e LCI "
        "(Índice de Basileia %, Índice de Imobilização %, Rating de Crédito, lucro recente, "
        "cobertura FGC de R$ 250 mil/CPF e alertas de risco). Filtra por emissor, perfil_risco "
        "(CONSERVADOR, MODERADO, ARROJADO, TODOS) e basileia_minima_pct."
    ),
)
async def consultar_solidez_emissores_fgc(
    emissor: str | None = None,
    perfil_risco: str | None = None,
    basileia_minima_pct: float | None = None,
    limite: int = 25,
) -> dict[str, Any]:
    return await lca_lci_service.consultar_solidez_emissores_fgc(
        emissor=emissor,
        perfil_risco=perfil_risco,
        basileia_minima_pct=basileia_minima_pct,
        limite=limite,
    )


@mcp.tool(
    name="consultar_liquidez_carencia_cmn",
    description=(
        "Pilar 4 — Consulta prazo de vencimento, carência mínima legal (Resolução CMN 5.119/2024: "
        "270 dias LCA / 365 dias LCI), liquidez após carência (DIARIA_APOS_CARENCIA ou NO_VENCIMENTO), "
        "aplicação mínima (R$) e plataformas/corretoras onde os títulos são distribuídos."
    ),
)
async def consultar_liquidez_carencia_cmn(
    tipo_ativo: str | None = None,
    liquidez_tipo: str | None = None,
    prazo_maximo_dias: int | None = None,
    aplicacao_maxima_brl: float | None = None,
    janela_dias: int = 7,
    limite: int = 25,
) -> dict[str, Any]:
    return await lca_lci_service.consultar_liquidez_carencia_cmn(
        tipo_ativo=tipo_ativo,
        liquidez_tipo=liquidez_tipo,
        prazo_maximo_dias=prazo_maximo_dias,
        aplicacao_maxima_brl=aplicacao_maxima_brl,
        janela_dias=janela_dias,
        limite=limite,
    )


@mcp.tool(
    name="comparar_melhores_lca_lci_semana",
    description=(
        "Ranking Consolidado dos 4 Pilares — Cruza em memória todas as ofertas de LCA e LCI citadas "
        "nos vídeos do YouTube da semana com Rentabilidade Líquida/Gross-Up CDB (35%), Solidez/Basileia/FGC "
        "(30%), Liquidez/Carência CMN (20%) e Consenso/Recência no YouTube (15%), gerando Score de 0 a 10."
    ),
)
async def comparar_melhores_lca_lci_semana(
    tipo_ativo: str = "TODOS",
    indexador: str = "TODOS",
    perfil_risco: str = "TODOS",
    janela_dias: int = 7,
    limite: int = 10,
) -> dict[str, Any]:
    return await lca_lci_service.comparar_melhores_lca_lci_semana(
        tipo_ativo=tipo_ativo,
        indexador=indexador,
        perfil_risco=perfil_risco,
        janela_dias=janela_dias,
        limite=limite,
    )


@mcp.tool(
    name="buscar_canais_fontes_youtube_lca_lci",
    description=(
        "Lista os canais brasileiros curados de YouTube monitorados semanalmente, os endpoints oficiais "
        "do BCB SGS (Selic 432, CDI 4389, IPCA 13522) e as referências oficiais do IF.data e FGC."
    ),
)
async def buscar_canais_fontes_youtube_lca_lci(
    termo_busca: str = "youtube lca lci bcb fgc",
    limite: int = 10,
) -> dict[str, Any]:
    return await lca_lci_service.buscar_canais_fontes_youtube_lca_lci(
        termo_busca=termo_busca,
        limite=limite,
    )


@mcp.tool(
    name="consultar_glossario_lca_lci_fgc",
    description=(
        "Consulta o glossário regulatório e financeiro de LCA/LCI no Brasil: isenção de IR, "
        "cálculo de equivalência CDB (gross-up), Resolução CMN 5.119/2024 (carência e lastro), "
        "limites do FGC, Índice de Basileia/Imobilização e metodologia do radar semanal YouTube. "
        "Tópicos: 'geral', 'lca_lci_conceito', 'equivalencia_cdb_gross_up', 'regras_cmn_carencia', "
        "'fgc_limites', 'basileia_imobilizacao', 'metodologia_youtube_semanal'."
    ),
)
async def consultar_glossario_lca_lci_fgc(
    topico: str | None = "geral",
) -> dict[str, Any]:
    return await lca_lci_service.consultar_glossario_lca_lci_fgc(topico=topico)


@mcp.resource(
    "lca-lci://glossario/regulatorio",
    name="Glossário Regulatório LCA & LCI (CMN 5.119, FGC, Basileia & Gross-Up IR)",
    description="Regras de isenção de IR, carência CMN, garantias do FGC e fórmulas de gross-up CDB.",
    mime_type="application/json",
)
def resource_glossario_lca_lci() -> str:
    return json.dumps(get_glossary_content("geral"), ensure_ascii=False, indent=2)


@mcp.resource(
    "lca-lci://catalogo/fontes",
    name="Catálogo de Canais YouTube BR & Séries BCB SGS",
    description="Fontes semanais de vídeos do YouTube, séries BCB SGS (Selic/CDI/IPCA) e IF.data.",
    mime_type="application/json",
)
def resource_catalogo_fontes() -> str:
    return json.dumps(CURATED_YOUTUBE_SOURCES, ensure_ascii=False, indent=2)
