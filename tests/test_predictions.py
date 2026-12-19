"""Unit tests for probability calibration and Brier score."""

from __future__ import annotations

import numpy as np

from src.models.predictions import match_outcome_probs, multiclass_brier_score, scoreline_matrix


def test_match_outcome_probs_sum_to_one_and_favor_stronger_team():
    pr = match_outcome_probs(rating_home=1750, rating_away=1450, home_bonus=65)
    assert abs((pr["p_home"] + pr["p_draw"] + pr["p_away"]) - 1.0) < 1e-9
    assert pr["p_home"] > pr["p_away"]


def test_scoreline_matrix_normalized():
    mat = scoreline_matrix(1.8, 1.1, max_goals=7)
    assert mat.shape == (8, 8)
    assert abs(mat.sum() - 1.0) < 1e-9


def test_multiclass_brier_score_perfect_and_uniform():
    perfect = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    outcomes = np.array([0, 2])
    assert multiclass_brier_score(perfect, outcomes) == 0.0
    uniform = np.full((2, 3), 1.0 / 3.0)
    assert abs(multiclass_brier_score(uniform, outcomes) - (2.0 / 3.0)) < 1e-9
