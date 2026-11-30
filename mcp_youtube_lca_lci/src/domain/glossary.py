"""Regulatory & fixed-income glossary for Brazilian LCA, LCI, CMN 5.119/2024, FGC and Basileia."""

from __future__ import annotations

from typing import Any

GLOSSARY: dict[str, dict[str, Any]] = {
    "lca_lci_conceito": {
        "titulo": "O que são LCA e LCI (Isenção de IR para Pessoa Física)",
        "resumo": (
            "LCA (Letra de Crédito do Agronegócio) e LCI (Letra de Crédito Imobiliário) são títulos "
            "de renda fixa privada emitidos por bancos e cooperativas de crédito com lastro em "
            "operações do agronegócio ou do setor imobiliário."
        ),
        "detalhes": (
            "A principal vantagem para investidores Pessoa Física (PF) no Brasil é a isenção total "
            "de Imposto de Renda (IR) e de IOF sobre os rendimentos. Por isso, uma LCA/LCI com taxa "
            "nominal menor frequentemente entrega retorno líquido superior ao de um CDB tributado."
        ),
        "norma_referencia": "Lei nº 11.033/2004 e Lei nº 10.931/2004",
    },
    "equivalencia_cdb_gross_up": {
        "titulo": "Cálculo de Equivalência CDB (Gross-Up de Imposto de Renda)",
        "resumo": (
            "Para comparar uma LCA/LCI (isenta de IR) com um CDB ou Tesouro Direto (tributados pela "
            "tabela regressiva de 22,5% a 15%), calcula-se o 'gross-up' tributário."
        ),
        "detalhes": (
            "Em títulos pós-fixados (% do CDI): Equivalente CDB = Taxa LCA/LCI / (1 - Alíquota IR). "
            "Tabela regressiva: até 180 dias = 22,5%; 181 a 360 dias = 20,0%; 361 a 720 dias = 17,5%; "
            "acima de 720 dias = 15,0%. Exemplo: LCA a 93% do CDI em 365 dias (IR 17,5%) equivale a "
            "um CDB de 112,73% do CDI. Em títulos prefixados e IPCA+ acima de 1 ano, usa-se gross-up "
            "composto exato pelo prazo total da aplicação."
        ),
        "norma_referencia": "Tabela Regressiva Renda Fixa — Lei nº 11.033/2004",
    },
    "regras_cmn_carencia": {
        "titulo": "Carência Mínima e Lastro — Resolução CMN nº 5.119/2024",
        "resumo": (
            "O Conselho Monetário Nacional (CMN) ampliou os prazos mínimos de vencimento/carência e "
            "restringiu o lastro elegível de LCAs e LCIs, reduzindo a oferta e exigindo atenção à liquidez."
        ),
        "detalhes": (
            "Prazos mínimos de referência pós-Resolução CMN 5.119/2024 (e revisões subsequentes): "
            "LCA com mínimo de 9 meses (270 dias) para emissões CDI/Prefixadas e 12 meses (365 dias) "
            "quando corrigidas por índice de preços; LCI com mínimo de 12 meses (365 dias) ou 36 meses "
            "quando atualizadas mensalmente por índice de preços. Após o período de carência, algumas "
            "emissões oferecem liquidez diária, enquanto outras permitem resgate apenas no vencimento."
        ),
        "norma_referencia": "Resolução CMN nº 5.119/2024 (e alterações CMN)",
    },
    "fgc_limites": {
        "titulo": "Garantia do FGC (Fundo Garantidor de Créditos)",
        "resumo": (
            "LCAs e LCIs contam com cobertura do FGC até R$ 250.000,00 por CPF e por conglomerado "
            "financeiro, respeitado o teto global de R$ 1.000.000,00 a cada 4 anos."
        ),
        "detalhes": (
            "A cobertura inclui principal + rendimentos acumulados até a data de eventual intervenção "
            "ou liquidação extrajudicial decretada pelo Banco Central. Recomenda-se sempre manter uma "
            "margem abaixo de R$ 250 mil por emissor para acomodar os juros acumulados até o vencimento."
        ),
        "norma_referencia": "Regulamento do FGC / Resolução CMN nº 4.222/2013",
    },
    "basileia_imobilizacao": {
        "titulo": "Solidez Bancária: Índice de Basileia e Índice de Imobilização (BCB / IF.data)",
        "resumo": (
            "Mesmo com FGC, avaliar a saúde financeira do banco emissor é essencial para evitar "
            "transtornos de liquidez e risco de crédito."
        ),
        "detalhes": (
            "Índice de Basileia mede o capital próprio do banco em relação aos ativos ponderados pelo "
            "risco: o mínimo exigido pelo BCB é 11% (bancos mais conservadores operam acima de 14%–16%). "
            "Índice de Imobilização mede quanto do patrimônio líquido está comprometido em ativos "
            "permanentes: o teto regulatório do BCB é 50% (quanto menor, melhor). Ofertas com taxas "
            "muito acima da curva de mercado merecem checagem redobrada de Basileia, lucro e rating."
        ),
        "norma_referencia": "Banco Central do Brasil — IF.data / Acordo de Basileia III",
    },
    "metodologia_youtube_semanal": {
        "titulo": "Metodologia do Radar Semanal YouTube LCA/LCI (4 Pilares)",
        "resumo": (
            "O sistema coleta semanalmente vídeos brasileiros de renda fixa no YouTube, extrai ofertas "
            "mencionadas e audita cada ativo nos 4 pilares antes de montar o ranking."
        ),
        "detalhes": (
            "Score Consolidado (0 a 10): Rentabilidade Líquida & Gross-Up CDB (35%), Solidez do "
            "Emissor & FGC (30%), Liquidez & Carência CMN (20%) e Consenso/Recência no YouTube (15%). "
            "Todos os resultados passam pelo Quality Critic (LLM-as-Judge) e têm caráter estritamente "
            "educacional/informativo (não constituem recomendação individualizada CVM)."
        ),
        "norma_referencia": "Arquitetura Multi-Agente ADK 2.x + MCP (inspirada em bacen-financial-advisor)",
    },
}


def get_glossary_content(topico: str | None = "geral") -> dict[str, dict[str, Any]]:
    key = (topico or "geral").strip().lower()
    if key in ("geral", "todos", "all", ""):
        return GLOSSARY
    if key in GLOSSARY:
        return {key: GLOSSARY[key]}
    matched = {k: v for k, v in GLOSSARY.items() if key in k or key in v["titulo"].lower()}
    return matched or GLOSSARY
