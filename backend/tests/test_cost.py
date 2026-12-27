"""What a question costs, counted from the tokens Gemini reports."""

from __future__ import annotations

import pytest

from app.answers.cost import UNKNOWN_REQUEST_USD, metered, record_usage
from app.answers.gemini import GeminiAnswerError, GeminiAnswerProvider, GeminiTransportError
from tests.test_gemini_provider import _request

USAGE = {"promptTokenCount": 1_000_000, "candidatesTokenCount": 100_000, "thoughtsTokenCount": 300_000,
         "totalTokenCount": 1_400_000}


def test_thinking_is_paid_for_like_the_answer() -> None:
    with metered() as meter:
        record_usage(USAGE)
    assert meter.usd == pytest.approx(0.30 + 0.4 * 2.50)


def test_requests_of_one_question_add_up_and_the_next_question_starts_at_zero() -> None:
    with metered() as first:
        record_usage(USAGE)
        record_usage(USAGE)
    with metered() as second:
        pass
    assert first.usd == pytest.approx(2 * 1.30)
    assert second.usd == 0


@pytest.mark.parametrize("usage", [None, {}, {"promptTokenCount": "many"}])
def test_a_request_without_a_token_count_is_counted_as_expensive(usage: object) -> None:
    with metered() as meter:
        record_usage(usage)
    assert meter.usd == UNKNOWN_REQUEST_USD


def test_the_price_can_change_with_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_USD_PER_MILLION_INPUT", "1")
    monkeypatch.setenv("GEMINI_USD_PER_MILLION_OUTPUT", "10")
    with metered() as meter:
        record_usage(USAGE)
    assert meter.usd == pytest.approx(1 + 4)


def test_scripts_without_a_meter_still_work() -> None:
    record_usage(USAGE)


class _Client:
    def __init__(self, *replies: object) -> None:
        self._replies = list(replies)

    def generate(self, model_name: str, body: dict[str, object]) -> dict[str, object]:
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _spent(*replies: object) -> float:
    provider = GeminiAnswerProvider("key", "gemini-test", client=_Client(*replies), sleeper=lambda _s: None,
                                    max_attempts=len(replies))
    with metered() as meter, pytest.raises(GeminiAnswerError):
        provider.generate(_request())
    return meter.usd


def test_a_failed_question_still_counts_what_it_cost() -> None:
    assert _spent({"usageMetadata": USAGE, "candidates": []}) == pytest.approx(1.30)


def test_a_request_that_timed_out_may_still_be_paid_for() -> None:
    assert _spent(GeminiTransportError("timeout")) == UNKNOWN_REQUEST_USD


def test_a_refused_request_costs_nothing() -> None:
    assert _spent(GeminiTransportError("http", status_code=401)) == 0
