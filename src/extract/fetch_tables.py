"""Fetch official league tables from OpenLigaDB for ground-truth validation."""

from __future__ import annotations

from typing import Any

from src.config import LEAGUES, RAW_TABLES_DIR, SEASONS
from src.extract.openligadb_api import OpenLigaDBClient


def _table_completeness(data: Any) -> str:
    if not isinstance(data, list) or len(data) == 0:
        return "EMPTY"
    return "COMPLETE" if len(data) == 18 else f"UNEXPECTED_COUNT ({len(data)})"


def fetch_all_tables(
    client: OpenLigaDBClient | None = None,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
    force: bool = False,
) -> list[dict[str, Any]]:
    client = client or OpenLigaDBClient()
    leagues = leagues or LEAGUES
    seasons = seasons or SEASONS
    inventory: list[dict[str, Any]] = []

    for league in leagues:
        for season in seasons:
            target = RAW_TABLES_DIR / f"{league}_{season}_table.json"
            row = client.fetch_and_cache(
                path=f"getbltable/{league}/{season}",
                target_path=target,
                endpoint_type="official_table",
                league=league,
                season=season,
                force=force,
                completeness_fn=_table_completeness,
            )
            inventory.append(row)
            print(f"[tables] {league} {season}: {row['extraction_status']} ({row['record_count']} teams)")
    return inventory
