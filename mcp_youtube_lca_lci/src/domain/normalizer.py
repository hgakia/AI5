"""Vocabulary normalizers for Brazilian LCA/LCI assets, indexers, issuers and risk profiles."""

from __future__ import annotations

import unicodedata

ISSUER_ALIASES: dict[str, str] = {
    "BANCO DO BRASIL": "BANCO DO BRASIL",
    "BB": "BANCO DO BRASIL",
    "ITAU": "ITAU",
    "ITAU UNIBANCO": "ITAU",
    "BRADESCO": "BRADESCO",
    "CAIXA": "CAIXA",
    "CAIXA ECONOMICA": "CAIXA",
    "CEF": "CAIXA",
    "SANTANDER": "SANTANDER",
    "BTG": "BTG PACTUAL",
    "BTG PACTUAL": "BTG PACTUAL",
    "INTER": "BANCO INTER",
    "BANCO INTER": "BANCO INTER",
    "DAYCOVAL": "BANCO DAYCOVAL",
    "BANCO DAYCOVAL": "BANCO DAYCOVAL",
    "SOFISA": "SOFISA DIRETO",
    "SOFISA DIRETO": "SOFISA DIRETO",
    "ABC": "BANCO ABC BRASIL",
    "ABC BRASIL": "BANCO ABC BRASIL",
    "BANCO ABC": "BANCO ABC BRASIL",
    "BANCO ABC BRASIL": "BANCO ABC BRASIL",
    "PINE": "BANCO PINE",
    "BANCO PINE": "BANCO PINE",
    "SICREDI": "SICREDI",
    "C6": "C6 BANK",
    "C6 BANK": "C6 BANK",
    "ORIGINAL": "BANCO ORIGINAL",
    "BANCO ORIGINAL": "BANCO ORIGINAL",
    "MASTER": "BANCO MASTER",
    "BANCO MASTER": "BANCO MASTER",
}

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


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = strip_accents(value).strip().upper()
    return cleaned or None


def normalize_issuer(value: str | None) -> str | None:
    key = _clean(value)
    if not key:
        return None
    if key in ISSUER_ALIASES:
        return ISSUER_ALIASES[key]
    for alias, canonical in ISSUER_ALIASES.items():
        if alias in key:
            return canonical
    return key


def normalize_asset_type(value: str | None) -> str | None:
    key = _clean(value)
    if not key:
        return None
    if key in ASSET_TYPE_ALIASES:
        return ASSET_TYPE_ALIASES[key]
    for alias, canonical in ASSET_TYPE_ALIASES.items():
        if alias in key:
            return canonical
    return None


def normalize_indexer(value: str | None) -> str | None:
    key = _clean(value)
    if not key:
        return None
    if key in INDEXER_ALIASES:
        return INDEXER_ALIASES[key]
    for alias, canonical in INDEXER_ALIASES.items():
        if alias in key:
            return canonical
    return None


def normalize_risk_profile(value: str | None) -> str | None:
    key = _clean(value)
    if not key:
        return None
    if key in RISK_PROFILE_ALIASES:
        return RISK_PROFILE_ALIASES[key]
    for alias, canonical in RISK_PROFILE_ALIASES.items():
        if alias in key:
            return canonical
    return None


def normalize_liquidity(value: str | None) -> str | None:
    key = _clean(value)
    if not key:
        return None
    if key in LIQUIDITY_ALIASES:
        return LIQUIDITY_ALIASES[key]
    for alias, canonical in LIQUIDITY_ALIASES.items():
        if alias in key:
            return canonical
    return None
