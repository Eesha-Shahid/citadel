"""The scoreboard's maths. If these are wrong, every number in the post is wrong."""

import pytest

from evals.metrics import first_hit, score


def test_first_hit_is_the_position_of_the_first_result_from_the_right_page():
    assert first_hit([4, 7, 7, 2], expected_page=7) == 2


def test_first_hit_is_none_when_the_page_never_shows_up():
    assert first_hit([4, 5, 6], expected_page=7) is None


def test_scores_from_known_positions():
    # Found 1st, found 2nd, found 4th, missed.
    result = score([1, 2, 4, None])

    assert result.questions == 4
    assert result.hit_at_1 == 0.25
    assert result.hit_at_5 == 0.75
    assert result.mrr == pytest.approx((1 + 1 / 2 + 1 / 4 + 0) / 4)


def test_found_6th_counts_for_mrr_but_not_hit_at_5():
    result = score([6])

    assert result.hit_at_5 == 0
    assert result.mrr == pytest.approx(1 / 6)


def test_no_questions_scores_zero_instead_of_crashing():
    assert score([]).mrr == 0
