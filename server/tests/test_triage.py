
import pytest

from app.triage import (
    triage_complaint,
    cosine_similarity,
)


def test_valid_complaint_triage():
    result = triage_complaint(
        "The paneer was sour and smelled bad."
    )

    assert result["category"] in [
        "quality", "delay", "billing",
        "staff", "hygiene", "other"
    ]
    assert result["priority"] in ["P1", "P2", "P3"]
    assert result["sentiment"] in [
        "negative", "neutral", "positive"
    ]
    assert len(result["summary"]) >= 3
    assert result["needs_review"] is False


def test_glitch_complaint_retry():
    result = triage_complaint(
        "The counter staff were rude. #glitch"
    )

    assert result["category"] in [
        "quality", "delay", "billing",
        "staff", "hygiene", "other"
    ]
    assert result["needs_review"] is False


def test_cosine_similarity():
    result = cosine_similarity(
        [1, 0],
        [0, 1]
    )

    assert result == 0.0


def test_cosine_similarity_identical_vectors():
    result = cosine_similarity(
        [1, 2, 3],
        [1, 2, 3]
    )

    assert result == pytest.approx(1.0)


def test_cosine_similarity_different_lengths():
    with pytest.raises(ValueError):
        cosine_similarity([1, 2], [1, 2, 3])


import pytest

from app.triage import (
    triage_complaint,
    cosine_similarity,
)


def test_valid_complaint_triage():
    result = triage_complaint(
        "The paneer was sour and smelled bad."
    )

    assert result["category"] in [
        "quality", "delay", "billing",
        "staff", "hygiene", "other"
    ]
    assert result["priority"] in ["P1", "P2", "P3"]
    assert result["sentiment"] in [
        "negative", "neutral", "positive"
    ]
    assert len(result["summary"]) >= 3
    assert result["needs_review"] is False


def test_glitch_complaint_retry():
    result = triage_complaint(
        "The counter staff were rude. #glitch"
    )

    assert result["needs_review"] is False


def test_cosine_similarity():
    result = cosine_similarity([1, 0], [0, 1])
    assert result == 0.0


def test_cosine_similarity_identical_vectors():
    result = cosine_similarity([1, 2, 3], [1, 2, 3])
    assert result == pytest.approx(1.0)


def test_cosine_similarity_different_lengths():
    with pytest.raises(ValueError):
        cosine_similarity([1, 2], [1, 2, 3])
