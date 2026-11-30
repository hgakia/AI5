"""Polars in-memory service implementing the 4 pillars of the YouTube LCA & LCI Advisor."""

from __future__ import annotations

from typing import Any

import polars as pl

from src.config import settings
from src.domain.entities import FonteMetadados, RespostaPadraoLcaLci
from src.domain.glossary import get_glossary_content
from src.domain.normalizer import (
    normalize_asset_type,
    normalize_indexer,
    normalize_issuer,
    normalize_liquidity,
    normalize_risk_profile,
)
from src.infrastructure.youtube_bcb_client import youtube_bcb_client


def _clamp_limit(limite: int | None) -> int:
    if limite is None or limite <= 0:
        return settings.default_max_rows
    return min(limite, settings.max_allowed_rows)


def _records_to_markdown_table(records: list[dict[str, Any]], max_rows: int = 15) -> str:
    if not records:
        return "_Nenhum registro encontrado para os filtros informados._"
    sample = records[:max_rows]
    headers = list(sample[0].keys())
    header_line = "| " + " | ".join(headers) + " |"
    separator_line = "| " + " | ".join(["---"] * len(headers)) + " |"
    body_lines = []
    for row in sample:
        vals = [str(row.get(h, "")).replace("\n", " ").replace("|", "/") for h in headers]
        body_lines.append("| " + " | ".join(vals) + " |")
    return "\n".join([header_line, separator_line, *body_lines])


class LcaLciService:
    """Orchestrates in-memory (Polars) queries across the 4 LCA & LCI YouTube pillars:

    1. Coleta Semanal de Vídeos do YouTube & Transcrições (Radar de Mercado)
    2. Rentabilidade Líquida & Equivalência CDB (Gross-Up de IR + BCB SGS)
    3. Solidez do Emissor, Índice de Basileia & Cobertura FGC
    4. Liquidez, Carência Regulatória (CMN 5.119/2024) & Condições Comerciais
    5. Ranking Consolidado 4 Pilares (Join em memória com Score 0-10)
    """

    async def consultar_videos_youtube_lca_lci(
        self,
        janela_dias: int = 7,
        canal: str | None = None,
        termo_busca: str | None = None,
        limite: int = 25,
    ) -> dict[str, Any]:
        videos_df, _, macro, origin = await youtube_bcb_client.get_videos_and_offers_dfs(
            janela_dias=janela_dias
        )
        row_limit = _clamp_limit(limite)
        filtered = videos_df.filter(pl.col("dias_atras") <= int(janela_dias))

        if canal and canal.strip():
            filtered = filtered.filter(
                pl.col("canal_youtube").str.to_lowercase().str.contains(canal.strip().lower())
            )
        if termo_busca and termo_busca.strip():
            needle = termo_busca.strip().lower()
            filtered = filtered.filter(
                pl.col("titulo_video").str.to_lowercase().str.contains(needle)
                | pl.col("resumo_transcricao").str.to_lowercase().str.contains(needle)
            )

        filtered = filtered.sort(["dias_atras", "visualizacoes"], descending=[False, True])
        total_found = filtered.height
        records = filtered.head(row_limit).to_dicts()

        if total_found > 0:
            total_views = int(filtered["visualizacoes"].sum() or 0)
            total_ofertas = int(filtered["ofertas_citadas_count"].sum() or 0)
            canais_unicos = int(filtered["canal_youtube"].n_unique())
            mais_visto = filtered.sort("visualizacoes", descending=True).row(0, named=True)
            resumo = (
                f"Analisados {total_found} vídeos do YouTube publicados nos últimos {janela_dias} dias "
                f"em {canais_unicos} canais brasileiros ({total_ofertas} citações de LCA/LCI extraídas, "
                f"{total_views:,} visualizações somadas). Vídeo em destaque: '{mais_visto['titulo_video']}' "
                f"({mais_visto['canal_youtube']}, {mais_visto['data_publicacao']})."
            )
            stats = {
                "janela_dias": janela_dias,
                "total_videos": total_found,
                "canais_unicos": canais_unicos,
                "total_citacoes_ofertas": total_ofertas,
                "total_visualizacoes": total_views,
                "referencia_macro_bcb": macro,
            }
        else:
            resumo = (
                f"Nenhum vídeo de LCA/LCI encontrado na janela de {janela_dias} dias para os filtros informados."
            )
            stats = {"janela_dias": janela_dias, "total_videos": 0}

        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas=stats,
            registros=records,
            tabela_markdown=_records_to_markdown_table(records),
            metadados_fonte=FonteMetadados(
                pilar="Pilar 1 — Coleta Semanal de Vídeos do YouTube & Transcrições",
                url_fonte_principal=settings.youtube_search_api_url,
                origem_leitura=origin,
                filtros_aplicados={
                    "janela_dias": janela_dias,
                    "canal": canal,
                    "termo_busca": termo_busca,
                },
                total_registros_encontrados=total_found,
                registros_retornados=len(records),
            ),
        ).model_dump()

    async def consultar_ofertas_lca_lci(
        self,
        tipo_ativo: str | None = None,
        indexador: str | None = None,
        emissor: str | None = None,
        janela_dias: int = 7,
        limite: int = 25,
    ) -> dict[str, Any]:
        _, offers_df, macro, origin = await youtube_bcb_client.get_videos_and_offers_dfs(
            janela_dias=janela_dias
        )
        tipo_norm = normalize_asset_type(tipo_ativo)
        idx_norm = normalize_indexer(indexador)
        emissor_norm = normalize_issuer(emissor)
        row_limit = _clamp_limit(limite)

        filtered = offers_df.filter(pl.col("dias_atras") <= int(janela_dias))
        if tipo_norm and tipo_norm != "TODOS":
            filtered = filtered.filter(pl.col("tipo_ativo") == tipo_norm)
        if idx_norm and idx_norm != "TODOS":
            filtered = filtered.filter(pl.col("indexador") == idx_norm)
        if emissor_norm:
            filtered = filtered.filter(
                pl.col("emissor").str.to_uppercase().str.contains(emissor_norm)
            )

        filtered = filtered.sort(
            ["equivalente_cdb_cdi_pct", "rentabilidade_liquida_anual_est_pct"],
            descending=[True, True],
        )
        total_found = filtered.height
        records = filtered.head(row_limit).to_dicts()

        if total_found > 0:
            media_liq = round(float(filtered["rentabilidade_liquida_anual_est_pct"].mean() or 0.0), 2)
            media_eq_cdb = round(float(filtered["equivalente_cdb_cdi_pct"].mean() or 0.0), 2)
            melhor = filtered.row(0, named=True)
            resumo = (
                f"Encontradas {total_found} ofertas de LCA/LCI citadas nos vídeos dos últimos {janela_dias} dias "
                f"(CDI ref. {macro['cdi_anual_pct']}% a.a., IPCA 12m {macro['ipca_12m_pct']}%). "
                f"Média líquida estimada: {media_liq}% a.a. (equiv. CDB {media_eq_cdb}% do CDI). "
                f"Maior equivalência bruta no recorte: {melhor['tipo_ativo']} {melhor['emissor']} "
                f"({melhor['taxa_formatada']}, equiv. CDB {melhor['equivalente_cdb_cdi_pct']}% do CDI)."
            )
            stats = {
                "media_rentabilidade_liquida_anual_pct": media_liq,
                "media_equivalente_cdb_cdi_pct": media_eq_cdb,
                "maior_equivalencia_cdb": {
                    "oferta_id": melhor["oferta_id"],
                    "emissor": melhor["emissor"],
                    "tipo_ativo": melhor["tipo_ativo"],
                    "taxa_formatada": melhor["taxa_formatada"],
                    "equivalente_cdb_cdi_pct": melhor["equivalente_cdb_cdi_pct"],
                    "rentabilidade_liquida_anual_est_pct": melhor[
                        "rentabilidade_liquida_anual_est_pct"
                    ],
                },
                "referencia_macro_bcb": macro,
            }
        else:
            resumo = "Nenhuma oferta de LCA/LCI encontrada para os filtros informados."
            stats = {"media_equivalente_cdb_cdi_pct": None, "referencia_macro_bcb": macro}

        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas=stats,
            registros=records,
            tabela_markdown=_records_to_markdown_table(records),
            metadados_fonte=FonteMetadados(
                pilar="Pilar 2 — Rentabilidade Líquida & Equivalência CDB (Gross-Up de IR + BCB SGS)",
                url_fonte_principal=settings.bcb_sgs_cdi_url,
                origem_leitura=origin,
                filtros_aplicados={
                    "tipo_ativo": tipo_norm,
                    "indexador": idx_norm,
                    "emissor": emissor_norm,
                    "janela_dias": janela_dias,
                },
                total_registros_encontrados=total_found,
                registros_retornados=len(records),
            ),
        ).model_dump()

    async def consultar_solidez_emissores_fgc(
        self,
        emissor: str | None = None,
        perfil_risco: str | None = None,
        basileia_minima_pct: float | None = None,
        limite: int = 25,
    ) -> dict[str, Any]:
        df, origin = await youtube_bcb_client.get_solvency_df()
        emissor_norm = normalize_issuer(emissor)
        perfil_norm = normalize_risk_profile(perfil_risco)
        row_limit = _clamp_limit(limite)

        filtered = df
        if emissor_norm:
            filtered = filtered.filter(
                pl.col("emissor").str.to_uppercase().str.contains(emissor_norm)
            )
        if perfil_norm and perfil_norm != "TODOS":
            filtered = filtered.filter(pl.col("perfil_risco_emissor") == perfil_norm)
        if basileia_minima_pct is not None:
            filtered = filtered.filter(pl.col("indice_basileia_pct") >= float(basileia_minima_pct))

        filtered = filtered.sort(
            ["nota_solidez_0_10", "indice_basileia_pct"], descending=[True, True]
        )
        total_found = filtered.height
        records = filtered.head(row_limit).to_dicts()

        if total_found > 0:
            media_bas = round(float(filtered["indice_basileia_pct"].mean() or 0.0), 2)
            media_imob = round(float(filtered["indice_imobilizacao_pct"].mean() or 0.0), 2)
            mais_solido = filtered.row(0, named=True)
            resumo = (
                f"Consultados {total_found} emissores de LCA/LCI (todos com cobertura FGC/FGCoop até "
                f"R$ 250 mil/CPF por conglomerado, teto R$ 1 milhão em 4 anos). "
                f"Basileia média: {media_bas}% (mínimo BCB 11%) | Imobilização média: {media_imob}% (máximo BCB 50%). "
                f"Maior solidez no recorte: {mais_solido['emissor']} (Basileia {mais_solido['indice_basileia_pct']}%, "
                f"Rating {mais_solido['rating_credito']}, Nota {mais_solido['nota_solidez_0_10']}/10)."
            )
            stats = {
                "media_indice_basileia_pct": media_bas,
                "media_indice_imobilizacao_pct": media_imob,
                "piso_regulatorio_basileia_bcb_pct": 11.0,
                "teto_regulatorio_imobilizacao_bcb_pct": 50.0,
                "limite_fgc_por_instituicao_brl": 250000,
                "limite_fgc_global_4_anos_brl": 1000000,
                "emissor_maior_solidez": mais_solido["emissor"],
            }
        else:
            resumo = "Nenhum emissor encontrado para os critérios de solidez informados."
            stats = {"media_indice_basileia_pct": None}

        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas=stats,
            registros=records,
            tabela_markdown=_records_to_markdown_table(records),
            metadados_fonte=FonteMetadados(
                pilar="Pilar 3 — Solidez do Emissor, Índice de Basileia & Cobertura FGC (BCB IF.data)",
                url_fonte_principal="https://www3.bcb.gov.br/ifdata/",
                origem_leitura=origin,
                filtros_aplicados={
                    "emissor": emissor_norm,
                    "perfil_risco": perfil_norm,
                    "basileia_minima_pct": basileia_minima_pct,
                },
                total_registros_encontrados=total_found,
                registros_retornados=len(records),
            ),
        ).model_dump()

    async def consultar_liquidez_carencia_cmn(
        self,
        tipo_ativo: str | None = None,
        liquidez_tipo: str | None = None,
        prazo_maximo_dias: int | None = None,
        aplicacao_maxima_brl: float | None = None,
        janela_dias: int = 7,
        limite: int = 25,
    ) -> dict[str, Any]:
        _, offers_df, _, origin = await youtube_bcb_client.get_videos_and_offers_dfs(
            janela_dias=janela_dias
        )
        tipo_norm = normalize_asset_type(tipo_ativo)
        liq_norm = normalize_liquidity(liquidez_tipo)
        row_limit = _clamp_limit(limite)

        filtered = offers_df.filter(pl.col("dias_atras") <= int(janela_dias))
        if tipo_norm and tipo_norm != "TODOS":
            filtered = filtered.filter(pl.col("tipo_ativo") == tipo_norm)
        if liq_norm and liq_norm != "TODAS":
            filtered = filtered.filter(pl.col("liquidez_tipo") == liq_norm)
        if prazo_maximo_dias is not None:
            filtered = filtered.filter(pl.col("prazo_dias") <= int(prazo_maximo_dias))
        if aplicacao_maxima_brl is not None:
            filtered = filtered.filter(
                pl.col("aplicacao_minima_brl") <= float(aplicacao_maxima_brl)
            )

        cols = [
            "oferta_id",
            "emissor",
            "tipo_ativo",
            "indexador",
            "taxa_formatada",
            "prazo_dias",
            "carencia_dias",
            "carencia_minima_cmn_dias",
            "conforme_cmn_5119",
            "liquidez_tipo",
            "aplicacao_minima_brl",
            "corretora_plataforma",
            "nota_liquidez_cmn_0_10",
        ]
        filtered = filtered.select(cols).sort(
            ["nota_liquidez_cmn_0_10", "carencia_dias"], descending=[True, False]
        )
        total_found = filtered.height
        records = filtered.head(row_limit).to_dicts()

        if total_found > 0:
            diaria_count = filtered.filter(pl.col("liquidez_tipo") == "DIARIA_APOS_CARENCIA").height
            conforme_pct = round(
                float(filtered["conforme_cmn_5119"].cast(pl.Float64).mean() or 0.0) * 100.0, 1
            )
            menor_carencia = filtered.sort("carencia_dias", descending=False).row(0, named=True)
            resumo = (
                f"Avaliadas {total_found} ofertas sob as regras de liquidez e carência da Resolução CMN 5.119/2024 "
                f"({conforme_pct}% em conformidade legal; {diaria_count} oferecem liquidez diária após carência). "
                f"Menor carência no recorte: {menor_carencia['tipo_ativo']} {menor_carencia['emissor']} "
                f"({menor_carencia['carencia_dias']} dias, {menor_carencia['liquidez_tipo']})."
            )
            stats = {
                "total_ofertas_avaliadas": total_found,
                "ofertas_liquidez_diaria_apos_carencia": diaria_count,
                "pct_conformidade_cmn_5119": conforme_pct,
                "carencia_minima_lca_cdi_dias": 270,
                "carencia_minima_lci_cdi_dias": 365,
            }
        else:
            resumo = "Nenhuma oferta encontrada para os critérios de liquidez e carência informados."
            stats = {"total_ofertas_avaliadas": 0}

        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas=stats,
            registros=records,
            tabela_markdown=_records_to_markdown_table(records),
            metadados_fonte=FonteMetadados(
                pilar="Pilar 4 — Liquidez, Carência Regulatória (CMN 5.119/2024) & Condições",
                url_fonte_principal="https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=5119",
                origem_leitura=origin,
                filtros_aplicados={
                    "tipo_ativo": tipo_norm,
                    "liquidez_tipo": liq_norm,
                    "prazo_maximo_dias": prazo_maximo_dias,
                    "aplicacao_maxima_brl": aplicacao_maxima_brl,
                    "janela_dias": janela_dias,
                },
                total_registros_encontrados=total_found,
                registros_retornados=len(records),
            ),
        ).model_dump()

    async def comparar_melhores_lca_lci_semana(
        self,
        tipo_ativo: str = "TODOS",
        indexador: str = "TODOS",
        perfil_risco: str = "TODOS",
        janela_dias: int = 7,
        limite: int = 10,
    ) -> dict[str, Any]:
        """Joins all 4 pillars in Polars RAM to rank the week's top LCA & LCI investments."""
        tipo_norm = normalize_asset_type(tipo_ativo) or "TODOS"
        idx_norm = normalize_indexer(indexador) or "TODOS"
        perfil_norm = normalize_risk_profile(perfil_risco) or "TODOS"
        row_limit = _clamp_limit(limite)

        _, offers_df, macro, origin = await youtube_bcb_client.get_videos_and_offers_dfs(
            janela_dias=janela_dias
        )
        solvency_df, _ = await youtube_bcb_client.get_solvency_df()

        filtered = offers_df.filter(pl.col("dias_atras") <= int(janela_dias))
        if tipo_norm != "TODOS":
            filtered = filtered.filter(pl.col("tipo_ativo") == tipo_norm)
        if idx_norm != "TODOS":
            filtered = filtered.filter(pl.col("indexador") == idx_norm)

        joined = filtered.join(solvency_df, on="emissor", how="left")

        if perfil_norm == "CONSERVADOR":
            joined = joined.filter(pl.col("perfil_risco_emissor") == "CONSERVADOR")
        elif perfil_norm == "MODERADO":
            joined = joined.filter(
                pl.col("perfil_risco_emissor").is_in(["CONSERVADOR", "MODERADO"])
            )

        ranked = (
            joined.with_columns(
                pl.col("nota_solidez_0_10").fill_null(7.0),
                pl.col("indice_basileia_pct").fill_null(12.5),
                pl.col("rating_credito").fill_null("N/D"),
                pl.col("cobertura_fgc").fill_null(True),
                pl.col("perfil_risco_emissor").fill_null("MODERADO"),
                pl.col("alerta_risco").fill_null("Verificar Basileia e limite FGC do emissor."),
            )
            .with_columns(
                (
                    pl.col("nota_rentabilidade_0_10") * 0.35
                    + pl.col("nota_solidez_0_10") * 0.30
                    + pl.col("nota_liquidez_cmn_0_10") * 0.20
                    + pl.col("nota_consenso_youtube_0_10") * 0.15
                )
                .round(2)
                .alias("score_consolidado_lca_lci_0_10")
            )
            .sort(
                ["score_consolidado_lca_lci_0_10", "equivalente_cdb_cdi_pct"],
                descending=[True, True],
            )
        )

        total_found = ranked.height
        records = ranked.head(row_limit).to_dicts()
        for idx, row in enumerate(records, start=1):
            row["posicao_ranking"] = idx

        if records:
            top = records[0]
            resumo = (
                f"Ranking Semanal Consolidado (4 Pilares | últimos {janela_dias} dias | Tipo: {tipo_norm} | "
                f"Indexador: {idx_norm} | Perfil: {perfil_norm}): {total_found} ofertas auditadas "
                f"(CDI ref. {macro['cdi_anual_pct']}% a.a.). "
                f"1º lugar: {top['tipo_ativo']} {top['emissor']} ({top['taxa_formatada']}, "
                f"equiv. CDB {top['equivalente_cdb_cdi_pct']}% CDI, Basileia {top['indice_basileia_pct']}%, "
                f"Rating {top['rating_credito']}, Score {top['score_consolidado_lca_lci_0_10']}/10)."
            )
            stats = {
                "janela_dias": janela_dias,
                "tipo_ativo": tipo_norm,
                "indexador": idx_norm,
                "perfil_risco": perfil_norm,
                "total_ofertas_ranqueadas": total_found,
                "lider_semana": {
                    "oferta_id": top["oferta_id"],
                    "emissor": top["emissor"],
                    "tipo_ativo": top["tipo_ativo"],
                    "taxa_formatada": top["taxa_formatada"],
                    "equivalente_cdb_cdi_pct": top["equivalente_cdb_cdi_pct"],
                    "score_consolidado_lca_lci_0_10": top["score_consolidado_lca_lci_0_10"],
                    "url_video_principal": top["url_video_principal"],
                },
                "pesos_score_consolidado": {
                    "rentabilidade_liquida_gross_up_cdb": "35%",
                    "solidez_emissor_basileia_fgc": "30%",
                    "liquidez_carencia_cmn": "20%",
                    "consenso_recencia_youtube": "15%",
                },
                "referencia_macro_bcb": macro,
            }
        else:
            resumo = "Nenhuma oferta LCA/LCI encontrada para os filtros do ranking semanal."
            stats = {"total_ofertas_ranqueadas": 0, "referencia_macro_bcb": macro}

        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas=stats,
            registros=records,
            tabela_markdown=_records_to_markdown_table(records),
            metadados_fonte=FonteMetadados(
                pilar="Ranking Consolidado 4 Pilares LCA & LCI (YouTube + Gross-Up CDB + Basileia/FGC + CMN)",
                url_fonte_principal=settings.youtube_search_api_url,
                origem_leitura=origin,
                filtros_aplicados={
                    "tipo_ativo": tipo_norm,
                    "indexador": idx_norm,
                    "perfil_risco": perfil_norm,
                    "janela_dias": janela_dias,
                },
                total_registros_encontrados=total_found,
                registros_retornados=len(records),
            ),
        ).model_dump()

    async def buscar_canais_fontes_youtube_lca_lci(
        self,
        termo_busca: str = "youtube lca lci bcb fgc",
        limite: int = 10,
    ) -> dict[str, Any]:
        row_limit = min(max(1, limite), 25)
        sources, origin = await youtube_bcb_client.search_sources_catalog(
            termo_busca=termo_busca, limite=row_limit
        )
        resumo = (
            f"Encontradas {len(sources)} fontes oficiais e canais curados de YouTube/BCB/FGC para '{termo_busca}'."
        )
        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas={"termo_busca": termo_busca, "total_fontes": len(sources)},
            registros=sources,
            tabela_markdown=_records_to_markdown_table(sources),
            metadados_fonte=FonteMetadados(
                pilar="Catálogo de Canais YouTube BR, APIs BCB SGS & Fontes FGC",
                url_fonte_principal="https://www.youtube.com/results?search_query=melhores+LCA+LCI",
                origem_leitura=origin,
                filtros_aplicados={"termo_busca": termo_busca, "limite": row_limit},
                total_registros_encontrados=len(sources),
                registros_retornados=len(sources),
            ),
        ).model_dump()

    async def consultar_glossario_lca_lci_fgc(
        self,
        topico: str | None = "geral",
    ) -> dict[str, Any]:
        conteudo = get_glossary_content(topico)
        topicos = list(conteudo.keys())
        registros = [{"topico": k, **v} for k, v in conteudo.items()]
        resumo = (
            f"Glossário regulatório e metodológico de LCA/LCI carregado para: {', '.join(topicos)}."
        )
        return RespostaPadraoLcaLci(
            resumo_executivo=resumo,
            estatisticas_agregadas={
                "topico_solicitado": topico or "geral",
                "topicos_retornados": topicos,
            },
            registros=registros,
            tabela_markdown=_records_to_markdown_table(
                [{"topico": k, "titulo": v.get("titulo", "")} for k, v in conteudo.items()]
            ),
            metadados_fonte=FonteMetadados(
                pilar="Glossário Regulatório LCA/LCI (CMN 5.119/2024, FGC, Basileia & Gross-Up IR)",
                url_fonte_principal="https://www.fgc.org.br/",
                origem_leitura="memoria_interna",
                filtros_aplicados={"topico": topico},
                total_registros_encontrados=len(registros),
                registros_retornados=len(registros),
            ),
        ).model_dump()


lca_lci_service = LcaLciService()
