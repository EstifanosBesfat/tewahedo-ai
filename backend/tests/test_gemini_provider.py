"""Gemini provider tests. These tests do not call the network or use a real key."""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path

import pytest

from app.answers.gemini import (
    DEFAULT_MODEL,
    GeminiAnswerError,
    GeminiAnswerProvider,
    GeminiConfigError,
    GeminiTransportError,
    build_gemini_client,
    gemini_provider_from_env,
)
from app.answers.schemas import AnswerGenerationRequest, SourcePassage

FAKE_KEY = "test-key-not-real"


class FakeGemini:
    def __init__(
        self,
        payload: dict[str, object] | None = None,
        error: BaseException | None = None,
        script: list[object] | None = None,
        check: object | None = None,
    ) -> None:
        self.payload = payload
        self.error = error
        self.script = list(script or [])
        self.check = check or _check_payload("supported")
        self.calls: list[dict[str, object]] = []
        self.checks: list[dict[str, object]] = []

    def generate(self, model_name: str, body: dict[str, object]) -> dict[str, object]:
        if "claims" in body["generationConfig"]["responseJsonSchema"]["properties"]:
            self.checks.append(body)
            if isinstance(self.check, BaseException):
                raise self.check
            return self.check
        self.calls.append({"model": model_name, "body": body})
        if self.script:
            item = self.script.pop(0)
            if isinstance(item, BaseException):
                raise item
            if not isinstance(item, dict):
                raise AssertionError("scripted Gemini payloads must be objects")
            return item
        if self.error is not None:
            raise self.error
        if self.payload is None:
            raise AssertionError("FakeGemini needs a payload")
        return self.payload


def _passage() -> SourcePassage:
    return SourcePassage(
        rank=1,
        document_id="10commandments",
        source_filename="10commandments.pdf",
        parent_chunk_id="10commandments:chunk-0032",
        page_start=11,
        page_end=11,
        extraction_method="ocr",
        source_quality_score=80,
        text="ሰንበትን የማክበር ትእዛዝ ከሕግ አስቀድሞ ተሰጠ",
        retrieved_units=[],
    )


def _request(
    passages: list[SourcePassage] | None = None,
    contradictory: bool = False,
) -> AnswerGenerationRequest:
    return AnswerGenerationRequest(
        question_id="direct-02",
        question="ሰንበትን የማክበር ትእዛዝ መቼ ተሰጠ?",
        language="am",
        passages=passages if passages is not None else [_passage()],
        contradictory=contradictory,
    )


def _source(
    parent_chunk_id: str = "10commandments:chunk-0032",
    relevance: str = "high",
    quotes: list[str] | None = None,
) -> dict[str, object]:
    default = ["ሰንበትን የማክበር ትእዛዝ ከሕግ አስቀድሞ ተሰጠ"]
    return {
        "parent_chunk_id": parent_chunk_id,
        "relevance": relevance,
        "quotes": default if quotes is None else quotes,
    }


def _model_json(**overrides: object) -> str:
    payload: dict[str, object] = {
        "answer_text": "ከተመለሰው ምንጭ የሰንበት ትእዛዝ ከሕግ አስቀድሞ ተሰጥቷል።",
        "abstained": False,
        "abstention_code": "none",
        "sources": [_source()],
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False)


def _gemini_payload(content: str, thought: str | None = None, finish: str = "STOP") -> dict[str, object]:
    parts: list[dict[str, object]] = []
    if thought is not None:
        parts.append({"text": thought, "thought": True})
    parts.append({"text": content})
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": parts},
                "finishReason": finish,
            }
        ]
    }


def test_missing_api_key_fails_before_a_client_exists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr("app.answers.env.backend_env_path", lambda: tmp_path / "missing.env")

    with pytest.raises(GeminiConfigError) as missing_key:
        gemini_provider_from_env()

    assert missing_key.value.code == "missing_api_key"
    assert FAKE_KEY not in str(missing_key.value)
    assert "GEMINI_API_KEY" in str(missing_key.value)


def test_env_file_defaults_the_flash_model_without_overriding_the_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"GEMINI_API_KEY={FAKE_KEY}\nGEMINI_TIMEOUT_SECONDS=15\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "20")
    monkeypatch.setattr("app.answers.env.backend_env_path", lambda: env_file)
    created: dict[str, object] = {}

    def factory(api_key: str, timeout: float) -> FakeGemini:
        created["api_key"] = api_key
        created["timeout"] = timeout
        return FakeGemini(_gemini_payload(_model_json()))

    monkeypatch.setattr("app.answers.gemini.build_gemini_client", factory)

    provider = gemini_provider_from_env()

    assert provider.model_name == DEFAULT_MODEL
    assert created["api_key"] == FAKE_KEY
    assert created["timeout"] == 20.0


def test_explicit_model_is_used_as_given(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"GEMINI_API_KEY={FAKE_KEY}\nGEMINI_MODEL=gemini-3.6-flash\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr("app.answers.env.backend_env_path", lambda: env_file)
    monkeypatch.setattr(
        "app.answers.gemini.build_gemini_client",
        lambda api_key, timeout: FakeGemini(_gemini_payload(_model_json())),
    )

    provider = gemini_provider_from_env()

    assert provider.model_name == "gemini-3.6-flash"


def test_mocked_completion_copies_citation_metadata_and_hides_pages() -> None:
    client = FakeGemini(_gemini_payload(_model_json(), thought="hidden reasoning"))
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=client,
        timeout_seconds=15,
    )
    passage = _passage()

    answer = provider.generate(_request([passage]))

    call = client.calls[0]
    assert call["model"] == "gemini-3.8-flash"
    body = call["body"]
    assert isinstance(body, dict)
    prompt = json.dumps(body, ensure_ascii=False)
    assert FAKE_KEY not in prompt
    assert "page_start" not in prompt
    assert "10commandments.pdf" not in prompt
    assert passage.parent_chunk_id in prompt
    assert "hidden reasoning" not in answer.answer_text
    generation = body["generationConfig"]
    assert isinstance(generation, dict)
    assert generation["responseMimeType"] == "application/json"
    assert generation["thinkingConfig"] == {"thinkingLevel": "high"}
    assert answer.provider_name == "gemini"
    assert answer.model_name == "gemini-3.8-flash"
    assert answer.abstained is False
    assert answer.citations[0].parent_chunk_id == passage.parent_chunk_id
    assert answer.citations[0].document_id == "10commandments"
    assert answer.citations[0].page_start == 11
    assert answer.citations[0].page_end == 11
    assert answer.citations[0].excerpt == passage.text


def test_unknown_chunk_id_abstains_without_keeping_the_invented_citation() -> None:
    client = FakeGemini(
        _gemini_payload(_model_json(sources=[_source("10commandments:chunk-9999")]))
    )
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=client,
    )

    answer = provider.generate(_request())

    assert answer.abstained is True
    assert answer.abstention_code == "rejected_citations"
    assert answer.citations == []
    assert answer.rejected_citation_ids == ["10commandments:chunk-9999"]


def test_missing_and_contradictory_evidence_abstain_without_calling_gemini() -> None:
    client = FakeGemini(_gemini_payload(_model_json()))
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=client,
    )

    missing = provider.generate(_request([]))
    contradictory = provider.generate(_request(contradictory=True))

    assert client.calls == []
    assert missing.abstained is True
    assert missing.abstention_code == "missing_evidence"
    assert missing.provider_name == "gemini"
    assert contradictory.abstained is True
    assert contradictory.abstention_code == "contradictory_evidence"
    assert "አያስረግጡም" in contradictory.answer_text


def test_invalid_json_names_gemini_and_hides_the_key() -> None:
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=FakeGemini(_gemini_payload("not-json")),
    )

    with pytest.raises(GeminiAnswerError) as caught:
        provider.generate(_request())

    assert caught.value.code == "invalid_response"
    assert "Groq" not in str(caught.value)
    assert FAKE_KEY not in str(caught.value)


def test_server_error_retries_and_authentication_does_not() -> None:
    waits: list[float] = []
    recovered = FakeGemini(
        script=[
            GeminiTransportError("http", status_code=503),
            _gemini_payload(_model_json()),
        ]
    )
    rejected = FakeGemini(error=GeminiTransportError("http", status_code=401))
    distant = FakeGemini(
        error=GeminiTransportError("http", status_code=429, retry_after=90)
    )
    limited = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=recovered,
        sleeper=waits.append,
    )
    unauthorized = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=rejected,
        sleeper=waits.append,
    )
    rate_limited = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=distant,
        sleeper=waits.append,
    )

    answer = limited.generate(_request())
    with pytest.raises(GeminiAnswerError) as auth_error:
        unauthorized.generate(_request())
    with pytest.raises(GeminiAnswerError) as wait_error:
        rate_limited.generate(_request())

    assert answer.provider_name == "gemini"
    assert waits == [1.0]
    assert len(recovered.calls) == 2
    assert auth_error.value.code == "authentication"
    assert len(rejected.calls) == 1
    assert wait_error.value.code == "rate_limit"
    assert "90" in str(wait_error.value)
    assert FAKE_KEY not in str(wait_error.value)
    assert len(distant.calls) == 1


def test_http_client_puts_the_key_in_a_header(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

        def read(self) -> bytes:
            return b'{"candidates":[]}'

    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        captured["url"] = request.full_url  # type: ignore[attr-defined]
        captured["header"] = request.get_header("X-goog-api-key")  # type: ignore[attr-defined]
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("app.answers.gemini.urllib.request.urlopen", fake_urlopen)
    client = build_gemini_client(FAKE_KEY, 12)

    payload = client.generate("gemini-3.8-flash", {"contents": []})

    assert payload == {"candidates": []}
    assert captured["timeout"] == 12
    assert captured["header"] == FAKE_KEY
    url = str(captured["url"])
    assert FAKE_KEY not in url
    assert url.endswith("/models/gemini-3.8-flash:generateContent")


def test_model_id_with_a_slash_is_rejected_before_a_request() -> None:
    with pytest.raises(GeminiConfigError) as caught:
        GeminiAnswerProvider(api_key=FAKE_KEY, model_name="gemini/flash")

    assert caught.value.code == "invalid_model"


def _check_payload(*verdicts: str, corrected: str = "") -> dict[str, object]:
    claims = [{"claim": "", "quote": "", "difference": "", "verdict": v} for v in verdicts]
    return _gemini_payload(
        json.dumps({"claims": claims, "corrected_answer": corrected}, ensure_ascii=False)
    )


def _three_passages() -> list[SourcePassage]:
    texts = {
        "a": "ሜሮን ማለት ቅዱስ ቅብዕ ነዉ። ሌላ ዐረፍተ ነገር።",
        "b": "ተጠማቂዉ ከጥምቀት በሁዋላ ሜሮን ይቀባል።",
        "c": "ጾም ከምግብ መከልከል ማለት ነዉ።",
    }
    return [
        _passage().model_copy(
            update={"rank": rank, "parent_chunk_id": key, "document_id": "meron", "text": text}
        )
        for rank, (key, text) in enumerate(texts.items(), start=1)
    ]


def _answer_with(*sources: dict[str, object], **overrides: object):
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=FakeGemini(_gemini_payload(_model_json(sources=list(sources), **overrides))),
    )
    return provider.generate(_request(_three_passages()))


def test_sources_keep_the_models_order_and_the_books_wording() -> None:
    answer = _answer_with(
        _source("b", "high", ["ተጠማቂው ከጥምቀት በኋላ ሜሮን ይቀባል"]),
        _source("a", "medium", ["ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"]),
    )
    assert [(c.parent_chunk_id, c.relevance) for c in answer.citations] == [
        ("b", "high"),
        ("a", "medium"),
    ]
    assert answer.citations[0].quotes == ["ተጠማቂዉ ከጥምቀት በሁዋላ ሜሮን ይቀባል።"]


def test_unrelated_and_unproven_sources_are_left_out() -> None:
    answer = _answer_with(
        _source("a", "high", ["ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"]),
        _source("c", "low", ["ጾም ከምግብ መከልከል ማለት ነዉ።"]),
        _source("b", "medium", ["ይህ ቃል በመጽሐፉ ውስጥ ፈጽሞ አይገኝም"]),
    )
    assert answer.abstained is False
    assert [c.parent_chunk_id for c in answer.citations] == ["a"]


def test_an_answer_without_any_proven_source_abstains() -> None:
    answer = _answer_with(_source("a", "high", ["ይህ ቃል በመጽሐፉ ውስጥ ፈጽሞ አይገኝም"]))
    assert answer.abstained is True
    assert answer.abstention_code == "rejected_citations"
    assert answer.citations == []


def test_the_same_quote_from_an_overlapping_chunk_is_shown_once() -> None:
    passages = _three_passages()[:2]
    passages[1] = passages[1].model_copy(update={"text": passages[0].text})
    quote = ["ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"]
    content = _model_json(sources=[_source("a", "high", quote), _source("b", "high", quote)])
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=FakeGemini(_gemini_payload(content)),
    )
    assert [c.parent_chunk_id for c in provider.generate(_request(passages)).citations] == ["a"]


def test_missing_evidence_shows_no_sources_but_a_conflict_does() -> None:
    source = _source("a", "medium", ["ሜሮን ማለት ቅዱስ ቅብዕ ነዉ።"])
    missing = _answer_with(source, abstained=True, abstention_code="missing_evidence")
    conflict = _answer_with(source, abstained=True, abstention_code="contradictory_evidence")
    assert missing.abstention_code == "missing_evidence"
    assert missing.citations == []
    assert [c.role for c in conflict.citations] == ["unresolved_evidence"]


def test_a_response_without_sources_is_invalid() -> None:
    with pytest.raises(GeminiAnswerError) as caught:
        GeminiAnswerProvider(
            api_key=FAKE_KEY,
            model_name="gemini-3.8-flash",
            client=FakeGemini(_gemini_payload(_model_json(sources=None))),
        ).generate(_request())
    assert caught.value.code == "invalid_response"


def test_a_whole_section_is_sent_before_the_usual_passages() -> None:
    section = [
        _passage().model_copy(update={"parent_chunk_id": f"book:chunk-{n:04d}", "text": "ሀ" * 3000})
        for n in range(1, 11)
    ]
    client = FakeGemini(_gemini_payload(_model_json()))
    provider = GeminiAnswerProvider(api_key=FAKE_KEY, model_name="gemini-3.8-flash", client=client)
    provider.generate(_request().model_copy(update={"section": section}))
    provider.generate(_request())
    with_section, without = (call["body"] for call in client.calls)
    prompt = with_section["contents"][0]["parts"][0]["text"]
    assert prompt.count("parent_chunk_id: ") == 11
    assert prompt.index("book:chunk-0010") < prompt.index("10commandments:chunk-0032")
    keys = list(with_section["generationConfig"]["responseJsonSchema"]["properties"])
    assert keys[0] == "points"
    point = with_section["generationConfig"]["responseJsonSchema"]["properties"]["points"]["items"]
    assert list(point["properties"]) == ["parent_chunk_id", "quote", "text"]
    assert with_section["generationConfig"]["responseJsonSchema"]["properties"]["points"]["minItems"] == 3
    assert "points" not in without["generationConfig"]["responseJsonSchema"]["properties"]
    assert "Name every point" in with_section["systemInstruction"]["parts"][0]["text"]
    assert "Name every point" not in without["systemInstruction"]["parts"][0]["text"]
    assert with_section["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}


def test_each_point_gets_its_own_proven_source() -> None:
    second = _passage().model_copy(
        update={"parent_chunk_id": "10commandments:chunk-0033", "text": "፪. ምክንያትን ማስወገድ ይገባል"}
    )
    named = "10commandments:chunk-0032"
    reply = json.loads(_model_json(sources=[]))
    reply["points"] = [
        {"text": "አንድ - ሁለት", "parent_chunk_id": named, "quote": "ሰንበትን የማክበር ትእዛዝ"},
        {"text": "ቀጣይ", "parent_chunk_id": named, "quote": "ምክንያትን ማስወገድ"},
        {"text": "የሌለ", "parent_chunk_id": named, "quote": "በመጽሐፉ ውስጥ የማይገኝ ቃል"},
        {"text": "እንግዳ", "parent_chunk_id": "book:chunk-9999", "quote": "ሰንበትን የማክበር ትእዛዝ"},
    ]
    provider = GeminiAnswerProvider(
        api_key=FAKE_KEY,
        model_name="gemini-3.8-flash",
        client=FakeGemini(_gemini_payload(json.dumps(reply))),
    )
    answer = provider.generate(_request([_passage(), second]))
    assert answer.answer_text.split("\n")[1:3] == ["- አንድ - ሁለት", "- ቀጣይ"]
    found = [point.citation and point.citation.parent_chunk_id[-4:] for point in answer.points]
    assert found == ["0032", "0033", None, None]
    assert answer.points[1].citation.quotes == ["ምክንያትን ማስወገድ"]
    assert [c.parent_chunk_id[-4:] for c in answer.citations] == ["0032", "0033"]
    assert not answer.abstained


def test_more_passages_are_added_once_after_the_usual_passages() -> None:
    extra = _passage().model_copy(update={"parent_chunk_id": "book:chunk-0193"})
    client = FakeGemini(_gemini_payload(_model_json()))
    provider = GeminiAnswerProvider(api_key=FAKE_KEY, model_name="gemini-3.8-flash", client=client)
    provider.generate(_request().model_copy(update={"more_passages": [_passage(), extra]}))
    prompt = client.calls[0]["body"]["contents"][0]["parts"][0]["text"]
    assert prompt.count("parent_chunk_id: ") == 2
    assert prompt.index("10commandments:chunk-0032") < prompt.index("book:chunk-0193")
    provider.generate(_request().model_copy(update={"nearby": [extra]}))
    prompt = client.calls[1]["body"]["contents"][0]["parts"][0]["text"]
    assert prompt.index("book:chunk-0193") < prompt.index("10commandments:chunk-0032")


def test_the_model_collects_reasons_and_examples_before_the_answer() -> None:
    reply = json.loads(_model_json())
    hidden = [{"parent_chunk_id": "10commandments:chunk-0032", "text": "የተደበቀ"}]
    reply |= {"direct_answer": "የተደበቀ", "main_passage_id": "x", "items": [], "reasons": hidden}
    reply |= {"examples": hidden, "not_covered": ""}
    client = FakeGemini(_gemini_payload(json.dumps(reply)))
    provider = GeminiAnswerProvider(api_key=FAKE_KEY, model_name="gemini-3.8-flash", client=client)
    answer = provider.generate(_request().model_copy(update={"question": "መናዘዝ ለምን አስፈለገ?"}))
    config = client.calls[0]["body"]["generationConfig"]
    keys = list(config["responseJsonSchema"]["properties"])
    assert keys.index("reasons") < keys.index("examples") < keys.index("answer_text")
    assert config["temperature"] == 0
    assert "የተደበቀ" not in answer.answer_text


def test_an_abstention_shows_no_points() -> None:
    reply = json.loads(_model_json(sources=[], abstained=True, abstention_code="missing_evidence"))
    reply["points"] = [{"text": "", "parent_chunk_id": "", "quote": ""}] * 3
    client = FakeGemini(_gemini_payload(json.dumps(reply)))
    provider = GeminiAnswerProvider(api_key=FAKE_KEY, model_name="gemini-3.8-flash", client=client)
    answer = provider.generate(_request())
    assert answer.abstained and answer.points == [] and "- " not in answer.answer_text


def _checking_provider(client: FakeGemini) -> GeminiAnswerProvider:
    return GeminiAnswerProvider(
        api_key=FAKE_KEY, model_name="gemini-3.8-flash", client=client, sleeper=lambda _s: None
    )


def test_a_claim_the_passages_do_not_support_is_put_right_before_the_reader_sees_it() -> None:
    client = FakeGemini(
        _gemini_payload(_model_json(answer_text="ሰንበት ከሕግ በኋላ ተሰጠ።")),
        check=_check_payload("supported", "contradicted", corrected="ሰንበት ከሕግ አስቀድሞ ተሰጠ።"),
    )
    answer = _checking_provider(client).generate(_request())
    assert answer.answer_text == "ሰንበት ከሕግ አስቀድሞ ተሰጠ።"
    assert answer.corrected_claims == 1
    assert [c.parent_chunk_id for c in answer.citations] == ["10commandments:chunk-0032"]
    prompt = client.checks[0]["contents"][0]["parts"][0]["text"]
    assert "ሰንበት ከሕግ በኋላ ተሰጠ።" in prompt and _passage().text in prompt


def test_the_question_is_not_repeated_in_a_corrected_answer() -> None:
    corrected = f"{_request().question}\n\nሰንበት ከሕግ አስቀድሞ ተሰጠ።"
    client = FakeGemini(
        _gemini_payload(_model_json()), check=_check_payload("not_found", corrected=corrected)
    )
    answer = _checking_provider(client).generate(_request())
    assert answer.answer_text == "ሰንበት ከሕግ አስቀድሞ ተሰጠ።"


def test_a_supported_answer_keeps_its_own_words() -> None:
    client = FakeGemini(
        _gemini_payload(_model_json(answer_text="ሰንበት ከሕግ አስቀድሞ ተሰጠ።")),
        check=_check_payload("supported", corrected="ሌላ አነጋገር"),
    )
    answer = _checking_provider(client).generate(_request())
    assert (answer.answer_text, answer.corrected_claims) == ("ሰንበት ከሕግ አስቀድሞ ተሰጠ።", 0)


def test_an_answer_with_nothing_supported_is_declined() -> None:
    client = FakeGemini(_gemini_payload(_model_json()), check=_check_payload("not_found"))
    answer = _checking_provider(client).generate(_request())
    assert answer.abstained is True
    assert answer.abstention_code == "rejected_citations"
    assert answer.citations == []


@pytest.mark.parametrize(
    ("check", "code"),
    [
        (GeminiTransportError("http", status_code=429), "rate_limit"),
        (_gemini_payload("not json"), "invalid_response"),
        (_gemini_payload('{"claims": [], "corrected_answer": ""}'), "invalid_response"),
    ],
)
def test_an_answer_that_could_not_be_checked_is_not_shown(check: object, code: str) -> None:
    client = FakeGemini(_gemini_payload(_model_json()), check=check)
    with pytest.raises(GeminiAnswerError) as caught:
        _checking_provider(client).generate(_request())
    assert caught.value.code == code


def test_refusals_and_whole_part_lists_are_not_checked() -> None:
    refusal = FakeGemini(
        _gemini_payload(_model_json(sources=[], abstained=True, abstention_code="missing_evidence"))
    )
    _checking_provider(refusal).generate(_request())
    listed = FakeGemini(_gemini_payload(_model_json()))
    _checking_provider(listed).generate(_request().model_copy(update={"section": [_passage()]}))
    assert refusal.checks == listed.checks == []


def test_a_long_answer_leaves_room_for_its_check() -> None:
    """Checking the four parts of confession took 9,500 tokens, mostly thinking, and was cut off at 8,192."""

    client = FakeGemini(_gemini_payload(_model_json()))
    _checking_provider(client).generate(_request())
    assert client.checks[0]["generationConfig"]["maxOutputTokens"] >= 2 * 9_500


@pytest.mark.parametrize(
    ("quota", "code", "requests"),
    [
        ("GenerateRequestsPerDayPerProjectPerModel-FreeTier", "daily_limit", 1),
        ("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "rate_limit", 3),
    ],
)
def test_a_used_up_day_is_told_apart_from_a_busy_minute(
    monkeypatch: pytest.MonkeyPatch, quota: str, code: str, requests: int
) -> None:
    """A free key has a number of requests a day. Waiting a few minutes does not help then."""

    asked: list[str] = []

    def refuse(request, timeout: float):
        asked.append(request.full_url)
        body = json.dumps({"error": {"details": [{"violations": [{"quotaId": quota}]}]}}).encode()
        raise urllib.error.HTTPError(request.full_url, 429, "", None, io.BytesIO(body))

    monkeypatch.setattr("app.answers.gemini.urllib.request.urlopen", refuse)
    provider = GeminiAnswerProvider(FAKE_KEY, "gemini-3.8-flash", sleeper=lambda seconds: None)
    with pytest.raises(GeminiAnswerError) as caught:
        provider.generate(_request())
    assert caught.value.code == code
    assert len(asked) == requests
