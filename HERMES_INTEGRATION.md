# Hermes Gateway for Vanessa

Multi-step desktop commands from voice or text are sent through the persistent
Hermes HTTP gateway. Hermes performs those tasks with the
`vanessa_windows_ui_fast` MCP tools from the dedicated `vanessa` profile and
returns the final result to Vanessa. That profile loads its UI tools directly,
so it does not spend a model turn discovering them. Hermes Desktop's default
profile keeps its normal tool discovery settings. Vanessa streams progress and
keeps the provider payload lean. Spotify playback, search, and device selection
stay on Vanessa's local verified player controls and are not delegated to Hermes.
Routine task confirmations stay to one short sentence. Vanessa gives a longer
page, screen, message, data, search, or question explanation only when the user
explicitly asks her to read, explain, analyze, summarize, compare, or add detail.
If Hermes is unavailable, Vanessa reports the connection problem instead of
executing the task through a second agent.

WhatsApp audio/video calls use the visible WhatsApp UI through Hermes. Hermes
must confirm the exact contact, select the requested call type, and verify the
call state. It never substitutes a message for a call, and Vanessa does not
initiate calls unless the user asks.

## Local settings

Use a strong random local key, and use the same value in both files. Never commit
either real `.env` file.

Hermes Agent `.env` (`~/.hermes/.env`; on this Windows install the home is
`%LOCALAPPDATA%\hermes\.env`):

```ini
API_SERVER_ENABLED=true
API_SERVER_HOST=127.0.0.1
API_SERVER_PORT=8642
API_SERVER_KEY=<same-local-random-key>
```

Vanessa project `.env`:

```ini
HERMES_BASE_URL=http://127.0.0.1:8642
HERMES_API_KEY=<same-local-random-key>
HERMES_MODEL=hermes-agent
HERMES_PROFILE=vanessa
```

Vanessa keeps one `httpx.AsyncClient` alive on a dedicated event loop. At startup
it checks the `/p/vanessa/health` endpoint and starts the installed Windows Hermes
gateway in the background if needed. The API profile exposes web search, file
tools, and Windows UI automation. The Windows MCP fast surface includes
`ControlStatus`, `App`, `Snapshot`, `Click`, `Type`, `Scroll`, `Shortcut`, and
`WaitFor`; the full UI surface remains available in Hermes CLI/Desktop.

Each Vanessa automation request is an isolated, synchronous Chat Completions
turn. Vanessa omits `X-Hermes-Session-Id` so Hermes cannot defer delegated work
to a later turn; it waits for the task to finish before returning control. The
desktop voice listener also suppresses new commands while a task is running, so
agent audio or task chatter cannot be mistaken for a second user request.

Vanessa uses the same direct NVIDIA Nemotron 3.5 Super VL 120B route as
Hermes Desktop. OpenRouter's free Nemotron endpoint was rate-limited, so the
profile uses NVIDIA's configured credential directly. Fallbacks are Groq
GPT-OSS 20B, local Ollama Qwen3-VL 4B, and the remaining OpenRouter free
routes. The UI agent prefers structured snapshots to keep request context small.
Hermes Desktop's default profile is unchanged.
