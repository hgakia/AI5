from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings for the YouTube LCA & LCI MCP server.

    Runs 100% in memory (RAM): Polars DataFrames + live YouTube (Data API v3 / public RSS +
    captions) + BCB SGS macro series (Selic, CDI, IPCA), with deterministic RAM seed fallback.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "mcp-youtube-lca-lci"
    environment: str = "production"
    port: int = 18081
    log_level: str = "INFO"

    google_cloud_project: str = ""
    enable_cloud_trace: bool | None = None
    otel_service_name: str = "mcp-youtube-lca-lci"

    cache_ttl_seconds: int = 3600
    http_timeout_seconds: float = 12.0
    default_max_rows: int = 25
    max_allowed_rows: int = 50
    enable_live_http_fetch: bool = False

    # YouTube Data API v3 (optional; when empty, live mode falls back to YouTube RSS + captions)
    youtube_api_key: str = ""
    youtube_search_api_url: str = "https://www.googleapis.com/youtube/v3/search"
    youtube_videos_api_url: str = "https://www.googleapis.com/youtube/v3/videos"
    youtube_rss_base_url: str = "https://www.youtube.com/feeds/videos.xml"
    youtube_channel_ids: str = ""
    youtube_default_search_query: str = "melhores LCA LCI renda fixa semana"

    # Banco Central do Brasil (BCB SGS) public macro rate series
    bcb_sgs_selic_url: str = (
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json"
    )
    bcb_sgs_cdi_url: str = (
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.4389/dados/ultimos/1?formato=json"
    )
    bcb_sgs_ipca_12m_url: str = (
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.13522/dados/ultimos/1?formato=json"
    )

    # Default macro reference benchmarks when offline (updated dynamically in live mode)
    fallback_selic_anual_pct: float = 14.25
    fallback_cdi_anual_pct: float = 14.15
    fallback_ipca_12m_pct: float = 4.85


settings = Settings()
