
import asyncio
import os
import speech_recognition as sr
import pyttsx3
import wikipedia
import datetime
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import base64
import hashlib
import secrets
import threading
import time
import difflib
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, HTTPServer




phone_numbers = {
    "ravi": "1234567890",
    "tessa": "3647383373",
"aarav": "9876543210",
    "ananya": "9123456789",
    "vivaan": "9345678901",
    "diya": "9456123789",
    "advik": "9081726354",
    "isha": "9765432109",
    "krishna": "9584736251",
    "meera": "9836472510",
    "arjun": "9658471230",
    "aisha": "9784521360",
    "rehan": "9347856210",
    "tara": "9823647150",
    "kabir": "9753186420",
    "saanvi": "9632541870",
    "ronit": "9564782310",
    "riya": "9873416520",
    "laksh": "9527164830",
    "simran": "9812654370",
    "aradhya": "9485637210",
    "ishaan": "9354782160",
    "kavya": "9645128370",

}

bank_account_numbers = {
    "tt": "6308363836",
    "ravi": "123456789012",
    "ananya": "987654321098",
    "arjun": "456789123456",
    "meera": "234567890123",
    "rahul": "765432109876",
    "kavya": "890123456789",
    "rohit": "678901234567",
    "isha": "345678901234",
    "tanish": "912345678901"

}

r = sr.Recognizer()

TODO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "todo_list.json")
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
WHATSAPP_APP_ID = "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"
SNAPCHAT_APP_ID = "Brave._crx_gfgbgjphjkmbhogcpckgpapbag"
SPOTIFY_APP_ID = "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"
GMAIL_CREDENTIALS_FILE = os.path.join(PROJECT_DIR, "credentials.json")
FREELLM_API_BASE_URL = "http://127.0.0.1:31415"
AGENTROUTER_API_BASE_URL = "https://agentrouter.org/v1"
GMAIL_TOKEN_DIR = os.path.join(os.getenv("LOCALAPPDATA", PROJECT_DIR), "AdvancedVoiceAssistant")
GMAIL_TOKEN_FILE = os.path.join(GMAIL_TOKEN_DIR, "gmail_token.json")
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]
_GEMINI_MODELS_CACHE = []
_GEMINI_MODELS_CACHE_AT = 0


def _gemini_error_payload(error):
    try:
        payload = json.loads(error.read().decode("utf-8", errors="replace"))
    except (ValueError, OSError):
        payload = {}
    api_error = payload.get("error", {}) if isinstance(payload, dict) else {}
    if not isinstance(api_error, dict):
        api_error = {}
    retry_seconds = None
    retry_after = error.headers.get("Retry-After")
    if retry_after:
        try:
            retry_seconds = float(retry_after)
        except ValueError:
            pass
    details = api_error.get("details", [])
    if isinstance(details, list):
        for item in details:
            retry_delay = item.get("retryDelay") if isinstance(item, dict) else None
            if retry_delay:
                try:
                    retry_seconds = float(retry_delay.rstrip("s"))
                    break
                except ValueError:
                    pass
    return api_error.get("message", ""), retry_seconds


def _gemini_available_models(api_key):
    """List models exposed to this key that advertise generateContent."""
    global _GEMINI_MODELS_CACHE, _GEMINI_MODELS_CACHE_AT
    if _GEMINI_MODELS_CACHE and time.monotonic() - _GEMINI_MODELS_CACHE_AT < 900:
        return list(_GEMINI_MODELS_CACHE)
    models = []
    page_token = None
    seen_tokens = set()
    while True:
        params = {"pageSize": 1000}
        if page_token:
            params["pageToken"] = page_token
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models?" + urllib.parse.urlencode(params),
            headers={"x-goog-api-key": api_key},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        for model in payload.get("models", []):
            name = model.get("name", "")
            methods = model.get("supportedGenerationMethods", [])
            if name.startswith("models/gemini-") and "generateContent" in methods:
                models.append(name.removeprefix("models/"))
        page_token = payload.get("nextPageToken")
        if not page_token or page_token in seen_tokens:
            break
        seen_tokens.add(page_token)
    if not models:
        raise RuntimeError("This Gemini API key has no listed Gemini models supporting generateContent.")
    _GEMINI_MODELS_CACHE = models
    _GEMINI_MODELS_CACHE_AT = time.monotonic()
    return models


def _gemini_native_response(prompt, json_mode=False):
    """Try the Gemini models available to this API key, failing over on limits."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    request_body = {"contents": [{"parts": [{"text": prompt}]}]}
    if json_mode:
        request_body["generationConfig"] = {"responseMimeType": "application/json"}
    body = json.dumps(request_body).encode("utf-8")
    try:
        models = _gemini_available_models(api_key)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            detail, retry_seconds = _gemini_error_payload(error)
            retry_text = f" Retry in about {retry_seconds:g} seconds." if retry_seconds else ""
            raise RuntimeError(
                f"Gemini's model list is rate limited (HTTP 429). {detail}{retry_text}"
            ) from error
        raise

    last_error = None
    last_rate_limit = ""
    for model in models:
        request = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                return payload["candidates"][0]["content"]["parts"][0]["text"].strip()
            except urllib.error.HTTPError as error:
                last_error = error
                if error.code == 400:
                    detail, _retry_seconds = _gemini_error_payload(error)
                    raise RuntimeError(
                        f"Gemini rejected the request for model {model} (HTTP 400): "
                        f"{detail or 'the request format or options were not accepted.'}"
                    ) from error
                if error.code == 429:
                    detail, retry_seconds = _gemini_error_payload(error)
                    last_rate_limit = detail or f"{model} is rate limited."
                    if attempt == 0 and (retry_seconds is None or 0 < retry_seconds <= 2):
                        time.sleep(retry_seconds if retry_seconds is not None else 1)
                        continue
                    break
                if error.code in {404, 500, 502, 503, 504}:
                    if attempt == 0 and error.code != 404:
                        time.sleep(1 if error.code == 503 else 0.5)
                        continue
                    break
                raise
    if last_rate_limit:
        raise RuntimeError(
            f"Every listed Gemini model that supports text generation was rate limited or unavailable. "
            f"Last API detail: {last_rate_limit} Check Google AI Studio usage and rate limits, then try again."
        ) from last_error
    if last_error:
        raise RuntimeError(f"No listed Gemini model could complete the request: {last_error}") from last_error
    raise RuntimeError("No Gemini model completed the request.")


def _freellm_response(prompt, json_mode=False):
    """Use the local FreeLLMAPI OpenAI-compatible gateway."""
    api_key = os.getenv("FREELLMAPI_API_KEY")
    if not api_key and os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as user_environment:
                api_key, _value_type = winreg.QueryValueEx(user_environment, "FREELLMAPI_API_KEY")
            if api_key:
                os.environ["FREELLMAPI_API_KEY"] = api_key
        except (ImportError, OSError):
            api_key = None
    if not api_key:
        raise RuntimeError("FREELLMAPI_API_KEY is not configured")
    request_body = {
        "model": os.getenv("FREELLMAPI_MODEL", "auto"),
        "messages": [{"role": "user", "content": prompt}],
    }
    if json_mode:
        request_body["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        FREELLM_API_BASE_URL.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"].strip()


def _agentrouter_response(prompt, json_mode=False):
    """Use AgentRouter's OpenAI-compatible chat completions endpoint."""
    api_key = os.getenv("AGENTROUTER_API_KEY")
    if not api_key and os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as user_environment:
                api_key, _value_type = winreg.QueryValueEx(user_environment, "AGENTROUTER_API_KEY")
            if api_key:
                os.environ["AGENTROUTER_API_KEY"] = api_key
        except (ImportError, OSError):
            api_key = None
    if not api_key:
        raise RuntimeError("AGENTROUTER_API_KEY is not configured")

    api_base = AGENTROUTER_API_BASE_URL.rstrip("/")
    model = os.getenv("AGENTROUTER_MODEL")
    if not model:
        try:
            models_request = urllib.request.Request(
                api_base + "/models",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            with urllib.request.urlopen(models_request, timeout=30) as response:
                catalog = json.loads(response.read().decode("utf-8"))
            available_models = catalog.get("data", [])
            model = next((item.get("id") for item in available_models if item.get("id")), None)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
            model = None
        if not model:
            raise RuntimeError(
                "Could not discover an AgentRouter model from /v1/models. "
                "Set AGENTROUTER_MODEL to a model ID available to your key."
            )

    request_body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    if json_mode:
        request_body["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        api_base + "/chat/completions",
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload["choices"][0]["message"]["content"].strip()


def gemini_response(prompt, json_mode=False):
    """Use Gemini, then FreeLLMAPI, then AgentRouter as fallbacks."""
    try:
        return _gemini_native_response(prompt, json_mode=json_mode)
    except Exception as gemini_error:
        try:
            return _freellm_response(prompt, json_mode=json_mode)
        except Exception as freellm_error:
            try:
                return _agentrouter_response(prompt, json_mode=json_mode)
            except Exception as agentrouter_error:
                raise RuntimeError(
                    f"Gemini failed ({gemini_error}); local FreeLLMAPI failed ({freellm_error}); "
                    f"AgentRouter failed ({agentrouter_error})."
                ) from agentrouter_error


def understand_command(command):
    prompt = (
        "Interpret the user's voice command. Return ONLY one JSON object with keys "
        "action, platform, query, recipient, subject, task, due_time, reply, message. Allowed actions: "
        "play_song, email_send, email_draft, outlook_email, email_self, email_forward, gmail_list_drafts, "
        "gmail_list_forwarding_addresses, auto_forwarding_settings, messaging_send, todo_add, todo_list, answer, unknown. "
        "Use email_draft when the user asks to draft/save without sending; use email_send for an explicit send request or a request to write and send; use email_self when addressed to the user's own account; "
        "use email_forward only when the user asks to forward a specific existing message, and put sender/subject keywords in query. "
        "Use gmail_list_drafts or gmail_list_forwarding_addresses only when asked to list those items. "
        "Never change automatic forwarding settings; for auto_forwarding_settings only report that the user must manage this in Gmail settings. "
        "For play_song, query must identify one specific song, preferably in the form 'song title by artist'; "
        "never return an album, playlist, artist, or general music search. For random-song requests, choose one specific song. For email, "
        "Use Gmail email actions only when the user explicitly asks for Gmail. For every other email request, use outlook_email, "
        "including requests to compose, save as a draft, or send from Outlook desktop. Put the email body in reply and leave recipient/subject blank if missing. "
        "For messaging_send, use platform 'whatsapp' or 'snapchat' based on the user's wording, "
        "put the intended person or phone/username in recipient, and put the message text in message. "
        "The owner and user of this assistant is named Sushant Singh. Use the owner's name when relevant to requested messages or email sign-offs, but do not add it when inappropriate. "
        "Understand natural wording without requiring fixed trigger phrases. If the user gives a purpose "
        "but not exact wording, compose a concise message in message. Never claim it was sent; "
        "the application reports completion only after the desktop app accepts the message. "
        "For todo_add, put the task in task and any stated time in due_time (ISO 8601 if clear). "
        "For ordinary questions, answer in reply. Never claim to have completed an action.\n"
        f"User command: {command}"
    )
    raw = gemini_response(prompt, json_mode=True).strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    # Be tolerant if a model adds a short preface or trailing text around JSON.
    object_start = raw.find("{")
    if object_start < 0:
        raise ValueError("Gemini returned no JSON object for the command")
    result, _end = json.JSONDecoder().raw_decode(raw[object_start:])
    if not isinstance(result, dict):
        raise ValueError("Gemini returned a command response that was not a JSON object")
    return result


def _spotify_process_path(process_id):
    """Return a Windows process image path without reading its child controls."""
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)
    ]
    kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(0x1000, False, process_id)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        capacity = ctypes.c_ulong(32768)
        image_path = ctypes.create_unicode_buffer(capacity.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, image_path, ctypes.byref(capacity)):
            return image_path.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _spotify_app_window(query=None):
    from pywinauto import Desktop

    desktop = Desktop(backend="win32")

    def find_spotify_window():
        for candidate in desktop.windows():
            try:
                if not candidate.is_visible() or candidate.class_name() != "Chrome_WidgetWin_1":
                    continue
                image_path = _spotify_process_path(candidate.process_id())
                if os.path.basename(image_path).lower() == "spotify.exe":
                    return candidate
            except Exception:
                continue
        return None

    window = find_spotify_window()
    if window is None:
        try:
            os.startfile(f"shell:AppsFolder\\{SPOTIFY_APP_ID}")
        except Exception as error:
            raise RuntimeError("Spotify desktop could not be launched.") from error
        deadline = time.time() + 25
        while time.time() < deadline:
            window = find_spotify_window()
            if window is not None:
                break
            time.sleep(0.5)
    if window is None:
        raise RuntimeError("Spotify desktop window was not found; no browser player was launched.")

    try:
        window.restore()
        window.maximize()
    except Exception:
        pass
    window.set_focus()
    time.sleep(0.4)
    return window


def _spotify_play_search_result(window, query):
    # Spotify's Windows app exposes a Chromium window whose title is the
    # currently playing track. Focus Spotify's own search with its shortcut;
    # clicking a guessed search-field coordinate can leave the old page active.
    bounds = window.client_rect()
    width, height = bounds.width(), bounds.height()
    if width < 500 or height < 400:
        raise RuntimeError("Spotify's desktop window is too small to control safely.")

    previous_title = window.window_text().strip()
    window.set_focus()
    window.type_keys("^l^a{BACKSPACE}" + query + "{ENTER}", with_spaces=True, pause=0.03)
    time.sleep(4)

    # Spotify's layout changes between search results, album pages, and window
    # sizes. Never click a fixed screen position: that can open an unrelated
    # album or the currently playing track. Find the requested result in the
    # accessibility tree, then click its own Play button.
    from pywinauto import Desktop

    uia_window = Desktop(backend="uia").window(handle=window.handle)
    ignored_words = {"a", "an", "the", "by", "on", "spotify", "play", "song", "track", "please"}
    requested_words = {word for word in re.findall(r"[a-z0-9]+", query.lower()) if word not in ignored_words}
    if not requested_words:
        raise RuntimeError(f"Could not identify a specific track in '{query}'.")

    deadline = time.time() + 18
    clicked = False
    clicked_track = ""
    songs_filter_selected = False
    while time.time() < deadline and not clicked:
        try:
            controls = uia_window.descendants()
            if not songs_filter_selected:
                songs_filter = next(
                    (
                        control for control in controls
                        if (control.window_text() or "").strip().lower() == "songs"
                        and control.element_info.control_type in {"Button", "TabItem", "RadioButton"}
                    ),
                    None,
                )
                if songs_filter is not None:
                    try:
                        songs_filter.click_input()
                        songs_filter_selected = True
                        time.sleep(1.5)
                        continue
                    except Exception:
                        pass
                # Spotify sometimes exposes the filter chips as anonymous
                # Chromium elements. The Songs chip is in a stable filter row;
                # use a client-area-relative point only when UI Automation
                # cannot name it (never use this point for a track result).
                window.click_input(coords=(int(width * 0.115), int(height * 0.105)))
                songs_filter_selected = True
                time.sleep(1.5)
                continue

            # In the Songs filter the first track is the first Play button in
            # the results area. Its title can differ from the spoken query
            # (for example, Spotify may rank a remix first), so use row order
            # instead of fuzzy title matching.
            play_buttons = []
            for control in controls:
                try:
                    if control.element_info.control_type != "Button":
                        continue
                    name = (control.window_text() or "").strip().lower()
                    rect = control.rectangle()
                    if (
                        "play" in name
                        and rect.left > int(width * 0.04)
                        and int(height * 0.12) < rect.top < int(height * 0.88)
                    ):
                        play_buttons.append((rect.top, rect.left, control))
                except Exception:
                    continue
            if play_buttons:
                play_buttons.sort(key=lambda item: (item[0], item[1]))
                button = play_buttons[0][2]
                button_name = (button.window_text() or "").strip()
                clicked_track = re.sub(r"(?i)^\s*play\s*", "", button_name).strip()
                button.click_input()
                clicked = True

            # Some Spotify builds do not expose row Play buttons. In that case
            # activate the first visible song row itself; rows in the Songs
            # filter play tracks, while clicking a result from All can open an
            # album or artist page.
            if not clicked:
                first_rows = []
                for control in controls:
                    try:
                        kind = control.element_info.control_type
                        name = (control.window_text() or "").strip()
                        rect = control.rectangle()
                        if (
                            name
                            and name.lower() not in {"title", "plays", "song", "songs"}
                            and kind in {"DataItem", "ListItem"}
                            and rect.left > int(width * 0.04)
                            and int(height * 0.12) < rect.top < int(height * 0.88)
                        ):
                            first_rows.append((rect.top, rect.left, control))
                    except Exception:
                        continue
                if first_rows:
                    first_rows.sort(key=lambda item: (item[0], item[1]))
                    row = first_rows[0][2]
                    clicked_track = (row.window_text() or "").strip()
                    row.click_input()
                    clicked = True
            if not clicked:
                # Last resort for Spotify builds that expose neither named
                # Play buttons nor list rows: activate the first song row in
                # the Songs results column, below the filter chips.
                window.click_input(coords=(int(width * 0.16), int(height * 0.20)))
                clicked_track = query
                clicked = True
        except Exception:
            pass
        if not clicked:
            time.sleep(0.5)

    if not songs_filter_selected:
        raise RuntimeError(
            "Spotify's Songs search filter could not be identified, so no result was opened."
        )
    if not clicked:
        raise RuntimeError(
            f"Spotify could not identify the requested song in the Songs results for '{query}'. "
            "No other result was opened."
        )

    deadline = time.time() + 8
    playing = ""
    while time.time() < deadline:
        playing = window.window_text().strip()
        if playing and playing != previous_title:
            break
        time.sleep(0.4)

    playing = window.window_text().strip()
    # Spotify does not consistently update its window title on playback.
    # The click itself confirms the selected first result was activated.
    if playing and playing != previous_title:
        return playing
    return clicked_track or query


def open_spotify(query):
    window = _spotify_app_window(query)
    playing = _spotify_play_search_result(window, query)
    try:
        # This invokes the native Windows title-bar minimize control (the
        # button beside the profile area), rather than Spotify's own controls.
        window.minimize()
    except Exception:
        pass
    return playing


def add_todo(task, due_time=""):
    try:
        with open(TODO_FILE, "r", encoding="utf-8") as todo_file:
            todos = json.load(todo_file)
    except (FileNotFoundError, json.JSONDecodeError):
        todos = []
    todos.append({"task": task, "due_time": due_time, "created_at": datetime.datetime.now().isoformat(timespec="seconds")})
    with open(TODO_FILE, "w", encoding="utf-8") as todo_file:
        json.dump(todos, todo_file, ensure_ascii=False, indent=2)


def _gmail_token():
    """Load or obtain a Gmail API token using the installed-app OAuth flow."""
    if not os.path.exists(GMAIL_CREDENTIALS_FILE):
        raise RuntimeError("credentials.json is missing from the project folder")
    with open(GMAIL_CREDENTIALS_FILE, "r", encoding="utf-8") as credential_file:
        credentials = json.load(credential_file)
    app = credentials.get("installed") or credentials.get("web")
    if not app:
        raise RuntimeError("credentials.json is not a Google OAuth client file")

    token = {}
    try:
        with open(GMAIL_TOKEN_FILE, "r", encoding="utf-8") as token_file:
            token = json.load(token_file)
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    expires_at = token.get("expires_at", 0)
    if token.get("access_token") and expires_at > datetime.datetime.now().timestamp() + 60:
        granted = set(token.get("scope", "").split())
        if not set(GMAIL_SCOPES).issubset(granted):
            token = {}
        else:
            return token["access_token"]

    if token.get("refresh_token"):
        refresh_data = urllib.parse.urlencode({
            "client_id": app["client_id"],
            "client_secret": app.get("client_secret", ""),
            "refresh_token": token["refresh_token"],
            "grant_type": "refresh_token",
        }).encode("utf-8")
        request = urllib.request.Request(app.get("token_uri", "https://oauth2.googleapis.com/token"), data=refresh_data, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                refreshed = json.loads(response.read().decode("utf-8"))
            token.update(refreshed)
            token["expires_at"] = datetime.datetime.now().timestamp() + refreshed.get("expires_in", 3600)
            os.makedirs(GMAIL_TOKEN_DIR, exist_ok=True)
            with open(GMAIL_TOKEN_FILE, "w", encoding="utf-8") as token_file:
                json.dump(token, token_file, indent=2)
            return token["access_token"]
        except urllib.error.HTTPError:
            token = {}

    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    state = secrets.token_urlsafe(24)
    callback = {}
    server = HTTPServer(("localhost", 0), None)
    redirect_uri = f"http://localhost:{server.server_port}/"

    class OAuthCallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            callback["code"] = params.get("code", [None])[0]
            callback["state"] = params.get("state", [None])[0]
            callback["error"] = params.get("error", [None])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>Gmail authorization complete. You can close this tab and return to the assistant.</h2>")

        def log_message(self, *_args):
            return

    server.RequestHandlerClass = OAuthCallbackHandler
    server.timeout = 180
    auth_params = {
        "client_id": app["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(GMAIL_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    auth_url = app.get("auth_uri", "https://accounts.google.com/o/oauth2/auth") + "?" + urllib.parse.urlencode(auth_params)
    listener = threading.Thread(target=server.handle_request, daemon=True)
    listener.start()
    print("Opening Google to authorize Gmail access. Complete the consent page in your browser.")
    if not webbrowser.open(auth_url):
        print(f"Open this Google authorization page in your browser: {auth_url}")
    listener.join(timeout=185)
    server.server_close()
    if listener.is_alive() or callback.get("error"):
        raise RuntimeError("Gmail authorization was cancelled or timed out")
    if callback.get("state") != state or not callback.get("code"):
        raise RuntimeError("Gmail authorization response could not be verified")

    token_data = urllib.parse.urlencode({
        "client_id": app["client_id"],
        "client_secret": app.get("client_secret", ""),
        "code": callback["code"],
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode("utf-8")
    request = urllib.request.Request(app.get("token_uri", "https://oauth2.googleapis.com/token"), data=token_data, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        token = json.loads(response.read().decode("utf-8"))
    token["expires_at"] = datetime.datetime.now().timestamp() + token.get("expires_in", 3600)
    token["scope"] = token.get("scope", " ".join(GMAIL_SCOPES))
    os.makedirs(GMAIL_TOKEN_DIR, exist_ok=True)
    with open(GMAIL_TOKEN_FILE, "w", encoding="utf-8") as token_file:
        json.dump(token, token_file, indent=2)
    return token["access_token"]


def _gmail_api(method, endpoint, body=None, query=None):
    url = "https://gmail.googleapis.com/gmail/v1/users/me/" + endpoint.lstrip("/")
    if query:
        url += "?" + urllib.parse.urlencode(query, doseq=True)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + _gmail_token(),
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_body = response.read()
        return json.loads(response_body.decode("utf-8")) if response_body else {}
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gmail API returned HTTP {error.code}: {details[:400]}") from error


def _gmail_raw_message(recipient, subject, body):
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    return base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")


def _outlook_compose(command, interpretation, send=False):
    """Compose in Outlook desktop; send only after an explicit confirmation."""
    import tkinter as tk
    from tkinter import simpledialog, messagebox
    root = tk.Tk()
    root.withdraw()
    recipient = simpledialog.askstring("Outlook email", "Recipient email address:", initialvalue=interpretation.get("recipient", ""), parent=root)
    if not recipient:
        root.destroy()
        speak("Email composition cancelled.")
        return
    subject = simpledialog.askstring("Outlook email", "Subject:", initialvalue=interpretation.get("subject", ""), parent=root)
    if subject is None:
        root.destroy()
        speak("Email composition cancelled.")
        return
    body = (interpretation.get("reply") or "").strip() or gemini_response(f"Write the requested email body only.\n{command}").strip()
    if not body.strip():
        root.destroy()
        raise RuntimeError("No email body was produced; Outlook was not opened.")
    if send:
        preview = body[:700] + ("…" if len(body) > 700 else "")
        confirmed = messagebox.askyesno(
            "Confirm sending",
            f"Send this email from Outlook to {recipient}?\n\nSubject: {subject}\n\n{preview}",
            parent=root,
        )
        if not confirmed:
            root.destroy()
            speak("Email not sent.")
            return
    os.startfile("outlook:")
    time.sleep(3)
    from pywinauto import Desktop
    desktop = Desktop(backend="uia")
    outlook = desktop.window(title_re=r".*Outlook.*")
    outlook.wait("visible enabled", timeout=25)
    outlook.set_focus()
    outlook.type_keys("^n")
    time.sleep(1.5)
    outlook.type_keys(recipient, with_spaces=True)
    outlook.type_keys("{TAB}")
    outlook.type_keys(subject, with_spaces=True)
    outlook.type_keys("{TAB}")
    outlook.type_keys(body, with_spaces=True, pause=0.01)
    time.sleep(0.8)
    if send:
        send_button = None
        for candidate in desktop.windows():
            try:
                send_button = next(
                    (
                        control for control in candidate.descendants()
                        if control.element_info.control_type == "Button"
                        and (control.window_text() or "").strip().lower() == "send"
                    ),
                    None,
                )
                if send_button is not None:
                    break
            except Exception:
                continue
        if send_button is None:
            root.destroy()
            raise RuntimeError("Outlook compose opened, but its Send button was not found. The email remains unsent.")
        send_button.click_input()
        time.sleep(1.5)
        root.destroy()
        speak("Outlook accepted the email for sending.")
        print(f"Outlook email sent to {recipient}. Subject: {subject}")
    else:
        outlook.type_keys("^s")
        root.destroy()
        speak("Your email is composed and saved as a draft in Outlook.")
        print(f"Outlook draft saved for {recipient}. Subject: {subject}")


def _gmail_compose_window(command, interpretation, default_recipient=""):
    """Let the user review an AI email, then save it as a Gmail draft or send it."""
    import tkinter as tk
    from tkinter import simpledialog, messagebox

    root = tk.Tk()
    root.withdraw()
    recipient = simpledialog.askstring("Write an email", "Recipient's email address:", initialvalue=default_recipient or interpretation.get("recipient", ""), parent=root)
    if not recipient:
        root.destroy()
        speak("Email cancelled.")
        return
    subject = simpledialog.askstring("Write an email", "Subject:", initialvalue=interpretation.get("subject", ""), parent=root)
    if subject is None:
        root.destroy()
        speak("Email cancelled.")
        return
    body = interpretation.get("reply", "") or gemini_response(f"Write the requested email body. Return only the body, no subject or commentary.\n{command}")
    intent = {"choice": None, "body": body}

    window = tk.Toplevel(root)
    window.title("Review email")
    window.geometry("700x560")
    tk.Label(window, text=f"To: {recipient}", anchor="w").pack(fill="x", padx=12, pady=(12, 4))
    tk.Label(window, text=f"Subject: {subject}", anchor="w").pack(fill="x", padx=12, pady=4)
    body_box = tk.Text(window, wrap="word", height=22)
    body_box.pack(fill="both", expand=True, padx=12, pady=8)
    body_box.insert("1.0", body)

    def choose(choice):
        intent["choice"] = choice
        intent["body"] = body_box.get("1.0", "end-1c")
        window.destroy()

    controls = tk.Frame(window)
    controls.pack(fill="x", padx=12, pady=(0, 12))
    tk.Button(controls, text="Save as Gmail draft", command=lambda: choose("draft")).pack(side="left")
    tk.Button(controls, text="Send email", command=lambda: choose("send")).pack(side="right")
    tk.Button(controls, text="Cancel", command=lambda: choose("cancel")).pack(side="right", padx=8)
    window.protocol("WM_DELETE_WINDOW", lambda: choose("cancel"))
    root.wait_window(window)
    final_body = intent["body"]

    if intent["choice"] == "draft":
        root.destroy()
        result = _gmail_api("POST", "drafts", {"message": {"raw": _gmail_raw_message(recipient, subject, final_body)}})
        speak("Saved your email as a Gmail draft.")
        print(f"Gmail draft saved. Draft id: {result.get('id', 'unknown')}")
    elif intent["choice"] == "send":
        preview = final_body[:700] + ("…" if len(final_body) > 700 else "")
        confirmed = messagebox.askyesno("Confirm sending", f"Send this email to {recipient}?\n\nSubject: {subject}\n\n{preview}", parent=root)
        root.destroy()
        if not confirmed:
            speak("Email not sent.")
            return
        result = _gmail_api("POST", "messages/send", {"raw": _gmail_raw_message(recipient, subject, final_body)})
        speak("Email sent through Gmail.")
        print(f"Gmail message sent. Message id: {result.get('id', 'unknown')}")
    else:
        root.destroy()
        speak("Email cancelled.")



def _normalize_contact_name(value):
    return " ".join("".join(character.lower() if character.isalnum() else " " for character in value).split())


def _messaging_desktop(platform):
    """Open the installed messaging app and return its UI Automation window."""
    import tempfile
    import comtypes.client
    from pywinauto import Desktop

    cache_dir = os.path.join(tempfile.gettempdir(), "AdvancedVoiceAssistant_comtypes")
    os.makedirs(cache_dir, exist_ok=True)
    comtypes.client.gen_dir = cache_dir
    app_info = {
        "whatsapp": (WHATSAPP_APP_ID, "WhatsApp"),
        "snapchat": (SNAPCHAT_APP_ID, "Snapchat"),
    }
    if platform not in app_info:
        raise RuntimeError("Say WhatsApp or Snapchat so I know which desktop app to use.")
    app_id, title = app_info[platform]
    os.startfile(f"shell:AppsFolder\\{app_id}")
    desktop = Desktop(backend="uia")
    window = desktop.window(title_re=rf".*{title}.*")
    try:
        window.wait("visible enabled ready", timeout=25)
    except Exception as error:
        raise RuntimeError(f"The {title} desktop window could not be opened or accessed.") from error
    window.set_focus()
    return window, title


def _contact_match_score(query, candidate):
    query = _normalize_contact_name(query)
    candidate = _normalize_contact_name(candidate)
    if not query or not candidate:
        return 0
    if query == candidate:
        return 1.0
    if query in candidate or candidate in query:
        return 0.92
    return difflib.SequenceMatcher(None, query, candidate).ratio()


def _find_messaging_search(window):
    edits = window.descendants(control_type="Edit")
    for edit in edits:
        label = _normalize_contact_name(edit.element_info.name or "")
        if "search" in label and edit.is_visible() and edit.is_enabled():
            return edit
    # WhatsApp sometimes drops the accessible label after a previous search.
    # Its search box is the visible edit near the top of the left Chats pane.
    try:
        bounds = window.rectangle()
        candidates = []
        for edit in edits:
            if not edit.is_visible() or not edit.is_enabled():
                continue
            rect = edit.rectangle()
            if rect.top < bounds.top + 60 or rect.top > bounds.top + 210:
                continue
            if rect.left > bounds.left + (bounds.width() * 0.55):
                continue
            candidates.append((rect.top, edit))
        if candidates:
            return min(candidates, key=lambda item: item[0])[1]
    except Exception:
        pass
    raise RuntimeError("The app's contact search field wasn't available; no message was sent.")


def _find_contact_result(window, recipient):
    controls = window.descendants()
    chats_heading = next(
        (index for index, control in enumerate(controls)
         if (control.element_info.name or "").strip().lower() == "chats"
         and control.element_info.control_type in {"Text", "Heading"}),
        None,
    )
    if chats_heading is None:
        raise RuntimeError("WhatsApp's Chats results heading was not found; no message was sent.")

    messages_heading = next(
        (index for index in range(chats_heading + 1, len(controls))
         if (controls[index].element_info.name or "").strip().lower() == "messages"
         and controls[index].element_info.control_type in {"Text", "Heading"}),
        len(controls),
    )
    candidates = []
    for control in controls[chats_heading + 1:messages_heading]:
        try:
            if not control.is_visible() or not control.is_enabled():
                continue
            kind = control.element_info.control_type
            if kind not in {"ListItem", "Button", "DataItem"}:
                continue
            name = (control.element_info.name or "").strip()
            # WhatsApp may combine a contact name with preview text and time.
            for child in control.children():
                try:
                    child_name = (child.element_info.name or "").strip()
                    if child.element_info.control_type in {"Text", "Heading"} and child_name:
                        name = child_name
                        break
                except Exception:
                    continue
            name = re.split(r"\s*(?:,|\u00b7|\u2022|\n)\s*", name, maxsplit=1)[0].strip()
            score = _contact_match_score(recipient, name)
            if score < 0.62:
                continue
            candidates.append((score, control, name))
        except Exception:
            continue

    if not candidates:
        raise RuntimeError(f"No contact under Chats matched '{recipient}'; no message was sent.")
    # Keep the app's order when several contacts match; use the first row.
    return candidates[0][1], candidates[0][2]


def _find_message_input(window):
    controls = []
    try:
        window_rect = window.rectangle()
    except Exception:
        window_rect = None
    for control in window.descendants():
        try:
            kind = control.element_info.control_type
            label = _normalize_contact_name(control.element_info.name or "")
            if kind not in {"Edit", "Document"} or not control.is_visible() or not control.is_enabled():
                continue
            if "search" in label or "address" in label:
                continue
            rect = control.rectangle()
            if window_rect and rect.bottom < window_rect.bottom - 180:
                continue
            if any(hint in label for hint in ("type a message", "message input", "message box")):
                return control
            controls.append((rect.bottom, control))
        except Exception:
            continue
    if not controls:
        raise RuntimeError("The chat message field wasn't available; no message was sent.")
    return max(controls, key=lambda item: item[0])[1]


def _verify_open_chat(window, recipient):
    """Confirm the opened conversation still identifies the requested recipient."""
    names = set()
    for control in window.descendants():
        try:
            if not control.is_visible():
                continue
            name = (control.element_info.name or "").strip()
            if name:
                names.add(name)
        except Exception:
            continue
    if not names:
        raise RuntimeError("The selected conversation couldn't be verified; no message was sent.")
    best = max((_contact_match_score(recipient, name) for name in names), default=0)
    if best < 0.72:
        raise RuntimeError("The selected conversation didn't match the requested recipient; no message was sent.")


def _chat_message_window(command, interpretation):
    """Find the requested contact in the installed app, then send without a review dialog."""
    platform = (interpretation.get("platform") or "").strip().lower()
    recipient = (interpretation.get("recipient") or "").strip()
    message = (interpretation.get("message") or interpretation.get("reply") or "").strip()
    if not recipient:
        raise RuntimeError("Gemini couldn't identify the message recipient; no message was sent.")
    if not message:
        message = gemini_response(
            f"Write only the short message requested by the user. Do not add a subject or explanation.\n{command}"
        ).strip()
    if not message:
        raise RuntimeError("Gemini couldn't compose the message; no message was sent.")

    window, app_name = _messaging_desktop(platform)
    search = _find_messaging_search(window)
    search.set_focus()
    try:
        search.type_keys("^a")
        search.type_keys("{BACKSPACE}")
        search.set_edit_text(recipient)
    except Exception:
        search.type_keys("^a")
        search.type_keys("{BACKSPACE}")
        search.type_keys(recipient, with_spaces=True, pause=0.02)
    time.sleep(1.0)
    contact_control, matched_name = _find_contact_result(window, recipient)
    try:
        contact_control.invoke()
    except Exception:
        contact_control.click_input()
    time.sleep(0.8)
    _verify_open_chat(window, matched_name)
    message_input = _find_message_input(window)
    message_input.set_focus()

    import tkinter as tk
    clipboard = tk.Tk()
    clipboard.withdraw()
    clipboard.clipboard_clear()
    clipboard.clipboard_append(message)
    clipboard.update()
    clipboard.destroy()
    message_input.type_keys("^v")
    time.sleep(0.15)
    send_button = None
    for control in window.descendants():
        try:
            name = _normalize_contact_name(control.element_info.name or "")
            if (control.element_info.control_type == "Button"
                    and name in {"send", "send message"}
                    and control.is_visible() and control.is_enabled()):
                send_button = control
                break
        except Exception:
            continue
    if send_button is not None:
        try:
            send_button.invoke()
        except Exception:
            send_button.click_input()
    else:
        # Some WhatsApp versions don't expose the send icon to UI Automation.
        message_input.set_focus()
        message_input.type_keys("{ENTER}")
    time.sleep(0.7)
    sent = False
    for control in window.descendants():
        try:
            if message.strip() in (control.element_info.name or "") and control.is_visible():
                sent = True
                break
        except Exception:
            continue
    if not sent:
        raise RuntimeError("WhatsApp did not show the message as sent; please check the chat.")
    print(f"Sent a message using {app_name} to the first matching contact.")
    speak(f"Message sent to {matched_name} on {app_name}.")


def _gmail_body_text(payload):
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        data = payload["body"]["data"]
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        text = _gmail_body_text(part)
        if text:
            return text
    return ""


def _gmail_header(message, name):
    return next((header.get("value", "") for header in message.get("payload", {}).get("headers", []) if header.get("name", "").lower() == name.lower()), "")


def _gmail_forward(command, interpretation):
    import tkinter as tk
    from tkinter import simpledialog, messagebox

    query = (interpretation.get("query") or "").strip()
    search = _gmail_api("GET", "messages", query={"q": query or "in:anywhere", "maxResults": 5})
    matches = search.get("messages", [])
    if not matches:
        speak("I couldn't find a matching email to forward.")
        return
    details = [_gmail_api("GET", f"messages/{item['id']}", query={"format": "full"}) for item in matches]
    summaries = [f"{i + 1}. {_gmail_header(item, 'From')} — {_gmail_header(item, 'Subject')}" for i, item in enumerate(details)]
    root = tk.Tk()
    root.withdraw()
    selection = simpledialog.askinteger("Forward email", "Choose a message to forward:\n\n" + "\n".join(summaries), minvalue=1, maxvalue=len(details), parent=root)
    if selection is None:
        root.destroy()
        speak("Forwarding cancelled.")
        return
    selected = details[selection - 1]
    recipient = simpledialog.askstring("Forward email", "Recipient's email address:", initialvalue=interpretation.get("recipient", ""), parent=root)
    if not recipient:
        root.destroy()
        speak("Forwarding cancelled.")
        return
    original_subject = _gmail_header(selected, "Subject")
    subject = original_subject if original_subject.lower().startswith("fwd:") else "Fwd: " + original_subject
    forwarded = (
        f"\n\n---------- Forwarded message ----------\n"
        f"From: {_gmail_header(selected, 'From')}\n"
        f"Date: {_gmail_header(selected, 'Date')}\n"
        f"Subject: {original_subject}\n\n"
        f"{_gmail_body_text(selected.get('payload', {}))}"
    )
    preview = forwarded[:700] + ("…" if len(forwarded) > 700 else "")
    if not messagebox.askyesno("Confirm forwarding", f"Forward this email to {recipient}?\n\nSubject: {subject}\n\n{preview}", parent=root):
        root.destroy()
        speak("Email not forwarded.")
        return
    root.destroy()
    result = _gmail_api("POST", "messages/send", {"raw": _gmail_raw_message(recipient, subject, forwarded)})
    speak("Email forwarded through Gmail.")
    print(f"Forwarded Gmail message. Message id: {result.get('id', 'unknown')}")


def _gmail_list_drafts():
    drafts = _gmail_api("GET", "drafts", query={"maxResults": 10, "fields": "drafts(id,message(id))"}).get("drafts", [])
    if not drafts:
        speak("You have no Gmail drafts.")
        return
    lines = []
    for draft in drafts:
        message_id = draft.get("message", {}).get("id")
        if message_id:
            message = _gmail_api("GET", f"messages/{message_id}", query={"format": "metadata", "metadataHeaders": ["To", "Subject"]})
            lines.append(_gmail_header(message, "Subject") or "(no subject)")
    speak("Your recent Gmail drafts are: " + "; ".join(lines))


def _gmail_list_forwarding_addresses():
    addresses = _gmail_api("GET", "settings/forwardingAddresses").get("forwardingAddresses", [])
    if not addresses:
        speak("There are no saved Gmail forwarding addresses.")
        return
    speak("Saved forwarding addresses: " + "; ".join(f"{item.get('forwardingEmail')} ({item.get('verificationStatus')})" for item in addresses))


def _gmail_auto_forwarding_status():
    status = _gmail_api("GET", "settings/autoForwarding")
    if not status.get("enabled"):
        speak("Automatic forwarding is off in Gmail.")
    else:
        speak(f"Automatic forwarding is on to {status.get('emailAddress', 'an address')}, with disposition {status.get('disposition', 'unchanged')}.")


def run_gemini_task(command):
    result = understand_command(command)
    action = result.get("action", "unknown")
    if action == "play_song":
        query = result.get("query") or "song of the day"
        try:
            playing = open_spotify(query)
        except Exception as error:
            print(f"Spotify playback failed: {error}")
            speak("I couldn't find and play a matching Spotify track.")
            return
        speak(f"Playing {playing} on Spotify.")
    elif action in {"email_send", "email_draft", "email"}:
        # Outlook is the default desktop workflow; Gmail is used only when the
        # user explicitly names it. Sending in Outlook gets a final preview
        # confirmation before the Send button is activated.
        if re.search(r"\bgmail\b", command, re.IGNORECASE):
            _gmail_compose_window(command, result)
        else:
            wants_send = action == "email_send" or (
                action != "email_draft"
                and bool(re.search(r"\b(send|sending)\b", command, re.IGNORECASE))
                and not bool(re.search(r"\b(don't|do not|never)\s+send\b", command, re.IGNORECASE))
            )
            _outlook_compose(command, result, send=wants_send)
    elif action == "outlook_email":
        wants_send = (
            bool(re.search(r"\b(send|sending)\b", command, re.IGNORECASE))
            and not bool(re.search(r"\b(don't|do not|never)\s+send\b", command, re.IGNORECASE))
        )
        _outlook_compose(command, result, send=wants_send)
    elif action in {"messaging_send", "chat_send"}:
        _chat_message_window(command, result)
    elif action == "email_self":
        profile = _gmail_api("GET", "profile")
        _gmail_compose_window(command, result, default_recipient=profile.get("emailAddress", ""))
    elif action == "email_forward":
        _gmail_forward(command, result)
    elif action == "gmail_list_drafts":
        _gmail_list_drafts()
    elif action == "gmail_list_forwarding_addresses":
        _gmail_list_forwarding_addresses()
    elif action == "auto_forwarding_settings":
        _gmail_auto_forwarding_status()
    elif action == "todo_add":
        task = (result.get("task") or "").strip()
        if not task:
            speak("I couldn't identify the task. Please say it again.")
            return
        due_time = result.get("due_time") or ""
        add_todo(task, due_time)
        speak(f"Added to your to-do list: {task}." + (f" Due {due_time}." if due_time else ""))
    elif action == "todo_list":
        try:
            with open(TODO_FILE, "r", encoding="utf-8") as todo_file:
                todos = json.load(todo_file)
        except (FileNotFoundError, json.JSONDecodeError):
            todos = []
        speak("Your to-do list is empty." if not todos else "Your tasks are: " + "; ".join(item["task"] for item in todos))
    elif action == "answer" and result.get("reply"):
        speak(result["reply"])
    else:
        speak("I couldn't work out that command. Please try saying it another way.")


def _wikipedia_fallback(command):
    """Answer common informational questions if Gemini is temporarily unavailable."""
    topic = command.strip().rstrip(" ?.!\t")
    prefixes = (
        "what do you know about ", "tell me about ", "what is ", "what are ",
        "who is ", "who was ", "where is ", "where are ", "explain ",
        "give me information about ", "information about ",
    )
    lowered_topic = topic.lower()
    for prefix in prefixes:
        if lowered_topic.startswith(prefix):
            topic = topic[len(prefix):].strip().rstrip(" ?.!\t")
            break
    if not topic:
        return None

    try:
        return wikipedia.summary(topic, sentences=3, auto_suggest=True)
    except wikipedia.exceptions.DisambiguationError as error:
        options = ", ".join(error.options[:3])
        return f"I found several topics for {topic}. Please be more specific. For example: {options}."
    except (wikipedia.exceptions.PageError, wikipedia.exceptions.WikipediaException):
        return None


async def _read_windows_location():
    from winrt.windows.devices.geolocation import GeolocationAccessStatus, Geolocator

    access = await Geolocator.request_access_async()
    if access != GeolocationAccessStatus.ALLOWED:
        return access, None

    locator = Geolocator()
    locator.desired_accuracy_in_meters = 50
    position = await asyncio.wait_for(locator.get_geoposition_async(), timeout=20)
    point = position.coordinate.point.position
    return access, (point.latitude, point.longitude, position.coordinate.accuracy)


def speak(text):
    engine = pyttsx3.init()
    voices = engine.getProperty('voices')
    if len(voices) > 1:
        engine.setProperty('voice', voices[1].id)
    engine.say(text)
    engine.runAndWait()


def process_command(command):
    command = command.lower()

    if 'play' in command and re.search(r"\byoutube\b", command):
        query = re.sub(r"\bplay\b", " ", command, count=1)
        query = re.sub(r"\bon\s+youtube\b", " ", query)
        query = re.sub(r"\byoutube\b", " ", query)
        query = re.sub(r"^\s*(?:i want to|i would like to|i'd like to|please)\s+", " ", query)
        query = " ".join(query.split())
        if query:
            try:
                import pywhatkit

                pywhatkit.playonyt(query)
                speak(f'Playing {query}')
            except Exception as error:
                print(f"YouTube playback failed: {error}")
                speak("I couldn't reach YouTube. Check your internet connection and try again.")
        else:
            speak("What would you like to play on YouTube?")

    elif 'date' in command:
        today = datetime.date.today()
        speak(f"Today's date is {today}")

    elif 'time' in command:
        now = datetime.datetime.now().strftime('%I:%M %p')
        speak(f"The current time is {now}")

    elif 'who is' in command:
        person = command.replace('who is', '').strip()
        if person:
            try:
                info = wikipedia.summary(person, sentences=2)
                speak(info)
            except wikipedia.exceptions.DisambiguationError:
                speak(
                    f"There are multiple results for {person}. Please be more specific. Try one of these: {', '.join(wikipedia.search(person)[:3])}")  # Suggest top 3 results
            except wikipedia.exceptions.PageError:
                search_results = wikipedia.search(person)
                if search_results:
                    speak(
                        f"I couldn't find a direct page for {person}. Did you mean one of these? {', '.join(search_results[:3])}")
                else:
                    speak(
                        f"I couldn't find information on {person}. Please try a different name or check the spelling.")
            except Exception as e:
                try:
                    run_gemini_task(command)
                except Exception as fallback_error:
                    print(f"Gemini fallback unavailable: {fallback_error}")
                    speak(f"There was an error looking up {person}. Please try again later.")
        else:
            speak("Who would you like to know about?")

    elif 'phone number' in command:
        for name in phone_numbers.keys():
            if name in command:
                speak(f"{name}'s phone number is {phone_numbers[name]}")
                return
        speak("I couldn't find a phone number for that name.")

    elif 'account number' in command:
        for name in bank_account_numbers.keys():
            if name in command:
                speak(f"{name}'s bank account number is {bank_account_numbers[name]}")
                return
        speak("I couldn't find a bank account number for that name.")


    elif 'what are you' in command:
        speak(
            "I am your diva your voice assistant, built using Python. I can help with tasks like playing music, telling the time, and more!")


    elif 'what is my current location' in command:
        try:
            from winrt.windows.devices.geolocation import GeolocationAccessStatus

            access, coordinates = asyncio.run(_read_windows_location())
            if access != GeolocationAccessStatus.ALLOWED:
                print("Windows location access is off or denied.")
                print("Turn on Location services and 'Let desktop apps access your location' in Settings > Privacy & security > Location.")
                try:
                    os.startfile("ms-settings:privacy-location")
                except OSError as settings_error:
                    print(f"Couldn't open Location settings automatically: {settings_error}")
                speak("Windows location access is off or denied. I opened Location settings. Turn on Location services and desktop app access, then try again.")
                return

            latitude, longitude, accuracy = coordinates
            print(f"Device location: {latitude:.6f}, {longitude:.6f} (accuracy about {accuracy:.0f} meters)")
            speak(f"Your location is latitude {latitude:.5f}, longitude {longitude:.5f}. Accuracy is about {accuracy:.0f} meters.")
        except (ImportError, OSError, RuntimeError, TimeoutError, asyncio.TimeoutError) as e:
            print(f"Windows location lookup failed: {type(e).__name__}: {e}")
            print("If Windows location is on, check Settings > Privacy & security > Location and allow desktop apps to access your location.")
            speak("I couldn't get your device location. Check Windows Location settings and desktop app access, then try again.")

    else:
        try:
            run_gemini_task(command)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, RuntimeError) as e:
            print(f"Gemini could not handle the command: {e}")
            fallback_answer = _wikipedia_fallback(command)
            if fallback_answer:
                speak(fallback_answer)
            else:
                speak("Gemini is temporarily unavailable, and I couldn't find an answer in Wikipedia. Please try again shortly.")


def commands():
    try:
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source)
            print('Listening... Say your command.')
            audio = r.listen(source)
            command = r.recognize_google(audio).lower()
            print(f"You said: {command}")  # This helps debug what was heard
            process_command(command)
    except sr.UnknownValueError:
        # Ignore silence, background audio, and speech that could not be
        # recognized. Speaking here can be picked up by the microphone and
        # create a repeated prompt loop.
        print("No clear command heard; waiting for the next command.")
    except sr.RequestError as e:
        speak("There was an issue with the speech service. Please check your internet connection.")
    except AttributeError as e:
        # SpeechRecognition raises AttributeError when its optional PyAudio
        # dependency is missing. Stop the retry loop instead of repeatedly
        # trying to speak through an unavailable microphone setup.
        if "Could not find PyAudio" in str(e):
            print(
                "Microphone input is unavailable because PyAudio is not installed. "
                "Install it with: python -m pip install PyAudio"
            )
            raise SystemExit(1)
        raise
    except Exception as e:
        print(f"Error: {e}")
        # Report the error in the console. Trying to initialize speech output
        # here can hide the original microphone error or hang on some systems.


if __name__ == "__main__":
    try:
        # Fail early with a clear setup message if microphone support is absent.
        import pyaudio  # noqa: F401
    except ImportError:
        print(
            "Microphone input requires PyAudio. Install it into this Python "
            "interpreter with: python -m pip install PyAudio"
        )
        raise SystemExit(1)

    speak("Welcome, master. How've you been? Any Command?")

    while True:
        try:
            input("Press Enter when you're ready to give a voice command (Ctrl+C to quit)... ")
        except (EOFError, KeyboardInterrupt):
            print("\nAssistant stopped.")
            break
        commands()
