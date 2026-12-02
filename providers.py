"""Model providers for Safari AI. Standard library only.

Default behaviour is unchanged: Google Gemini, configured with GOOGLE_API_KEY or GEMINI_API_KEY
(and optionally GEMINI_MODEL).

Optional second provider: any server that speaks the OpenAI-compatible chat-completions API,
for example llama.cpp's llama-server or Ollama running on your own machine, or a hosted
open-weight model. Configure it with:
    MODEL_BASE_URL  e.g. http://127.0.0.1:8080/v1   (https required unless the host is local)
    MODEL_NAME      model identifier the server expects (optional for single-model local servers)
    MODEL_API_KEY   optional; local servers usually need none
    MODEL_PREFER    set to "compat" to try that server before Gemini (default: Gemini first)
    MODEL_TIMEOUT_S seconds to wait for that server (default 30, max 300); a model on a laptop CPU
                    can need 2-3 minutes for a full answer

If every configured provider fails, ask() returns a fixed, non-AI answer that points to the
official sources, so the app never shows a raw error or a stack trace.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT_S = 30
MAX_TIMEOUT_S = 300
MAX_TOKENS = 700
TEMPERATURE = 0.3
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

FALLBACK = (
    "Msaidizi wa AI haupatikani kwa sasa. Tafadhali angalia vyanzo rasmi:\n"
    "• NTSA (leseni, faini, usajili wa magari): https://ntsa.go.ke\n"
    "• SGR / Kenya Railways (tiketi na ratiba): https://krc.co.ke\n"
    "• EPRA (bei za mafuta za kila mwezi): https://epra.go.ke\n"
    "Jaribu tena baadaye."
)


class ProviderError(Exception):
    """A provider could not answer. The message never contains a key."""


def _post_json(url, body, headers, urlopen, timeout=TIMEOUT_S):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ProviderError(f"HTTP {e.code}") from None
    except Exception as e:  # network, timeout, bad JSON: report the kind, not the payload
        raise ProviderError(type(e).__name__) from None


def call_gemini(system, user, api_key, model, urlopen=urllib.request.urlopen):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": user}]}],
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {"temperature": TEMPERATURE, "maxOutputTokens": MAX_TOKENS}}
    data = _post_json(url, body, {"x-goog-api-key": api_key}, urlopen)
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("unexpected Gemini response") from None


def validate_base_url(base_url):
    """Return the normalised base URL, or raise ValueError. Keys are never sent over plain http to remote hosts."""
    u = urllib.parse.urlparse(base_url.strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("MODEL_BASE_URL must be an http(s) URL")
    if u.scheme == "http" and u.hostname not in _LOCAL_HOSTS:
        raise ValueError("MODEL_BASE_URL must use https unless it points to this machine")
    return base_url.strip().rstrip("/")


def call_compat(system, user, base_url, model, api_key="", urlopen=urllib.request.urlopen, timeout=TIMEOUT_S):
    url = validate_base_url(base_url) + "/chat/completions"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS}
    if model:
        body["model"] = model
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    data = _post_json(url, body, headers, urlopen, timeout)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("unexpected chat-completions response") from None


def parse_timeout(value):
    """MODEL_TIMEOUT_S as a number of seconds in 1..300; blank or invalid means the default."""
    try:
        return min(max(float(value), 1.0), MAX_TIMEOUT_S)
    except (TypeError, ValueError):
        return TIMEOUT_S


def providers_from_config(get):
    """Build the ordered provider list from a getter such as the app's _secret(). Returns (name, callable) pairs."""
    out = []
    gkey = get("GOOGLE_API_KEY") or get("GEMINI_API_KEY")
    gmodel = get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    if gkey:
        out.append(("gemini", lambda s, u, f=None: call_gemini(s, u, gkey, gmodel, **({"urlopen": f} if f else {}))))
    base = get("MODEL_BASE_URL")
    if base:
        validate_base_url(base)  # fail early on an unsafe URL rather than at the first question
        cname, ckey = get("MODEL_NAME"), get("MODEL_API_KEY")
        ctimeout = parse_timeout(get("MODEL_TIMEOUT_S"))
        out.append(("compat", lambda s, u, f=None: call_compat(s, u, base, cname, ckey, timeout=ctimeout,
                                                               **({"urlopen": f} if f else {}))))
    if (get("MODEL_PREFER") or "").lower() == "compat":
        out.sort(key=lambda p: p[0] != "compat")
    return out


def ask(system, user, providers, urlopen=None):
    """Try each provider in order; return (text, provider_name). Falls back to FALLBACK with name 'fallback'."""
    for name, fn in providers:
        try:
            text = fn(system, user, urlopen) if urlopen else fn(system, user)
            if text and text.strip():
                return text, name
        except ProviderError:
            continue
    return FALLBACK, "fallback"
