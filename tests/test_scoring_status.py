from src.scoring import score_row
from src.scoring.taxonomy import classify_error


def test_transport_and_generation_failures_are_distinct():
    args = ({}, "", {}, False)
    assert classify_error(*args, "error") == "api_error"
    assert classify_error(*args, "length", truncated=True) == "truncated"
    assert classify_error(*args, "stop") == "empty_response"


def test_truncation_takes_precedence_over_empty_response():
    assert classify_error({}, "", {}, False, "stop", truncated=True) == "truncated"


def test_content_filter_is_blocked_rather_than_complete():
    row = {
        "english_name_cbro": "Greater Rhea",
        "model_response": "Ema... let me think: the",
        "finish_reason": "content_filter",
        "truncated": "False",
    }
    scored = score_row(row, {})
    assert scored["generation_status"] == "blocked"
    assert scored["error_type"] == "blocked"
    assert scored["acceptable_match"] is False
