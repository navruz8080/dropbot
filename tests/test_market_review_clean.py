import pytest
from fastapi import HTTPException

from webapp.api.market import clean_review


def test_clean_review_keeps_score_and_trims_text():
    assert clean_review(5, "  нормально  ") == (5, "нормально")
    assert clean_review(1, "   ") == (1, None)
    assert clean_review(3, None) == (3, None)


def test_clean_review_rejects_bad_score_and_long_text():
    with pytest.raises(HTTPException):
        clean_review(0, None)
    with pytest.raises(HTTPException):
        clean_review(6, "ок")
    with pytest.raises(HTTPException):
        clean_review(True, None)
    with pytest.raises(HTTPException):
        clean_review(4, "x" * 501)
