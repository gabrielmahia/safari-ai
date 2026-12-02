"""Provider-neutral adapter: default unchanged, optional second provider, outage fallback and restore. No network."""
import io
import json
import pathlib
import sys
import urllib.error

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import providers  # noqa: E402

SECRET = "test-key-do-not-print-123"


class FakeNet:
    """Stands in for urllib.request.urlopen. Records requests; answers or fails per host."""

    def __init__(self):
        self.down = set()
        self.requests = []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        host = req.full_url.split("/")[2]
        if host in self.down:
            raise urllib.error.URLError("connection refused")
        if "generativelanguage" in host:
            payload = {"candidates": [{"content": {"parts": [{"text": "jibu la gemini"}]}}]}
        else:
            payload = {"choices": [{"message": {"content": "jibu la seva ya ndani"}}]}
        return io.BytesIO(json.dumps(payload).encode())


def cfg(**kv):
    return lambda k: kv.get(k, "")


def run(conf, net):
    return providers.ask("sys", "swali", providers.providers_from_config(conf), urlopen=net)


def test_default_is_gemini_and_request_is_unchanged():
    net = FakeNet()
    text, src = run(cfg(GOOGLE_API_KEY=SECRET), net)
    assert (text, src) == ("jibu la gemini", "gemini")
    req = net.requests[0]
    assert req.full_url == ("https://generativelanguage.googleapis.com/v1beta/models/"
                            "gemini-3.5-flash-lite:generateContent")
    assert req.get_header("X-goog-api-key") == SECRET
    body = json.loads(req.data)
    assert body["systemInstruction"]["parts"][0]["text"] == "sys"
    assert body["generationConfig"] == {"temperature": 0.3, "maxOutputTokens": 700}
    assert SECRET not in req.full_url


def test_gemini_model_override_still_works():
    net = FakeNet()
    run(cfg(GEMINI_API_KEY=SECRET, GEMINI_MODEL="gemini-3.8-flash"), net)
    assert "/models/gemini-3.8-flash:generateContent" in net.requests[0].full_url


def test_compat_only_local_server_without_key():
    net = FakeNet()
    text, src = run(cfg(MODEL_BASE_URL="http://127.0.0.1:8080/v1"), net)
    assert (text, src) == ("jibu la seva ya ndani", "compat")
    req = net.requests[0]
    assert req.full_url == "http://127.0.0.1:8080/v1/chat/completions"
    assert req.get_header("Authorization") is None
    body = json.loads(req.data)
    assert body["messages"][0] == {"role": "system", "content": "sys"}
    assert "model" not in body


def test_compat_sends_model_and_bearer_key():
    net = FakeNet()
    run(cfg(MODEL_BASE_URL="https://api.example.org/v1/", MODEL_NAME="open-model", MODEL_API_KEY=SECRET), net)
    req = net.requests[0]
    assert req.full_url == "https://api.example.org/v1/chat/completions"
    assert req.get_header("Authorization") == f"Bearer {SECRET}"
    assert json.loads(req.data)["model"] == "open-model"


def test_order_gemini_first_then_compat_unless_preferred():
    both = dict(GOOGLE_API_KEY=SECRET, MODEL_BASE_URL="http://localhost:8080/v1")
    assert [n for n, _ in providers.providers_from_config(cfg(**both))] == ["gemini", "compat"]
    assert [n for n, _ in providers.providers_from_config(cfg(MODEL_PREFER="compat", **both))] == ["compat", "gemini"]


def test_outage_falls_over_then_to_fixed_answer_then_restores():
    net = FakeNet()
    conf = cfg(GOOGLE_API_KEY=SECRET, MODEL_BASE_URL="http://127.0.0.1:8080/v1")
    net.down = {"generativelanguage.googleapis.com"}
    assert run(conf, net) == ("jibu la seva ya ndani", "compat")
    net.down = {"generativelanguage.googleapis.com", "127.0.0.1:8080"}
    text, src = run(conf, net)
    assert src == "fallback" and "https://ntsa.go.ke" in text
    net.down = set()
    assert run(conf, net) == ("jibu la gemini", "gemini")


def test_no_provider_configured_gives_fixed_answer():
    text, src = run(cfg(), FakeNet())
    assert src == "fallback" and text == providers.FALLBACK


@pytest.mark.parametrize("code", [400, 401, 403, 429, 500, 503])
def test_http_errors_never_leak_key_or_url(code):
    def failing(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, code, f"boom {SECRET}", {}, None)
    with pytest.raises(providers.ProviderError) as ei:
        providers.call_gemini("s", "u", SECRET, "m", urlopen=failing)
    assert str(ei.value) == f"HTTP {code}"
    text, _ = providers.ask("s", "u", providers.providers_from_config(cfg(GOOGLE_API_KEY=SECRET)), urlopen=failing)
    assert SECRET not in text


def test_malformed_response_is_a_provider_error():
    bad = lambda req, timeout=None: io.BytesIO(b'{"unexpected": true}')  # noqa: E731
    with pytest.raises(providers.ProviderError):
        providers.call_compat("s", "u", "http://localhost:1/v1", "", urlopen=bad)


def test_blank_answer_moves_to_next_provider():
    def blank_then_ok(req, timeout=None):
        if "generativelanguage" in req.full_url:
            return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": "  "}]}}]}).encode())
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": "sawa"}}]}).encode())
    conf = cfg(GOOGLE_API_KEY=SECRET, MODEL_BASE_URL="http://localhost:8080/v1")
    assert run(conf, blank_then_ok) == ("sawa", "compat")


@pytest.mark.parametrize("url", ["http://api.example.org/v1", "ftp://localhost/v1", "localhost:8080", ""])
def test_unsafe_or_invalid_base_url_rejected(url):
    with pytest.raises(ValueError):
        providers.validate_base_url(url)


@pytest.mark.parametrize("url", ["http://localhost:11434/v1", "http://127.0.0.1:8080/v1", "https://x.example/v1"])
def test_safe_base_urls_accepted(url):
    assert providers.validate_base_url(url) == url


@pytest.mark.parametrize("raw,expected", [("", 30), ("abc", 30), ("120", 120.0), ("0", 1.0), ("9999", 300)])
def test_timeout_parsing(raw, expected):
    assert providers.parse_timeout(raw) == expected


def test_compat_timeout_is_passed_and_gemini_keeps_30s():
    seen = {}
    def rec(req, timeout=None):
        seen[req.full_url.split("/")[2]] = timeout
        return FakeNet()(req)
    conf = cfg(GOOGLE_API_KEY=SECRET, MODEL_BASE_URL="http://127.0.0.1:8080/v1", MODEL_TIMEOUT_S="180")
    for name, fn in providers.providers_from_config(conf):
        fn("s", "u", rec)
    assert seen == {"generativelanguage.googleapis.com": 30, "127.0.0.1:8080": 180.0}
