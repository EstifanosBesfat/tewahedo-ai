"""The whole app at one address: the page at /, the server under /api."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.beta import BetaStore
from app.site import MAX_REQUEST_BYTES, build_site
from tests.test_answer_route import _answer


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    page = tmp_path / "page"
    (page / "assets").mkdir(parents=True)
    (page / "index.html").write_text("<title>Tewahedo AI</title>", encoding="utf-8")
    (page / "assets" / "index-abc.js").write_text("1", encoding="utf-8")
    store = BetaStore(tmp_path / "beta.db")
    monkeypatch.setattr(main, "BETA", store)
    monkeypatch.setattr(main, "answer_live_question", lambda question: _answer())
    monkeypatch.setenv("TEWAHEDO_REQUIRE_INVITE", "1")
    monkeypatch.setenv("TEWAHEDO_WARMUP", "0")
    client = TestClient(build_site(page), base_url="https://testserver")
    client.code = store.invite("tester-01")
    return client


def test_anyone_can_load_the_page_but_not_the_answers(client: TestClient) -> None:
    assert "Tewahedo AI" in client.get("/").text
    assert client.get("/assets/index-abc.js").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/session").json() == {"signed_in": False}
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/openapi.json").status_code == 401
    assert client.post("/api/answers", json={"question": "ሜሮን?"}).status_code == 401
    assert client.get("/no-such-page").status_code == 404


def test_an_invited_person_can_ask_through_the_one_address(client: TestClient) -> None:
    assert client.post("/api/session", json={"code": client.code}).status_code == 200
    assert client.post("/api/answers", json={"question": "ሜሮን?"}).status_code == 200


def test_the_browser_may_load_nothing_from_strangers(client: TestClient) -> None:
    for path in ("/", "/api/health", "/api/documents", "/no-such-page"):
        headers = client.get(path).headers
        assert "default-src 'self'" in headers["content-security-policy"], path
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"
        assert "max-age=" in headers["strict-transport-security"]


def test_a_new_version_of_the_page_is_seen_at_once(client: TestClient) -> None:
    assert client.get("/").headers["cache-control"] == "no-cache"
    # A changed file gets a new name, so the browser may keep it.
    assert "immutable" in client.get("/assets/index-abc.js").headers["cache-control"]


def test_a_huge_request_is_refused_before_it_is_read(client: TestClient) -> None:
    huge = b"x" * (MAX_REQUEST_BYTES + 1)
    assert client.post("/api/session", content=huge).status_code == 413
    # Sent in pieces, without saying how long it is.
    assert client.post("/api/session", content=iter([huge])).status_code == 411


def test_starting_the_site_starts_the_server_behind_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEWAHEDO_DAILY_USD", "two")
    with pytest.raises(ValueError), client:
        pass


def test_the_server_starts_without_the_laptops_tools() -> None:
    """The free host has 512 MB of memory. These packages are not installed there."""

    missing = ["pymupdf", "PIL", "pytesseract", "groq", "chromadb", "torch", "sentence_transformers"]
    program = f"import sys\nfor name in {missing}: sys.modules[name] = None\nimport app.site"
    root = Path(main.__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, "-c", program], cwd=root, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-500:]
