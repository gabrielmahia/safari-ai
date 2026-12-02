# 🚌 Safari AI — Kenya Transport & Logistics in Swahili
Matatu routes, SGR booking, NTSA services, and road safety — all in Swahili.
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://safariAI.streamlit.app)
## Features
- 🗺️ Route planning (matatu, bus, SGR, ferry)
- 🚂 SGR tickets and schedules
- 🚗 NTSA services (license, registration, fines)
- ⛽ Daily fuel prices (EPRA)
## Data Sources: SGR (krc.co.ke) | NTSA (ntsa.go.ke) | EPRA
---
*gabrielmahia.github.io | MIT License*
## Configuration

The AI answers come from Google Gemini by default. Set `GOOGLE_API_KEY` (or `GEMINI_API_KEY`) as a Streamlit secret or environment variable; `GEMINI_MODEL` optionally overrides the model.

**Optional second provider.** Any server that speaks the OpenAI-compatible chat-completions API can be added, for example llama.cpp's `llama-server` or Ollama running on your own machine, or a hosted open-weight model:

| Variable | Meaning |
|---|---|
| `MODEL_BASE_URL` | e.g. `http://127.0.0.1:8080/v1`. Must be `https` unless it points to this machine. |
| `MODEL_NAME` | Model name the server expects (local single-model servers usually ignore it). |
| `MODEL_API_KEY` | Only if the server needs one. |
| `MODEL_PREFER` | `compat` to try this server before Gemini. Default: Gemini first. |
| `MODEL_TIMEOUT_S` | Seconds to wait for this server, default 30, max 300. A small model on a laptop CPU can need 2 minutes. |

If no provider answers, the app shows a fixed message pointing to the official sources (NTSA, Kenya Railways, EPRA) instead of an error.

AI answers about routes, fares and fees are estimates and can be wrong; check the official sources before travelling or paying.
