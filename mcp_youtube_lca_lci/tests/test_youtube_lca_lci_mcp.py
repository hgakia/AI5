import pytest
from fastapi.testclient import TestClient

from src.application.lca_lci_service import lca_lci_service
from src.domain.finance_math import compute_cdb_equivalence, ir_rate_for_days
from src.domain.transcript_extractor import extract_offers_from_text
from src.main import create_app


def test_cdb_equivalence_gross_up_math():
    assert ir_rate_for_days(180) == 0.225
    assert ir_rate_for_days(270) == 0.200
    assert ir_rate_for_days(365) == 0.175
    assert ir_rate_for_days(1095) == 0.150

    eq_cdi = compute_cdb_equivalence(
        indexador="CDI",
        taxa_valor=94.0,
        prazo_dias=270,
        cdi_anual_pct=14.15,
        ipca_anual_pct=4.85,
    )
    assert eq_cdi.aliquota_ir_cdb_pct == 20.0
    assert eq_cdi.equivalente_cdb_cdi_pct == 117.5

    eq_ipca = compute_cdb_equivalence(
        indexador="IPCA",
        taxa_valor=7.15,
        prazo_dias=1095,
        cdi_anual_pct=14.15,
        ipca_anual_pct=4.85,
    )
    assert eq_ipca.aliquota_ir_cdb_pct == 15.0
    assert eq_ipca.equivalente_cdb_ipca_spread_pct is not None
    assert eq_ipca.equivalente_cdb_ipca_spread_pct > 7.15


def test_transcript_extractor_parses_portuguese_youtube_mentions():
    sample = (
        "Nesta semana encontramos LCA do Banco ABC Brasil pagando 94,5% do CDI com prazo de 1 ano, "
        "LCI Banco Inter IPCA + 6,95% a.a. para 3 anos e LCA BTG Pactual prefixada 12,85% a.a. "
        "em 2 anos com liquidez diária após carência."
    )
    offers = extract_offers_from_text(
        sample,
        video_id="vid123",
        canal="Canal Teste",
        titulo_video="Melhores LCAs e LCIs da semana",
        url_video="https://www.youtube.com/watch?v=vid123",
        data_publicacao="2026-11-29",
    )
    emissores = {o["emissor"] for o in offers}
    assert "BANCO ABC BRASIL" in emissores
    assert "BANCO INTER" in emissores
    assert "BTG PACTUAL" in emissores
    assert any(o["indexador"] == "CDI" and o["taxa_valor"] == 94.5 for o in offers)
    assert any(o["indexador"] == "IPCA" and o["taxa_valor"] == 6.95 for o in offers)
    assert any(o["indexador"] == "PREFIXADO" and o["taxa_valor"] == 12.85 for o in offers)


@pytest.mark.asyncio
async def test_pillar1_weekly_youtube_videos():
    res = await lca_lci_service.consultar_videos_youtube_lca_lci(janela_dias=7)
    assert res["metadados_fonte"]["total_registros_encontrados"] == 6
    assert all(r["dias_atras"] <= 7 for r in res["registros"])

    res_30 = await lca_lci_service.consultar_videos_youtube_lca_lci(janela_dias=30)
    assert res_30["metadados_fonte"]["total_registros_encontrados"] > 6


@pytest.mark.asyncio
async def test_pillar2_offers_sorted_by_cdb_equivalence():
    res = await lca_lci_service.consultar_ofertas_lca_lci(tipo_ativo="LCA", indexador="CDI", janela_dias=7)
    assert len(res["registros"]) >= 5
    rates = [r["equivalente_cdb_cdi_pct"] for r in res["registros"]]
    assert rates == sorted(rates, reverse=True)


@pytest.mark.asyncio
async def test_pillar3_solvency_basileia_and_fgc():
    res = await lca_lci_service.consultar_solidez_emissores_fgc(perfil_risco="CONSERVADOR")
    assert len(res["registros"]) >= 5
    assert all(r["indice_basileia_pct"] >= 14.0 for r in res["registros"])
    assert all(r["cobertura_fgc"] is True for r in res["registros"])


@pytest.mark.asyncio
async def test_pillar4_cmn_liquidity_and_lockup():
    res = await lca_lci_service.consultar_liquidez_carencia_cmn(
        liquidez_tipo="DIARIA_APOS_CARENCIA", janela_dias=7
    )
    assert len(res["registros"]) >= 4
    assert all(r["liquidez_tipo"] == "DIARIA_APOS_CARENCIA" for r in res["registros"])
    assert all(r["conforme_cmn_5119"] is True for r in res["registros"])


@pytest.mark.asyncio
async def test_consolidated_weekly_ranking():
    res = await lca_lci_service.comparar_melhores_lca_lci_semana(
        tipo_ativo="TODOS", indexador="TODOS", perfil_risco="TODOS", janela_dias=7
    )
    assert len(res["registros"]) >= 8
    assert res["registros"][0]["posicao_ranking"] == 1
    assert 0 <= res["registros"][0]["score_consolidado_lca_lci_0_10"] <= 10
    # Aggressive low-Basileia Banco Master should NOT beat higher-solvency top balanced picks
    assert res["registros"][0]["emissor"] != "BANCO MASTER"


def test_mcp_http_health_and_tools():
    with TestClient(create_app()) as client:
        r = client.get("/healthz")
        assert r.status_code == 200
        rpc = client.post(
            "/mcp",
            headers={"Accept": "application/json, text/event-stream"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert rpc.status_code == 200
        tools = [t["name"] for t in rpc.json()["result"]["tools"]]
        assert "consultar_videos_youtube_lca_lci" in tools
        assert "consultar_ofertas_lca_lci" in tools
        assert "consultar_solidez_emissores_fgc" in tools
        assert "consultar_liquidez_carencia_cmn" in tools
        assert "comparar_melhores_lca_lci_semana" in tools
        assert "buscar_canais_fontes_youtube_lca_lci" in tools
        assert "consultar_glossario_lca_lci_fgc" in tools
