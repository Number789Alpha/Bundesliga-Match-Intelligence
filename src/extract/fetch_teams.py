"""Fetch available teams per league-season from OpenLigaDB."""

from __future__ import annotations

from typing import Any

from src.config import LEAGUES, RAW_TEAMS_DIR, SEASONS
from src.extract.openligadb_api import OpenLigaDBClient


def _teams_completeness(data: Any) -> str:
    if not isinstance(data, list) or len(data) == 0:
        return "EMPTY"
    return "COMPLETE" if len(data) == 18 else f"UNEXPECTED_COUNT ({len(data)})"


def fetch_all_teams(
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
            target = RAW_TEAMS_DIR / f"{league}_{season}_teams.json"
            row = client.fetch_and_cache(
                path=f"getavailableteams/{league}/{season}",
                target_path=target,
                endpoint_type="teams",
                league=league,
                season=season,
                force=force,
                completeness_fn=_teams_completeness,
            )
            inventory.append(row)
            print(f"[teams] {league} {season}: {row['extraction_status']} ({row['record_count']} teams)")
    return inventory
