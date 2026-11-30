"""Deterministic Portuguese text parser that extracts LCA & LCI offers from YouTube metadata/transcripts."""

from __future__ import annotations

import re
from typing import Any

from src.domain.normalizer import ISSUER_ALIASES, strip_accents

# Matches e.g. "LCA Banco ABC Brasil 94,5% do CDI", "LCI Inter IPCA + 7,10% a.a.", "LCA BTG Prefixada 12,8% a.a."
_OFFER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "CDI",
        re.compile(
            r"\b(?P<tipo>LCA|LCI)\b(?P<ctx>.{0,80}?)(?P<taxa>\d{2,3}(?:[.,]\d{1,2})?)\s*%\s*(?:do\s+)?CDI\b",
            re.IGNORECASE,
        ),
    ),
    (
        "IPCA",
        re.compile(
            r"\b(?P<tipo>LCA|LCI)\b(?P<ctx>.{0,80}?)IPCA\s*\+\s*(?P<taxa>\d{1,2}(?:[.,]\d{1,2})?)\s*%",
            re.IGNORECASE,
        ),
    ),
    (
        "PREFIXADO",
        re.compile(
            r"\b(?P<tipo>LCA|LCI)\b(?P<ctx>.{0,80}?)(?:pre(?:fixad[ao])?\s*(?:de\s*)?)?(?P<taxa>\d{1,2}(?:[.,]\d{1,2})?)\s*%\s*(?:a\.?a\.?|ao\s+ano)",
            re.IGNORECASE,
        ),
    ),
]

_YEARS_RE = re.compile(r"(\d{1,2})\s*(?:anos?|a\b)", re.IGNORECASE)
_MONTHS_RE = re.compile(r"(\d{1,2})\s*(?:meses|m[eê]s)", re.IGNORECASE)
_DAYS_RE = re.compile(r"(\d{3,4})\s*dias?", re.IGNORECASE)


def _detect_issuer(window: str) -> str | None:
    cleaned = strip_accents(window).upper()
    # Sort longest aliases first so "BANCO DO BRASIL" beats "BB", "BTG PACTUAL" beats "BTG"
    for alias in sorted(ISSUER_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", cleaned):
            return ISSUER_ALIASES[alias]
    return None


def _detect_maturity_days(window: str, tipo: str, indexador: str) -> int:
    if m := _DAYS_RE.search(window):
        days = int(m.group(1))
        if 180 <= days <= 3650:
            return days
    if m := _MONTHS_RE.search(window):
        months = int(m.group(1))
        if 6 <= months <= 120:
            return months * 30
    if m := _YEARS_RE.search(window):
        years = int(m.group(1))
        if 1 <= years <= 10:
            return years * 365
    # Sensible CMN defaults when horizon wasn't explicitly spoken in the snippet
    if indexador == "IPCA":
        return 1095
    return 365 if tipo == "LCI" else 270


def _detect_liquidity(window: str) -> str:
    low = strip_accents(window).lower()
    if any(k in low for k in ("liquidez diaria", "apos carencia", "resgate diario", "apos 9 meses", "apos 12 meses")):
        return "DIARIA_APOS_CARENCIA"
    return "NO_VENCIMENTO"


def extract_offers_from_text(
    text: str,
    *,
    video_id: str,
    canal: str,
    titulo_video: str,
    url_video: str,
    data_publicacao: str,
) -> list[dict[str, Any]]:
    """Extracts structured LCA/LCI offer mentions from a YouTube video's title/description/transcript."""
    if not text:
        return []

    extracted: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str, float]] = set()
    clean_text = re.sub(r"\s+", " ", text)

    for indexador, pattern in _OFFER_PATTERNS:
        for match in pattern.finditer(clean_text):
            tipo = match.group("tipo").upper()
            taxa_str = match.group("taxa").replace(",", ".")
            try:
                taxa_val = float(taxa_str)
            except ValueError:
                continue

            # Plausibility bounds to avoid false positives (e.g. "100% seguro", "2026%")
            if indexador == "CDI" and not (75.0 <= taxa_val <= 115.0):
                continue
            if indexador == "IPCA" and not (3.0 <= taxa_val <= 12.5):
                continue
            if indexador == "PREFIXADO" and not (8.0 <= taxa_val <= 18.0):
                continue

            start = max(0, match.start() - 60)
            end = min(len(clean_text), match.end() + 90)
            window = clean_text[start:end]

            emissor = _detect_issuer(window) or _detect_issuer(titulo_video)
            if not emissor:
                continue

            dedup_key = (emissor, tipo, indexador, round(taxa_val, 2))
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            prazo_dias = _detect_maturity_days(window, tipo, indexador)
            liquidez = _detect_liquidity(window)

            if indexador == "CDI":
                taxa_formatada = f"{taxa_val:.1f}% do CDI"
            elif indexador == "IPCA":
                taxa_formatada = f"IPCA + {taxa_val:.2f}% a.a."
            else:
                taxa_formatada = f"{taxa_val:.2f}% a.a. (Prefixado)"

            extracted.append(
                {
                    "emissor": emissor,
                    "tipo_ativo": tipo,
                    "indexador": indexador,
                    "taxa_valor": round(taxa_val, 2),
                    "taxa_formatada": taxa_formatada,
                    "prazo_dias": prazo_dias,
                    "liquidez_tipo": liquidez,
                    "corretora_plataforma": "Corretoras BR / App do Emissor",
                    "aplicacao_minima_brl": 1000.0,
                    "video_id": video_id,
                    "canal_youtube": canal,
                    "titulo_video": titulo_video,
                    "url_video": url_video,
                    "data_publicacao": data_publicacao,
                    "trecho_evidencia": window.strip()[:180],
                }
            )
    return extracted
