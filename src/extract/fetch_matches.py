"""Fetch match data for all leagues and seasons from OpenLigaDB."""

from __future__ import annotations

from typing import Any

from src.config import COMPLETE_SEASON_MATCHES, LEAGUES, RAW_DIR, SEASONS
from src.extract.openligadb_api import OpenLigaDBClient


def _match_completeness(data: Any) -> str:
    if not isinstance(data, list) or len(data) == 0:
        return "EMPTY"
    total = len(data)
    finished = sum(1 for m in data if m.get("matchIsFinished") is True)
    if total == COMPLETE_SEASON_MATCHES and finished == COMPLETE_SEASON_MATCHES:
        return "COMPLETE"
    return f"INCOMPLETE ({finished}/{total} finished, expected {COMPLETE_SEASON_MATCHES})"


def fetch_all_matches(
    client: OpenLigaDBClient | None = None,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
    force: bool = False,
) -> list[dict[str, Any]]:
    """Fetch match JSON for every league-season combination."""
    client = client or OpenLigaDBClient()
    leagues = leagues or LEAGUES
    seasons = seasons or SEASONS
    inventory: list[dict[str, Any]] = []

    for league in leagues:
        for season in seasons:
            target = RAW_DIR / f"{league}_{season}.json"
            row = client.fetch_and_cache(
                path=f"getmatchdata/{league}/{season}",
                target_path=target,
                endpoint_type="matches",
                league=league,
                season=season,
                force=force,
                completeness_fn=_match_completeness,
            )
            inventory.append(row)
            print(
                f"[matches] {league} {season}: {row['extraction_status']} "
                f"({row['record_count']} records) -> {row['completeness_status']}"
            )
    return inventory
