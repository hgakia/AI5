"""Deterministic in-memory seed snapshot for offline tests, CI, and instant local demos.

All dates are generated relative to ``date.today()`` via ``dias_atras`` so weekly filters
(``janela_dias=7``, ``14``, ``30``) remain deterministic at any execution date.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import polars as pl

from src.domain.finance_math import compute_cdb_equivalence, minimum_cmn_lockup_days

CURATED_YOUTUBE_SOURCES: list[dict[str, Any]] = [
    {
        "id": "yt-renda-fixa-pratica",
        "tipo_fonte": "CANAL_YOUTUBE",
        "nome": "Renda Fixa na Prática (BR)",
        "foco": "Comparativos semanais de LCAs, LCIs, CDBs e taxas em corretoras",
        "frequencia": "Semanal",
        "url": "https://www.youtube.com/results?search_query=melhores+LCA+LCI+semana+renda+fixa",
        "formato": "YouTube Data API v3 / RSS + Legendas PT-BR",
    },
    {
        "id": "yt-radar-tesouro-bancario",
        "tipo_fonte": "CANAL_YOUTUBE",
        "nome": "Radar Bancário & Crédito Privado",
        "foco": "Análise de Basileia, IF.data, FGC e títulos isentos (LCA/LCI)",
        "frequencia": "Semanal",
        "url": "https://www.youtube.com/results?search_query=melhor+LCI+LCA+isentas+IR+Basileia+FGC",
        "formato": "YouTube Data API v3 / RSS + Legendas PT-BR",
    },
    {
        "id": "yt-financas-estrategicas",
        "tipo_fonte": "CANAL_YOUTUBE",
        "nome": "Finanças Estratégicas BR",
        "foco": "Gross-up de IR, comparativos IPCA+ vs. CDI e estratégia de vencimentos",
        "frequencia": "Semanal",
        "url": "https://www.youtube.com/results?search_query=LCA+IPCA+prefixada+melhores+taxas+semana",
        "formato": "YouTube Data API v3 / RSS + Legendas PT-BR",
    },
    {
        "id": "yt-investidor-conservador",
        "tipo_fonte": "CANAL_YOUTUBE",
        "nome": "Investidor Conservador BR",
        "foco": "Bancões S1, liquidez pós-carência CMN 5.119 e proteção FGC",
        "frequencia": "Semanal",
        "url": "https://www.youtube.com/results?search_query=LCI+Caixa+Banco+do+Brasil+Itau+liquidez",
        "formato": "YouTube Data API v3 / RSS + Legendas PT-BR",
    },
    {
        "id": "bcb-sgs-selic-432",
        "tipo_fonte": "API_OFICIAL_BCB",
        "nome": "BCB SGS Série 432 — Taxa Selic Meta (% a.a.)",
        "foco": "Taxa básica de juros utilizada como referência de mercado",
        "frequencia": "Diária",
        "url": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json",
        "formato": "JSON (BCB SGS)",
    },
    {
        "id": "bcb-sgs-cdi-4389",
        "tipo_fonte": "API_OFICIAL_BCB",
        "nome": "BCB SGS Série 4389 — Taxa CDI Anualizada (% a.a.)",
        "foco": "Referência para projeção de LCAs e LCIs pós-fixadas (% CDI)",
        "frequencia": "Diária",
        "url": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.4389/dados/ultimos/1?formato=json",
        "formato": "JSON (BCB SGS)",
    },
    {
        "id": "bcb-sgs-ipca-13522",
        "tipo_fonte": "API_OFICIAL_BCB",
        "nome": "BCB SGS Série 13522 — IPCA Acumulado 12 Meses (%)",
        "foco": "Referência para projeção nominal de LCAs e LCIs IPCA+",
        "frequencia": "Mensal",
        "url": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.13522/dados/ultimos/1?formato=json",
        "formato": "JSON (BCB SGS)",
    },
    {
        "id": "bcb-ifdata-basileia",
        "tipo_fonte": "REGULATORIO_BCB_FGC",
        "nome": "BCB IF.data & FGC — Solidez Bancária e Cobertura",
        "foco": "Índice de Basileia, Imobilização, lucro líquido e regras do FGC",
        "frequencia": "Trimestral",
        "url": "https://www3.bcb.gov.br/ifdata/",
        "formato": "Portal Oficial BCB / FGC",
    },
]

# Issuer solvency reference table (Pillar 3 — inspired by BCB IF.data public metrics)
ISSUER_SOLVENCY_RECORDS: list[dict[str, Any]] = [
    {
        "emissor": "BANCO DO BRASIL",
        "segmento_emissor": "BANCO_S1_PUBLICO",
        "indice_basileia_pct": 15.6,
        "indice_imobilizacao_pct": 14.2,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.7,
        "alerta_risco": "Nenhum — emissor S1 com elevada liquidez e controle estatal.",
    },
    {
        "emissor": "ITAU",
        "segmento_emissor": "BANCO_S1_PRIVADO",
        "indice_basileia_pct": 16.4,
        "indice_imobilizacao_pct": 12.8,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.8,
        "alerta_risco": "Nenhum — maior banco privado do país com Basileia confortável.",
    },
    {
        "emissor": "CAIXA",
        "segmento_emissor": "BANCO_S1_PUBLICO",
        "indice_basileia_pct": 16.8,
        "indice_imobilizacao_pct": 16.5,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.5,
        "alerta_risco": "Nenhum — líder histórico em crédito imobiliário (lastro natural de LCI).",
    },
    {
        "emissor": "BTG PACTUAL",
        "segmento_emissor": "BANCO_S1_INVESTIMENTO",
        "indice_basileia_pct": 16.2,
        "indice_imobilizacao_pct": 15.1,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.4,
        "alerta_risco": "Nenhum — forte capitalização e lucros recorrentes.",
    },
    {
        "emissor": "SICREDI",
        "segmento_emissor": "COOPERATIVA_CREDITO",
        "indice_basileia_pct": 21.4,
        "indice_imobilizacao_pct": 18.0,
        "rating_credito": "AA+ (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.1,
        "alerta_risco": "Garantia via FGCoop (mesmas regras de R$ 250 mil do FGC).",
    },
    {
        "emissor": "BANCO ABC BRASIL",
        "segmento_emissor": "BANCO_MEDIO_CORPORATE",
        "indice_basileia_pct": 15.9,
        "indice_imobilizacao_pct": 8.4,
        "rating_credito": "AA+ (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.0,
        "alerta_risco": "Nenhum — foco em crédito corporate e agro com baixa imobilização.",
    },
    {
        "emissor": "BANCO DAYCOVAL",
        "segmento_emissor": "BANCO_MEDIO_CREDITO",
        "indice_basileia_pct": 14.8,
        "indice_imobilizacao_pct": 11.2,
        "rating_credito": "AA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "MODERADO",
        "nota_solidez_0_10": 8.7,
        "alerta_risco": "Nenhum — histórico consistente de lucro e Basileia acima de 14%.",
    },
    {
        "emissor": "BANCO INTER",
        "segmento_emissor": "BANCO_DIGITAL",
        "indice_basileia_pct": 16.5,
        "indice_imobilizacao_pct": 19.3,
        "rating_credito": "AA- (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "MODERADO",
        "nota_solidez_0_10": 8.6,
        "alerta_risco": "Nenhum — boa capitalização e forte emissão de LCI com tíquete baixo.",
    },
    {
        "emissor": "SOFISA DIRETO",
        "segmento_emissor": "BANCO_MEDIO_DIGITAL",
        "indice_basileia_pct": 14.3,
        "indice_imobilizacao_pct": 13.7,
        "rating_credito": "A+ (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "MODERADO",
        "nota_solidez_0_10": 8.2,
        "alerta_risco": "Respeitar teto de R$ 250 mil do FGC (incluindo juros até o vencimento).",
    },
    {
        "emissor": "BANCO PINE",
        "segmento_emissor": "BANCO_MEDIO_NICHO",
        "indice_basileia_pct": 13.4,
        "indice_imobilizacao_pct": 21.5,
        "rating_credito": "A- (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "ARROJADO",
        "nota_solidez_0_10": 7.1,
        "alerta_risco": "Emissor médio com prêmio de taxa maior: limitar exposição estritamente ao teto do FGC.",
    },
    {
        "emissor": "BANCO MASTER",
        "segmento_emissor": "BANCO_MEDIO_AGRESSIVO",
        "indice_basileia_pct": 11.8,
        "indice_imobilizacao_pct": 34.0,
        "rating_credito": "BBB+ (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "ARROJADO",
        "nota_solidez_0_10": 5.8,
        "alerta_risco": (
            "ATENÇÃO: Basileia próxima ao piso regulatório (11%) e taxa muito acima da curva. "
            "Exige limitação rigorosa abaixo do teto FGC (principal + juros) e cautela com liquidez."
        ),
    },
    {
        "emissor": "BRADESCO",
        "segmento_emissor": "BANCO_S1_PRIVADO",
        "indice_basileia_pct": 15.4,
        "indice_imobilizacao_pct": 18.6,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.4,
        "alerta_risco": "Nenhum — instituição S1 de grande porte.",
    },
    {
        "emissor": "SANTANDER",
        "segmento_emissor": "BANCO_S1_PRIVADO",
        "indice_basileia_pct": 14.7,
        "indice_imobilizacao_pct": 16.0,
        "rating_credito": "AAA (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "CONSERVADOR",
        "nota_solidez_0_10": 9.3,
        "alerta_risco": "Nenhum — instituição S1 global.",
    },
    {
        "emissor": "C6 BANK",
        "segmento_emissor": "BANCO_DIGITAL",
        "indice_basileia_pct": 14.5,
        "indice_imobilizacao_pct": 22.0,
        "rating_credito": "A+ (br)",
        "lucro_recente_positivo": True,
        "cobertura_fgc": True,
        "perfil_risco_emissor": "MODERADO",
        "nota_solidez_0_10": 8.0,
        "alerta_risco": "Respeitar teto do FGC e acompanhar evolução de rentabilidade.",
    },
]

_SEED_VIDEOS_RAW: list[dict[str, Any]] = [
    {
        "video_id": "yt_lca_sem_01",
        "canal_youtube": "Renda Fixa na Prática (BR)",
        "titulo_video": "TOP 5 MELHORES LCAs e LCIs DA SEMANA (Até 94,5% do CDI Isento de IR!)",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_01",
        "dias_atras": 1,
        "visualizacoes": 48200,
        "curtidas": 3420,
        "sentimento_video": "POSITIVO_SELETIVO",
        "resumo_transcricao": (
            "Comparativo das taxas desta semana nas principais corretoras: LCA Banco ABC Brasil "
            "94,5% do CDI (1 ano), LCA Banco Daycoval 94% do CDI com liquidez após 9 meses, "
            "e LCI Banco Inter 92,5% do CDI (1 ano) com aplicação a partir de R$ 50."
        ),
        "ofertas_citadas_count": 3,
    },
    {
        "video_id": "yt_lca_sem_02",
        "canal_youtube": "Radar Bancário & Crédito Privado",
        "titulo_video": "CUIDADO COM TAXAS ALTAS! Análise Basileia + FGC das LCIs e LCAs da Semana",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_02",
        "dias_atras": 2,
        "visualizacoes": 39500,
        "curtidas": 2890,
        "sentimento_video": "CAUTELOSO_SOLIDEZ",
        "resumo_transcricao": (
            "Auditoria de Basileia nos emissores mais comentados da semana: destaca segurança da "
            "LCA Banco ABC Brasil 94,5% CDI (Basileia 15,9%) e LCA BTG Pactual 93% CDI, mas alerta "
            "para cautela com LCI Banco Master 98% CDI (Basileia 11,8%) e LCA Banco Pine 96,5% CDI."
        ),
        "ofertas_citadas_count": 4,
    },
    {
        "video_id": "yt_lca_sem_03",
        "canal_youtube": "Finanças Estratégicas BR",
        "titulo_video": "LCA e LCI IPCA+ ou PREFIXADA? As Melhores Taxas Isentas de IR para 2026/2029",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_03",
        "dias_atras": 3,
        "visualizacoes": 31800,
        "curtidas": 2150,
        "sentimento_video": "POSITIVO_LONGO_PRAZO",
        "resumo_transcricao": (
            "Cálculo de gross-up para médio e longo prazo: LCA Banco ABC Brasil IPCA+ 7,15% a.a. "
            "(3 anos) equivale a CDB acima de IPCA+8,8% a.a.; destaca também LCA BTG Pactual "
            "Prefixada 12,85% a.a. (2 anos) e LCI Banco Inter IPCA+ 6,95% a.a. (3 anos)."
        ),
        "ofertas_citadas_count": 3,
    },
    {
        "video_id": "yt_lca_sem_04",
        "canal_youtube": "Investidor Conservador BR",
        "titulo_video": "MELHORES LCIs e LCAs DE BANCÕES COM LIQUIDEZ APÓS CARÊNCIA (BB, Caixa e Itaú)",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_04",
        "dias_atras": 4,
        "visualizacoes": 54100,
        "curtidas": 4120,
        "sentimento_video": "CONSERVADOR",
        "resumo_transcricao": (
            "Para quem prioriza segurança máxima AAA e liquidez diária pós-carência CMN 5.119: "
            "LCA Banco do Brasil 91,5% do CDI (carência 270 dias), LCI Caixa 91,0% do CDI (365 dias) "
            "e LCI Itaú 90,5% do CDI (365 dias)."
        ),
        "ofertas_citadas_count": 3,
    },
    {
        "video_id": "yt_lca_sem_05",
        "canal_youtube": "Renda Fixa na Prática (BR)",
        "titulo_video": "SOFISA DIRETO vs DAYCOVAL vs SICREDI: Onde Render Mais na LCA Isenta?",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_05",
        "dias_atras": 5,
        "visualizacoes": 27600,
        "curtidas": 1940,
        "sentimento_video": "POSITIVO_SELETIVO",
        "resumo_transcricao": (
            "Duelo de bancos médios e cooperativas nesta semana: LCA Sofisa Direto 94,0% do CDI "
            "(aplicação mínima R$ 1) e Prefixada 13,10% a.a., LCI Daycoval 93,5% do CDI e "
            "LCA Sicredi 92,0% do CDI (Basileia 21,4%)."
        ),
        "ofertas_citadas_count": 4,
    },
    {
        "video_id": "yt_lca_sem_06",
        "canal_youtube": "Finanças Estratégicas BR",
        "titulo_video": "RESUMÃO DA SEMANA: Qual LCA/LCI Bate CDB de 115% do CDI Hoje?",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_sem_06",
        "dias_atras": 6,
        "visualizacoes": 42900,
        "curtidas": 3080,
        "sentimento_video": "POSITIVO_SELETIVO",
        "resumo_transcricao": (
            "Na faixa de 270 a 365 dias (IR de 20% a 17,5% no CDB), LCA Daycoval 94% CDI (270d) "
            "bate CDB de 117,5% do CDI; LCA ABC Brasil 94,5% CDI (365d) equivale a 114,55% CDI."
        ),
        "ofertas_citadas_count": 2,
    },
    {
        "video_id": "yt_lca_ant_07",
        "canal_youtube": "Investidor Conservador BR",
        "titulo_video": "LCI Itaú IPCA+ 6,60% Vale a Pena para Aposentadoria? (Semana Anterior)",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_ant_07",
        "dias_atras": 11,
        "visualizacoes": 23400,
        "curtidas": 1520,
        "sentimento_video": "CONSERVADOR",
        "resumo_transcricao": (
            "Análise de longo prazo da LCA Itaú IPCA+ 6,60% a.a. (3 anos) como proteção contra "
            "inflação com risco de crédito AAA."
        ),
        "ofertas_citadas_count": 1,
    },
    {
        "video_id": "yt_lca_ant_08",
        "canal_youtube": "Radar Bancário & Crédito Privado",
        "titulo_video": "Bradesco e Santander em Renda Fixa Isenta — Ainda Compensam? (Quinzena)",
        "url_video": "https://www.youtube.com/watch?v=yt_lca_ant_08",
        "dias_atras": 16,
        "visualizacoes": 19800,
        "curtidas": 1210,
        "sentimento_video": "NEUTRO",
        "resumo_transcricao": (
            "Revisão quinzenal das taxas de varejo: LCI Bradesco 89,5% do CDI (365 dias) e "
            "LCA Santander 90,0% do CDI (270 dias)."
        ),
        "ofertas_citadas_count": 2,
    },
]

_SEED_OFFERS_RAW: list[dict[str, Any]] = [
    {
        "oferta_id": "OFF-ABC-LCA-CDI",
        "emissor": "BANCO ABC BRASIL",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 94.5,
        "taxa_formatada": "94,5% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "XP / BTG Pactual / Banco ABC",
        "mencoes_videos_semana": 3,
        "canais_citantes": "Renda Fixa na Prática (BR), Radar Bancário & Crédito Privado, Finanças Estratégicas BR",
        "video_id_principal": "yt_lca_sem_01",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_01",
        "dias_atras": 1,
        "destaque_youtube": "Melhor equilíbrio entre taxa elevada (94,5% CDI) e rating AA+ (Basileia 15,9%).",
    },
    {
        "oferta_id": "OFF-DAY-LCA-CDI",
        "emissor": "BANCO DAYCOVAL",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 94.0,
        "taxa_formatada": "94,0% do CDI",
        "prazo_dias": 270,
        "carencia_dias": 270,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Daycoval Investe / XP / Rico",
        "mencoes_videos_semana": 3,
        "canais_citantes": "Renda Fixa na Prática (BR), Finanças Estratégicas BR",
        "video_id_principal": "yt_lca_sem_06",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_06",
        "dias_atras": 1,
        "destaque_youtube": "Prazo curto de 270 dias (IR CDB 20%) gera equivalência de 117,5% do CDI com liquidez pós-carência.",
    },
    {
        "oferta_id": "OFF-BTG-LCA-CDI",
        "emissor": "BTG PACTUAL",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 93.0,
        "taxa_formatada": "93,0% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 270,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "BTG Pactual Digital",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Radar Bancário & Crédito Privado, Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_02",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_02",
        "dias_atras": 2,
        "destaque_youtube": "Emissor AAA com liquidez diária após carência mínima CMN de 270 dias.",
    },
    {
        "oferta_id": "OFF-ABC-LCA-IPCA",
        "emissor": "BANCO ABC BRASIL",
        "tipo_ativo": "LCA",
        "indexador": "IPCA",
        "taxa_valor": 7.15,
        "taxa_formatada": "IPCA + 7,15% a.a.",
        "prazo_dias": 1095,
        "carencia_dias": 1095,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "XP / BTG Pactual / Ágora",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Finanças Estratégicas BR, Radar Bancário & Crédito Privado",
        "video_id_principal": "yt_lca_sem_03",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_03",
        "dias_atras": 3,
        "destaque_youtube": "Destaque em proteção inflacionária isenta de IR com juro real acima de 7% a.a.",
    },
    {
        "oferta_id": "OFF-DAY-LCI-CDI",
        "emissor": "BANCO DAYCOVAL",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 93.5,
        "taxa_formatada": "93,5% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Daycoval Investe / Órama / XP",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_05",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_05",
        "dias_atras": 5,
        "destaque_youtube": "Melhor LCI pós-fixada com liquidez após 12 meses e risco moderado controlado.",
    },
    {
        "oferta_id": "OFF-INT-LCI-CDI",
        "emissor": "BANCO INTER",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 92.5,
        "taxa_formatada": "92,5% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 50.0,
        "corretora_plataforma": "Banco Inter App",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_01",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_01",
        "dias_atras": 1,
        "destaque_youtube": "Tíquete acessível (R$ 50) e liquidez diária após carência de 365 dias.",
    },
    {
        "oferta_id": "OFF-INT-LCI-IPCA",
        "emissor": "BANCO INTER",
        "tipo_ativo": "LCI",
        "indexador": "IPCA",
        "taxa_valor": 6.95,
        "taxa_formatada": "IPCA + 6,95% a.a.",
        "prazo_dias": 1095,
        "carencia_dias": 1095,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 50.0,
        "corretora_plataforma": "Banco Inter App",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Finanças Estratégicas BR",
        "video_id_principal": "yt_lca_sem_03",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_03",
        "dias_atras": 3,
        "destaque_youtube": "LCI atrelada à inflação acessível para pequenos aportes (R$ 50).",
    },
    {
        "oferta_id": "OFF-BTG-LCA-PRE",
        "emissor": "BTG PACTUAL",
        "tipo_ativo": "LCA",
        "indexador": "PREFIXADO",
        "taxa_valor": 12.85,
        "taxa_formatada": "12,85% a.a. (Prefixado)",
        "prazo_dias": 730,
        "carencia_dias": 730,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "BTG Pactual Digital",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Finanças Estratégicas BR, Radar Bancário & Crédito Privado",
        "video_id_principal": "yt_lca_sem_03",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_03",
        "dias_atras": 3,
        "destaque_youtube": "Taxa prefixada isenta para travar juros de 2 anos em banco AAA.",
    },
    {
        "oferta_id": "OFF-SOF-LCA-CDI",
        "emissor": "SOFISA DIRETO",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 94.0,
        "taxa_formatada": "94,0% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1.0,
        "corretora_plataforma": "Sofisa Direto App",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_05",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_05",
        "dias_atras": 5,
        "destaque_youtube": "Aplicação mínima simbólica (R$ 1) com taxa competitiva de 94% CDI.",
    },
    {
        "oferta_id": "OFF-SOF-LCA-PRE",
        "emissor": "SOFISA DIRETO",
        "tipo_ativo": "LCA",
        "indexador": "PREFIXADO",
        "taxa_valor": 13.10,
        "taxa_formatada": "13,10% a.a. (Prefixado)",
        "prazo_dias": 730,
        "carencia_dias": 730,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1.0,
        "corretora_plataforma": "Sofisa Direto App",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_05",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_05",
        "dias_atras": 5,
        "destaque_youtube": "Prefixada isenta acima de 13% a.a. com entrada a partir de R$ 1.",
    },
    {
        "oferta_id": "OFF-BB-LCA-CDI",
        "emissor": "BANCO DO BRASIL",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 91.5,
        "taxa_formatada": "91,5% do CDI",
        "prazo_dias": 270,
        "carencia_dias": 270,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 500.0,
        "corretora_plataforma": "App Banco do Brasil",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Investidor Conservador BR",
        "video_id_principal": "yt_lca_sem_04",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_04",
        "dias_atras": 4,
        "destaque_youtube": "Referência conservadora S1 com liquidez diária após 9 meses (270 dias).",
    },
    {
        "oferta_id": "OFF-CEF-LCI-CDI",
        "emissor": "CAIXA",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 91.0,
        "taxa_formatada": "91,0% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "App Caixa",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Investidor Conservador BR",
        "video_id_principal": "yt_lca_sem_04",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_04",
        "dias_atras": 4,
        "destaque_youtube": "LCI tradicional AAA com lastro imobiliário robusto e liquidez após 12 meses.",
    },
    {
        "oferta_id": "OFF-ITA-LCI-CDI",
        "emissor": "ITAU",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 90.5,
        "taxa_formatada": "90,5% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Itaú Íon / App Itaú",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Investidor Conservador BR",
        "video_id_principal": "yt_lca_sem_04",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_04",
        "dias_atras": 4,
        "destaque_youtube": "Máxima solidez privada (AAA, Basileia 16,4%) com liquidez após 12 meses.",
    },
    {
        "oferta_id": "OFF-SIC-LCA-CDI",
        "emissor": "SICREDI",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 92.0,
        "taxa_formatada": "92,0% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 270,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Sicredi / XP",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Renda Fixa na Prática (BR)",
        "video_id_principal": "yt_lca_sem_05",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_05",
        "dias_atras": 5,
        "destaque_youtube": "Altíssima capitalização (Basileia 21,4%) e liquidez após 270 dias.",
    },
    {
        "oferta_id": "OFF-PIN-LCA-CDI",
        "emissor": "BANCO PINE",
        "tipo_ativo": "LCA",
        "indexador": "CDI",
        "taxa_valor": 96.5,
        "taxa_formatada": "96,5% do CDI",
        "prazo_dias": 730,
        "carencia_dias": 730,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "XP / BTG Pactual / Rico",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Radar Bancário & Crédito Privado",
        "video_id_principal": "yt_lca_sem_02",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_02",
        "dias_atras": 2,
        "destaque_youtube": "Taxa agressiva (96,5% CDI em 2 anos), recomendada apenas dentro do limite FGC.",
    },
    {
        "oferta_id": "OFF-MST-LCI-CDI",
        "emissor": "BANCO MASTER",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 98.0,
        "taxa_formatada": "98,0% do CDI",
        "prazo_dias": 1095,
        "carencia_dias": 1095,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Corretoras Parceiras (Mercado Primário/Secundário)",
        "mencoes_videos_semana": 2,
        "canais_citantes": "Radar Bancário & Crédito Privado",
        "video_id_principal": "yt_lca_sem_02",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_sem_02",
        "dias_atras": 2,
        "destaque_youtube": "Maior taxa nominal citada (98% CDI), porém com alerta de Basileia apertada (11,8%) e trava de 3 anos.",
    },
    {
        "oferta_id": "OFF-ITA-LCA-IPCA-OLD",
        "emissor": "ITAU",
        "tipo_ativo": "LCA",
        "indexador": "IPCA",
        "taxa_valor": 6.60,
        "taxa_formatada": "IPCA + 6,60% a.a.",
        "prazo_dias": 1095,
        "carencia_dias": 1095,
        "liquidez_tipo": "NO_VENCIMENTO",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Itaú Íon",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Investidor Conservador BR",
        "video_id_principal": "yt_lca_ant_07",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_ant_07",
        "dias_atras": 11,
        "destaque_youtube": "Oferta citada na semana anterior para longo prazo conservador.",
    },
    {
        "oferta_id": "OFF-BRA-LCI-CDI-OLD",
        "emissor": "BRADESCO",
        "tipo_ativo": "LCI",
        "indexador": "CDI",
        "taxa_valor": 89.5,
        "taxa_formatada": "89,5% do CDI",
        "prazo_dias": 365,
        "carencia_dias": 365,
        "liquidez_tipo": "DIARIA_APOS_CARENCIA",
        "aplicacao_minima_brl": 1000.0,
        "corretora_plataforma": "Ágora / App Bradesco",
        "mencoes_videos_semana": 1,
        "canais_citantes": "Radar Bancário & Crédito Privado",
        "video_id_principal": "yt_lca_ant_08",
        "url_video_principal": "https://www.youtube.com/watch?v=yt_lca_ant_08",
        "dias_atras": 16,
        "destaque_youtube": "Revisão quinzenal de grandes bancos S1.",
    },
]


def _iso_days_ago(days_ago: int) -> str:
    return (dt.date.today() - dt.timedelta(days=days_ago)).isoformat()


def build_fallback_videos_df() -> pl.DataFrame:
    rows = []
    for item in _SEED_VIDEOS_RAW:
        rows.append(
            {
                **item,
                "data_publicacao": _iso_days_ago(item["dias_atras"]),
            }
        )
    return pl.DataFrame(rows)


def build_fallback_solvency_df() -> pl.DataFrame:
    return pl.DataFrame(ISSUER_SOLVENCY_RECORDS)


def enrich_offers_dataframe(
    raw_offers: list[dict[str, Any]],
    *,
    cdi_anual_pct: float,
    ipca_anual_pct: float,
) -> pl.DataFrame:
    """Enriches offer rows with deterministic CDB gross-up equivalence and CMN lockup compliance."""
    enriched: list[dict[str, Any]] = []
    for item in raw_offers:
        eq = compute_cdb_equivalence(
            indexador=item["indexador"],
            taxa_valor=float(item["taxa_valor"]),
            prazo_dias=int(item["prazo_dias"]),
            cdi_anual_pct=cdi_anual_pct,
            ipca_anual_pct=ipca_anual_pct,
        )
        min_cmn = minimum_cmn_lockup_days(item["tipo_ativo"], item["indexador"])
        carencia = int(item.get("carencia_dias", item["prazo_dias"]))
        conforme_cmn = carencia >= min_cmn

        # Yield competitiveness score (0-10) scaled from equivalent CDB % of CDI (95% -> 4.5, 120% -> 10.0)
        nota_rent = round(min(10.0, max(4.0, 4.5 + (eq.equivalente_cdb_cdi_pct - 95.0) * 0.22)), 2)

        # Liquidity & CMN convenience score (0-10)
        base_liq = 8.6 if item["liquidez_tipo"] == "DIARIA_APOS_CARENCIA" else 5.8
        if carencia <= 270:
            base_liq += 1.0
        elif carencia <= 365:
            base_liq += 0.5
        elif carencia >= 1095:
            base_liq -= 1.0
        if float(item.get("aplicacao_minima_brl", 1000.0)) <= 100.0:
            base_liq += 0.4
        if not conforme_cmn:
            base_liq -= 2.5
        nota_liq = round(min(10.0, max(2.0, base_liq)), 2)

        # YouTube consensus & recency score (0-10)
        mencoes = int(item.get("mencoes_videos_semana", 1))
        dias_atras = int(item.get("dias_atras", 1))
        recency_bonus = max(0.0, 1.5 - dias_atras * 0.15)
        nota_yt = round(min(10.0, 5.5 + mencoes * 1.15 + recency_bonus), 2)

        enriched.append(
            {
                **item,
                "data_publicacao": item.get("data_publicacao") or _iso_days_ago(dias_atras),
                "aliquota_ir_cdb_pct": eq.aliquota_ir_cdb_pct,
                "rentabilidade_liquida_anual_est_pct": eq.rentabilidade_liquida_anual_est_pct,
                "equivalente_cdb_bruto_anual_pct": eq.equivalente_cdb_bruto_anual_pct,
                "equivalente_cdb_cdi_pct": eq.equivalente_cdb_cdi_pct,
                "equivalente_cdb_ipca_spread_pct": eq.equivalente_cdb_ipca_spread_pct,
                "carencia_minima_cmn_dias": min_cmn,
                "conforme_cmn_5119": conforme_cmn,
                "nota_rentabilidade_0_10": nota_rent,
                "nota_liquidez_cmn_0_10": nota_liq,
                "nota_consenso_youtube_0_10": nota_yt,
            }
        )
    return pl.DataFrame(enriched)


def build_fallback_offers_df(cdi_anual_pct: float, ipca_anual_pct: float) -> pl.DataFrame:
    return enrich_offers_dataframe(
        _SEED_OFFERS_RAW,
        cdi_anual_pct=cdi_anual_pct,
        ipca_anual_pct=ipca_anual_pct,
    )
