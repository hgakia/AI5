"""Secure secret resolution backed by Google Secret Manager (with local env override)."""

from __future__ import annotations

import logging
import os
from functools import lru_cache

from .config import get_settings, is_managed_runtime

logger = logging.getLogger(__name__)


class SecretNotFoundError(RuntimeError):
    """Raised when a secret cannot be resolved from any source."""


@lru_cache(maxsize=32)
def get_secret(secret_id: str, *, env_override: str | None = None, version: str = "latest") -> str:
    """Fetches a secret from Google Secret Manager or a local dev env override."""
    if env_override and os.getenv(env_override) and not is_managed_runtime():
        logger.info("secret_resolved", extra={"secret_id": secret_id, "source": "env"})
        return os.environ[env_override]

    settings = get_settings()
    if not settings.project_id:
        raise SecretNotFoundError(
            f"GOOGLE_CLOUD_PROJECT is not set; cannot read secret '{secret_id}'."
        )

    try:
        from google.cloud import secretmanager

        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{settings.project_id}/secrets/{secret_id}/versions/{version}"
        payload = client.access_secret_version(request={"name": name}).payload.data
        logger.info("secret_resolved", extra={"secret_id": secret_id, "source": "secret_manager"})
        return payload.decode("utf-8").strip()
    except Exception as exc:  # noqa: BLE001
        raise SecretNotFoundError(
            f"Unable to access secret '{secret_id}' in project '{settings.project_id}': {exc}"
        ) from exc
