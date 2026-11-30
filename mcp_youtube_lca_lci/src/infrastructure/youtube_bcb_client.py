"""Async HTTP client for YouTube (Data API v3 / public RSS + captions) and BCB SGS macro series.

Supports three live ingestion paths when ``ENABLE_LIVE_HTTP_FETCH=true``:
1. YouTube Data API v3 search + statistics (when ``YOUTUBE_API_KEY`` is set).
2. Zero-key YouTube public channel Atom/RSS feeds (when ``YOUTUBE_CHANNEL_IDS`` is configured)
   enriched with Portuguese captions via ``youtube-transcript-api`` when installed.
3. Official Banco Central do Brasil (BCB SGS) live rates for Selic (432), CDI (4389) and IPCA 12m (13522).

Always falls back deterministically to the in-memory Polars RAM seed so offline tests and
environments without API keys work reliably with sub-second latency.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import xml.etree.ElementTree as ET
from typing import Any

import httpx
import polars as pl

from src.config import settings
from src.domain.finance_math import minimum_cmn_lockup_days
from src.domain.transcript_extractor import extract_offers_from_text
from src.infrastructure.fallback_seed import (
    CURATED_YOUTUBE_SOURCES,
    build_fallback_offers_df,
    build_fallback_solvency_df,
    build_fallback_videos_df,
    enrich_offers_dataframe,
)
from src.infrastructure.memory_cache import memory_cache

logger = logging.getLogger(__name__)

_ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def _fetch_transcript_sync(video_id: str) -> str:
    """Best-effort Portuguese transcript fetch via youtube-transcript-api (optional dependency)."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore[import-not-found]

        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            chunks = YouTubeTranscriptApi.get_transcript(video_id, languages=["pt", "pt-BR", "pt-PT"])
            return " ".join(c.get("text", "") for c in chunks)[:12000]
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=["pt", "pt-BR", "pt-PT"])
        return " ".join(getattr(snippet, "text", "") for snippet in fetched)[:12000]
    except Exception:  # noqa: BLE001
        return ""


class YoutubeBcbClient:
    """Fetches weekly YouTube fixed-income videos and BCB SGS macro benchmarks in memory."""

    def __init__(self, timeout_seconds: float = settings.http_timeout_seconds) -> None:
        self._timeout = timeout_seconds

    async def get_macro_rates(self) -> tuple[dict[str, Any], str]:
        cached = memory_cache.get("macro_rates_bcb_sgs")
        if cached is not None:
            return cached

        rates: dict[str, Any] = {
            "selic_anual_pct": settings.fallback_selic_anual_pct,
            "cdi_anual_pct": settings.fallback_cdi_anual_pct,
            "ipca_12m_pct": settings.fallback_ipca_12m_pct,
            "data_referencia": dt.date.today().isoformat(),
        }
        origin = "fallback_seed_ram"

        if settings.enable_live_http_fetch:
            try:
                async with httpx.AsyncClient(
                    timeout=min(self._timeout, 8.0),
                    follow_redirects=True,
                    headers={"User-Agent": "mcp-youtube-lca-lci/0.1.0"},
                ) as client:
                    selic_r, cdi_r, ipca_r = await asyncio.gather(
                        client.get(settings.bcb_sgs_selic_url),
                        client.get(settings.bcb_sgs_cdi_url),
                        client.get(settings.bcb_sgs_ipca_12m_url),
                        return_exceptions=True,
                    )
                updated = False
                for key, resp in (
                    ("selic_anual_pct", selic_r),
                    ("cdi_anual_pct", cdi_r),
                    ("ipca_12m_pct", ipca_r),
                ):
                    if isinstance(resp, httpx.Response) and resp.status_code == 200:
                        payload = resp.json()
                        if isinstance(payload, list) and payload and "valor" in payload[-1]:
                            rates[key] = round(float(str(payload[-1]["valor"]).replace(",", ".")), 2)
                            updated = True
                if updated:
                    origin = "http_bcb_sgs"
            except Exception as exc:  # noqa: BLE001
                logger.info(
                    "bcb_sgs_live_fetch_failed_using_seed",
                    extra={"error_type": type(exc).__name__, "error": str(exc)},
                )

        memory_cache.set("macro_rates_bcb_sgs", rates, source_type=origin)
        return rates, origin

    async def _fetch_youtube_api_v3(self, janela_dias: int) -> list[dict[str, Any]]:
        if not settings.youtube_api_key:
            return []
        published_after = (
            dt.datetime.now(dt.UTC) - dt.timedelta(days=max(janela_dias, 7))
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

        async with httpx.AsyncClient(timeout=self._timeout, follow_redirects=True) as client:
            search_resp = await client.get(
                settings.youtube_search_api_url,
                params={
                    "part": "snippet",
                    "q": settings.youtube_default_search_query,
                    "type": "video",
                    "order": "date",
                    "relevanceLanguage": "pt",
                    "regionCode": "BR",
                    "publishedAfter": published_after,
                    "maxResults": 15,
                    "key": settings.youtube_api_key,
                },
            )
            if search_resp.status_code != 200:
                return []
            items = search_resp.json().get("items", [])
            video_ids = [
                it["id"]["videoId"]
                for it in items
                if isinstance(it.get("id"), dict) and it["id"].get("videoId")
            ]
            if not video_ids:
                return []

            stats_map: dict[str, dict[str, int]] = {}
            stats_resp = await client.get(
                settings.youtube_videos_api_url,
                params={
                    "part": "statistics,snippet",
                    "id": ",".join(video_ids),
                    "key": settings.youtube_api_key,
                },
            )
            full_descriptions: dict[str, str] = {}
            if stats_resp.status_code == 200:
                for v in stats_resp.json().get("items", []):
                    vid = v.get("id", "")
                    st = v.get("statistics", {})
                    stats_map[vid] = {
                        "views": int(st.get("viewCount", 0) or 0),
                        "likes": int(st.get("likeCount", 0) or 0),
                    }
                    full_descriptions[vid] = (v.get("snippet") or {}).get("description", "")

            videos: list[dict[str, Any]] = []
            for it in items:
                vid = (it.get("id") or {}).get("videoId")
                if not vid:
                    continue
                sn = it.get("snippet") or {}
                pub = (sn.get("publishedAt") or dt.date.today().isoformat())[:10]
                transcript = await asyncio.to_thread(_fetch_transcript_sync, vid)
                desc = full_descriptions.get(vid) or sn.get("description", "")
                videos.append(
                    {
                        "video_id": vid,
                        "canal_youtube": sn.get("channelTitle", "Canal YouTube BR"),
                        "titulo_video": sn.get("title", ""),
                        "url_video": f"https://www.youtube.com/watch?v={vid}",
                        "data_publicacao": pub,
                        "visualizacoes": stats_map.get(vid, {}).get("views", 0),
                        "curtidas": stats_map.get(vid, {}).get("likes", 0),
                        "texto_completo": f"{sn.get('title', '')} {desc} {transcript}",
                        "resumo_transcricao": (transcript or desc or sn.get("title", ""))[:320],
                    }
                )
            return videos

    async def _fetch_youtube_rss(self, janela_dias: int) -> list[dict[str, Any]]:
        channel_ids = [
            cid.strip() for cid in settings.youtube_channel_ids.split(",") if cid.strip()
        ]
        if not channel_ids:
            return []

        cutoff = dt.date.today() - dt.timedelta(days=max(janela_dias, 7))
        videos: list[dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=self._timeout, follow_redirects=True) as client:
            for cid in channel_ids:
                resp = await client.get(settings.youtube_rss_base_url, params={"channel_id": cid})
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.text)
                channel_title = (
                    root.findtext("atom:title", default="Canal YouTube BR", namespaces=_ATOM_NS)
                    or "Canal YouTube BR"
                )
                for entry in root.findall("atom:entry", _ATOM_NS):
                    vid = entry.findtext("yt:videoId", default="", namespaces=_ATOM_NS)
                    title = entry.findtext("atom:title", default="", namespaces=_ATOM_NS)
                    pub_raw = entry.findtext("atom:published", default="", namespaces=_ATOM_NS)[:10]
                    desc = entry.findtext(
                        "media:group/media:description", default="", namespaces=_ATOM_NS
                    )
                    if not vid or not pub_raw:
                        continue
                    try:
                        pub_date = dt.date.fromisoformat(pub_raw)
                    except ValueError:
                        continue
                    if pub_date < cutoff:
                        continue
                    combined_preview = f"{title} {desc}".lower()
                    if not any(kw in combined_preview for kw in ("lca", "lci", "renda fixa")):
                        continue
                    transcript = await asyncio.to_thread(_fetch_transcript_sync, vid)
                    videos.append(
                        {
                            "video_id": vid,
                            "canal_youtube": channel_title,
                            "titulo_video": title,
                            "url_video": f"https://www.youtube.com/watch?v={vid}",
                            "data_publicacao": pub_raw,
                            "visualizacoes": 0,
                            "curtidas": 0,
                            "texto_completo": f"{title} {desc} {transcript}",
                            "resumo_transcricao": (transcript or desc or title)[:320],
                        }
                    )
        return videos

    async def _try_live_youtube_bundle(
        self, janela_dias: int, macro_rates: dict[str, Any]
    ) -> tuple[pl.DataFrame, pl.DataFrame, str] | None:
        if not settings.enable_live_http_fetch:
            return None

        raw_videos: list[dict[str, Any]] = []
        origin = "http_youtube_api_v3"
        try:
            if settings.youtube_api_key:
                raw_videos = await self._fetch_youtube_api_v3(janela_dias)
            if not raw_videos and settings.youtube_channel_ids:
                raw_videos = await self._fetch_youtube_rss(janela_dias)
                origin = "http_youtube_rss"
        except Exception as exc:  # noqa: BLE001
            logger.info(
                "youtube_live_fetch_failed_using_seed",
                extra={"error_type": type(exc).__name__, "error": str(exc)},
            )
            return None

        if not raw_videos:
            return None

        today = dt.date.today()
        extracted_offers: list[dict[str, Any]] = []
        video_rows: list[dict[str, Any]] = []

        for v in raw_videos:
            try:
                pub_dt = dt.date.fromisoformat(v["data_publicacao"])
                dias_atras = max(0, (today - pub_dt).days)
            except ValueError:
                dias_atras = 0

            mentions = extract_offers_from_text(
                v.get("texto_completo", ""),
                video_id=v["video_id"],
                canal=v["canal_youtube"],
                titulo_video=v["titulo_video"],
                url_video=v["url_video"],
                data_publicacao=v["data_publicacao"],
            )
            video_rows.append(
                {
                    "video_id": v["video_id"],
                    "canal_youtube": v["canal_youtube"],
                    "titulo_video": v["titulo_video"],
                    "url_video": v["url_video"],
                    "dias_atras": dias_atras,
                    "data_publicacao": v["data_publicacao"],
                    "visualizacoes": int(v.get("visualizacoes", 0)),
                    "curtidas": int(v.get("curtidas", 0)),
                    "sentimento_video": "LIVE_EXTRACTED",
                    "resumo_transcricao": v.get("resumo_transcricao", ""),
                    "ofertas_citadas_count": len(mentions),
                }
            )
            for idx_m, m in enumerate(mentions, start=1):
                min_cmn = minimum_cmn_lockup_days(m["tipo_ativo"], m["indexador"])
                carencia = max(min_cmn, int(m["prazo_dias"]))
                extracted_offers.append(
                    {
                        "oferta_id": f"LIVE-{v['video_id'][:8]}-{idx_m}",
                        "emissor": m["emissor"],
                        "tipo_ativo": m["tipo_ativo"],
                        "indexador": m["indexador"],
                        "taxa_valor": m["taxa_valor"],
                        "taxa_formatada": m["taxa_formatada"],
                        "prazo_dias": m["prazo_dias"],
                        "carencia_dias": carencia,
                        "liquidez_tipo": m["liquidez_tipo"],
                        "aplicacao_minima_brl": m["aplicacao_minima_brl"],
                        "corretora_plataforma": m["corretora_plataforma"],
                        "mencoes_videos_semana": 1,
                        "canais_citantes": m["canal_youtube"],
                        "video_id_principal": m["video_id"],
                        "url_video_principal": m["url_video"],
                        "dias_atras": dias_atras,
                        "data_publicacao": m["data_publicacao"],
                        "destaque_youtube": m["trecho_evidencia"],
                    }
                )

        if not extracted_offers:
            return None

        # Aggregate duplicate offers mentioned by multiple live videos
        grouped: dict[tuple[str, str, str, float], dict[str, Any]] = {}
        for off in extracted_offers:
            key = (off["emissor"], off["tipo_ativo"], off["indexador"], float(off["taxa_valor"]))
            if key not in grouped:
                grouped[key] = dict(off)
            else:
                grouped[key]["mencoes_videos_semana"] += 1
                if off["canais_citantes"] not in grouped[key]["canais_citantes"]:
                    grouped[key]["canais_citantes"] += f", {off['canais_citantes']}"

        videos_df = pl.DataFrame(video_rows)
        offers_df = enrich_offers_dataframe(
            list(grouped.values()),
            cdi_anual_pct=float(macro_rates["cdi_anual_pct"]),
            ipca_anual_pct=float(macro_rates["ipca_12m_pct"]),
        )
        return videos_df, offers_df, origin

    async def get_videos_and_offers_dfs(
        self, janela_dias: int = 7
    ) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any], str]:
        macro_rates, _ = await self.get_macro_rates()
        cache_key = f"youtube_lca_lci_bundle_{max(janela_dias, 30)}"
        cached = memory_cache.get(cache_key)
        if cached is not None:
            (videos_df, offers_df), origin = cached
            return videos_df, offers_df, macro_rates, origin

        live_bundle = await self._try_live_youtube_bundle(janela_dias, macro_rates)
        if live_bundle is not None:
            videos_df, offers_df, origin = live_bundle
            memory_cache.set(cache_key, (videos_df, offers_df), source_type=origin)
            return videos_df, offers_df, macro_rates, origin

        videos_df = build_fallback_videos_df()
        offers_df = build_fallback_offers_df(
            cdi_anual_pct=float(macro_rates["cdi_anual_pct"]),
            ipca_anual_pct=float(macro_rates["ipca_12m_pct"]),
        )
        memory_cache.set(cache_key, (videos_df, offers_df), source_type="fallback_seed_ram")
        return videos_df, offers_df, macro_rates, "fallback_seed_ram"

    async def get_solvency_df(self) -> tuple[pl.DataFrame, str]:
        cached = memory_cache.get("issuer_solvency_df")
        if cached is not None:
            return cached
        df = build_fallback_solvency_df()
        memory_cache.set("issuer_solvency_df", df, source_type="fallback_seed_ram")
        return df, "fallback_seed_ram"

    async def search_sources_catalog(
        self, termo_busca: str = "youtube lca lci bcb fgc", limite: int = 10
    ) -> tuple[list[dict[str, Any]], str]:
        tokens = [t.lower() for t in termo_busca.split() if len(t) > 2]
        filtered = []
        for item in CURATED_YOUTUBE_SOURCES:
            haystack = f"{item['nome']} {item['foco']} {item['tipo_fonte']} {item['id']}".lower()
            if not tokens or any(tok in haystack for tok in tokens):
                filtered.append(item)
        return (filtered or CURATED_YOUTUBE_SOURCES)[:limite], "memoria_interna"


youtube_bcb_client = YoutubeBcbClient()
