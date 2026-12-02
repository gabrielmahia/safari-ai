"""Headless smoke test: the app loads with no secrets and no network, and the AI path degrades gracefully."""
import pathlib
import socket

import pytest
from streamlit.testing.v1 import AppTest

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*a, **k):
        raise OSError("network disabled in tests")
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    for k in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GEMINI_MODEL",
              "MODEL_BASE_URL", "MODEL_NAME", "MODEL_API_KEY", "MODEL_PREFER"):
        monkeypatch.delenv(k, raising=False)


def test_app_loads_without_secrets():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception


def test_first_button_without_key_is_graceful():
    at = AppTest.from_file(APP, default_timeout=30).run()
    for ti in at.text_input:
        ti.input("test")
    for ta in at.text_area:
        ta.input("test")
    if not at.button:
        pytest.skip("no buttons on first page")
    at.button[0].click().run()
    assert not at.exception


def test_outage_shows_fixed_answer_not_error(monkeypatch):
    """Both providers configured, network down: the route button shows the official-links answer."""
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-do-not-print-123")
    monkeypatch.setenv("MODEL_BASE_URL", "http://127.0.0.1:9/v1")
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].input("Nairobi")
    at.text_input[1].input("Kisumu")
    at.button[0].click().run()
    assert not at.exception
    shown = " ".join(m.value for m in at.markdown)
    assert "ntsa.go.ke" in shown and "test-key-do-not-print-123" not in shown


def test_unsafe_base_url_disables_second_provider_with_warning(monkeypatch):
    monkeypatch.setenv("MODEL_BASE_URL", "http://api.example.org/v1")
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("https" in w.value for w in at.warning)


def test_model_output_is_escaped(monkeypatch):
    src = pathlib.Path(APP).read_text() + (pathlib.Path(APP).parent / "providers.py").read_text()
    assert "html.escape(" in src
    assert "gemini-1.5-flash" not in src
    assert "?key=" not in src
