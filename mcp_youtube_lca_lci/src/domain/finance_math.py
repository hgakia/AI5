"""Deterministic Brazilian fixed-income math for LCA & LCI vs. taxed CDB equivalence."""

from __future__ import annotations

from dataclasses import dataclass


def ir_rate_for_days(prazo_dias: int) -> float:
    """Returns Brazilian progressive income tax (IR) rate for fixed income (CDB/Tesouro)."""
    if prazo_dias <= 180:
        return 0.225
    if prazo_dias <= 360:
        return 0.200
    if prazo_dias <= 720:
        return 0.175
    return 0.150


@dataclass(frozen=True)
class CdbEquivalence:
    """Exact net yield and taxed CDB gross-up equivalence for an IR-exempt LCA or LCI."""

    aliquota_ir_cdb_pct: float
    rentabilidade_liquida_anual_est_pct: float
    equivalente_cdb_bruto_anual_pct: float
    equivalente_cdb_cdi_pct: float
    equivalente_cdb_ipca_spread_pct: float | None = None


def _compound_gross_up_annual_rate(
    net_annual_pct: float, prazo_dias: int, ir_rate: float
) -> float:
    """Computes the exact taxed CDB annual rate equivalent to a tax-free net annual rate."""
    years = max(prazo_dias / 365.0, 1.0 / 365.0)
    r_net = net_annual_pct / 100.0
    net_factor = (1.0 + r_net) ** years
    gross_gain = (net_factor - 1.0) / (1.0 - ir_rate)
    gross_annual = (1.0 + gross_gain) ** (1.0 / years) - 1.0
    return gross_annual * 100.0


def compute_cdb_equivalence(
    *,
    indexador: str,
    taxa_valor: float,
    prazo_dias: int,
    cdi_anual_pct: float,
    ipca_anual_pct: float,
) -> CdbEquivalence:
    """Calculates projected net annual yield and taxed-CDB gross-up equivalence.

    Args:
      indexador: ``CDI``, ``IPCA`` or ``PREFIXADO``.
      taxa_valor: Offer rate (e.g. ``93.5`` for 93.5% CDI, ``7.1`` for IPCA+7.1%, ``12.8`` for 12.8% a.a.).
      prazo_dias: Investment horizon / maturity in calendar days.
      cdi_anual_pct: Current annual CDI rate (% a.a.).
      ipca_anual_pct: Current 12-month IPCA rate (% a.a.).
    """
    ir_rate = ir_rate_for_days(prazo_dias)
    idx = indexador.strip().upper()

    if idx == "CDI":
        net_annual = (taxa_valor / 100.0) * cdi_anual_pct
        eq_cdb_cdi = taxa_valor / (1.0 - ir_rate)
        eq_cdb_annual = (eq_cdb_cdi / 100.0) * cdi_anual_pct
        return CdbEquivalence(
            aliquota_ir_cdb_pct=round(ir_rate * 100.0, 1),
            rentabilidade_liquida_anual_est_pct=round(net_annual, 2),
            equivalente_cdb_bruto_anual_pct=round(eq_cdb_annual, 2),
            equivalente_cdb_cdi_pct=round(eq_cdb_cdi, 2),
            equivalente_cdb_ipca_spread_pct=None,
        )

    if idx == "IPCA":
        net_annual = ((1.0 + ipca_anual_pct / 100.0) * (1.0 + taxa_valor / 100.0) - 1.0) * 100.0
        eq_cdb_annual = _compound_gross_up_annual_rate(net_annual, prazo_dias, ir_rate)
        eq_cdb_cdi = (eq_cdb_annual / cdi_anual_pct) * 100.0 if cdi_anual_pct > 0 else 0.0
        eq_ipca_spread = (
            ((1.0 + eq_cdb_annual / 100.0) / (1.0 + ipca_anual_pct / 100.0) - 1.0) * 100.0
        )
        return CdbEquivalence(
            aliquota_ir_cdb_pct=round(ir_rate * 100.0, 1),
            rentabilidade_liquida_anual_est_pct=round(net_annual, 2),
            equivalente_cdb_bruto_anual_pct=round(eq_cdb_annual, 2),
            equivalente_cdb_cdi_pct=round(eq_cdb_cdi, 2),
            equivalente_cdb_ipca_spread_pct=round(eq_ipca_spread, 2),
        )

    # PREFIXADO
    net_annual = taxa_valor
    eq_cdb_annual = _compound_gross_up_annual_rate(net_annual, prazo_dias, ir_rate)
    eq_cdb_cdi = (eq_cdb_annual / cdi_anual_pct) * 100.0 if cdi_anual_pct > 0 else 0.0
    return CdbEquivalence(
        aliquota_ir_cdb_pct=round(ir_rate * 100.0, 1),
        rentabilidade_liquida_anual_est_pct=round(net_annual, 2),
        equivalente_cdb_bruto_anual_pct=round(eq_cdb_annual, 2),
        equivalente_cdb_cdi_pct=round(eq_cdb_cdi, 2),
        equivalente_cdb_ipca_spread_pct=None,
    )


def minimum_cmn_lockup_days(tipo_ativo: str, indexador: str) -> int:
    """Minimum legal lockup/maturity under CMN Resolution 5.119/2024 (in calendar days).

    - LCA (CDI / Prefixado): 9 months (270 days); IPCA-linked: 12 months (365 days).
    - LCI (CDI / Prefixado): 12 months (365 days); IPCA-linked: 36 months (1095 days) when monthly-updated.
    """
    tipo = tipo_ativo.strip().upper()
    idx = indexador.strip().upper()
    if tipo == "LCA":
        return 365 if idx == "IPCA" else 270
    if idx == "IPCA":
        return 1095
    return 365
