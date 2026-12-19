"""Fetch goalgetters per league-season from OpenLigaDB."""

from __future__ import annotations

from typing import Any

from src.config import LEAGUES, RAW_GOALGETTERS_DIR, SEASONS
from src.extract.openligadb_api import OpenLigaDBClient


def fetch_all_goalgetters(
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
            target = RAW_GOALGETTERS_DIR / f"{league}_{season}_goalgetters.json"
            row = client.fetch_and_cache(
                path=f"getgoalgetters/{league}/{season}",
                target_path=target,
                endpoint_type="goalgetters",
                league=league,
                season=season,
                force=force,
            )
            inventory.append(row)
            print(f"[goalgetters] {league} {season}: {row['extraction_status']} ({row['record_count']} scorers)")
    return inventory
