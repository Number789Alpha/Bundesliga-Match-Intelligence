"""Unit tests for score extraction and OpenLigaDB match flattening."""

from __future__ import annotations

from src.transform.flatten_json import extract_scores, flatten_matches_payload


def test_extract_scores_uses_result_type_id_not_order():
    # Deliberately put Endergebnis FIRST and Halbzeitergebnis SECOND
    results = [
        {"resultTypeID": 2, "resultName": "Endergebnis", "pointsTeam1": 3, "pointsTeam2": 1},
        {"resultTypeID": 1, "resultName": "Halbzeitergebnis", "pointsTeam1": 0, "pointsTeam2": 1},
    ]
    assert extract_scores(results) == (0, 1, 3, 1)


def test_extract_scores_handles_missing_halftime():
    results = [
        {"resultTypeID": 2, "resultName": "Endergebnis", "pointsTeam1": 2, "pointsTeam2": 2},
    ]
    assert extract_scores(results) == (None, None, 2, 2)


def test_flatten_matches_payload_preserves_null_attendance():
    payload = [
        {
            "matchID": 1001,
            "matchDateTimeUTC": "2024-08-23T18:30:00Z",
            "lastUpdateDateTime": "2024-08-24T10:00:00Z",
            "matchIsFinished": True,
            "group": {"groupOrderID": 1},
            "team1": {"teamId": 1, "teamName": "Club A", "shortName": "A"},
            "team2": {"teamId": 2, "teamName": "Club B", "shortName": "B"},
            "location": {"locationID": 10, "locationCity": "Berlin", "locationStadium": "Arena"},
            "numberOfViewers": None,
            "matchResults": [
                {"resultTypeID": 1, "resultName": "Halbzeitergebnis", "pointsTeam1": 1, "pointsTeam2": 0},
                {"resultTypeID": 2, "resultName": "Endergebnis", "pointsTeam1": 2, "pointsTeam2": 1},
            ],
            "goals": [
                {"goalID": 500, "matchMinute": 10, "goalGetterID": 9, "goalGetterName": "Striker", "scoreTeam1": 1, "scoreTeam2": 0, "isPenalty": False, "isOwnGoal": False, "isOvertime": False},
            ],
        }
    ]
    matches, goals, teams, venues = flatten_matches_payload(payload, "bl1", 2024)
    assert len(matches) == 1
    assert matches[0]["attendance"] is None
    assert matches[0]["home_goals_ft"] == 2
    assert len(goals) == 1
    assert len(teams) == 2
    assert len(venues) == 1
