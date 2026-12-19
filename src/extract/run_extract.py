"""Extraction runner that collects all 128 OpenLigaDB datasets and writes inventory.csv."""

from __future__ import annotations

import argparse
import pandas as pd

from src.config import RAW_DIR
from src.extract.openligadb_api import OpenLigaDBClient
from src.extract.fetch_matches import fetch_all_matches
from src.extract.fetch_tables import fetch_all_tables
from src.extract.fetch_teams import fetch_all_teams
from src.extract.fetch_goalgetters import fetch_all_goalgetters


def run_extraction(force: bool = False) -> pd.DataFrame:
    client = OpenLigaDBClient()
    rows = []
    rows.extend(fetch_all_matches(client=client, force=force))
    rows.extend(fetch_all_tables(client=client, force=force))
    rows.extend(fetch_all_teams(client=client, force=force))
    rows.extend(fetch_all_goalgetters(client=client, force=force))

    df_inv = pd.DataFrame(rows)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    inv_path = RAW_DIR / "inventory.csv"
    df_inv.to_csv(inv_path, index=False, encoding="utf-8")
    print(f"\nInventory saved to {inv_path} ({len(df_inv)} entries)")
    print(df_inv.groupby(["endpoint_type", "extraction_status"]).size())
    return df_inv


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract OpenLigaDB raw JSON datasets.")
    parser.add_argument("--force", action="store_true", help="Re-download cached files.")
    args = parser.parse_args()
    run_extraction(force=args.force)
