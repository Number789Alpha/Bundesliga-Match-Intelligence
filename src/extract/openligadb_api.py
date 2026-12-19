"""Polite, cached OpenLigaDB API client with retries and inventory logging."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from src.config import BASE_URL, MAX_RETRIES, RATE_LIMIT_SECONDS

logger = logging.getLogger(__name__)


class OpenLigaDBClient:
    """HTTP client for OpenLigaDB with rate limiting, retries, and disk caching."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        rate_limit_seconds: float = RATE_LIMIT_SECONDS,
        max_retries: int = MAX_RETRIES,
        timeout: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.rate_limit_seconds = rate_limit_seconds
        self.max_retries = max_retries
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "BundesligaMatchIntelligence/1.0"})
        self._last_call_ts: float = 0.0

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_call_ts
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)

    def fetch_json(self, path: str) -> tuple[Any | None, int | None, str | None]:
        """Fetch JSON from one OpenLigaDB endpoint with retries.

        Returns (data, http_status, error_message).
        """
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_status: int | None = None
        last_error: str | None = None

        for attempt in range(1, self.max_retries + 1):
            self._respect_rate_limit()
            try:
                resp = self.session.get(url, timeout=self.timeout)
                self._last_call_ts = time.monotonic()
                last_status = resp.status_code
                resp.raise_for_status()
                data = resp.json()
                return data, resp.status_code, None
            except (requests.exceptions.RequestException, ValueError) as exc:
                self._last_call_ts = time.monotonic()
                last_error = str(exc)
                logger.warning(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    self.max_retries,
                    url,
                    last_error,
                )
                if attempt < self.max_retries:
                    time.sleep(1.5 * attempt)

        return None, last_status, last_error

    def fetch_and_cache(
        self,
        path: str,
        target_path: Path,
        endpoint_type: str,
        league: str,
        season: int,
        force: bool = False,
        completeness_fn=None,
    ) -> dict[str, Any]:
        """Fetch endpoint JSON or read from cache, returning an inventory row."""
        target_path.parent.mkdir(parents=True, exist_ok=True)
        source_url = f"{self.base_url}/{path.lstrip('/')}"
        now_iso = datetime.now(timezone.utc).isoformat()

        if target_path.exists() and not force:
            data = json.loads(target_path.read_text(encoding="utf-8"))
            count = len(data) if isinstance(data, list) else (1 if data else 0)
            completeness = completeness_fn(data) if completeness_fn else ("NON_EMPTY" if count > 0 else "EMPTY")
            return {
                "file_name": str(target_path),
                "source_url": source_url,
                "endpoint_type": endpoint_type,
                "league": league,
                "season": season,
                "extracted_at_utc": now_iso,
                "http_status": 200,
                "record_count": count,
                "extraction_status": "CACHED",
                "completeness_status": completeness,
                "error_message": "",
            }

        data, status, error = self.fetch_json(path)
        if data is not None:
            target_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            count = len(data) if isinstance(data, list) else (1 if data else 0)
            completeness = completeness_fn(data) if completeness_fn else ("NON_EMPTY" if count > 0 else "EMPTY")
            return {
                "file_name": str(target_path),
                "source_url": source_url,
                "endpoint_type": endpoint_type,
                "league": league,
                "season": season,
                "extracted_at_utc": now_iso,
                "http_status": status,
                "record_count": count,
                "extraction_status": "SUCCESS",
                "completeness_status": completeness,
                "error_message": "",
            }

        return {
            "file_name": str(target_path),
            "source_url": source_url,
            "endpoint_type": endpoint_type,
            "league": league,
            "season": season,
            "extracted_at_utc": now_iso,
            "http_status": status or 0,
            "record_count": 0,
            "extraction_status": "FAILED",
            "completeness_status": "MISSING",
            "error_message": error or "Unknown error",
        }
