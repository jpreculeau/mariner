"""A stand-in for Home Assistant, for tests: on this computer alone."""

import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Set, Tuple
from unittest import TestCase
from urllib.parse import parse_qs, unquote, urlsplit

TOKEN = "stand-in.token"


class HomeAssistant:
    """Answers as the documented REST API does, and keeps what it was asked."""

    def history(self, path: str) -> Any:
        """As it answers: what each was at the beginning, then its changes."""
        parts = urlsplit(path)
        asked = parse_qs(parts.query, keep_blank_values=True)
        start = datetime.fromisoformat(unquote(parts.path.split("/")[-1])).timestamp()
        end = datetime.fromisoformat(asked["end_time"][0]).timestamp()
        past = self.past.get(asked["filter_entity_id"][0], [])
        before = [(start, was) for at, was in past if at <= start][-1:]
        found = before + [(at, was) for at, was in past if start < at < end]
        said = [
            {
                "state": was,
                "last_changed": datetime.fromtimestamp(at, timezone.utc).isoformat(),
            }
            for at, was in found
        ]
        return [said] if said else []

    def __init__(self, test: TestCase) -> None:
        # What there is: entities, and the older kind of notify actions.
        self.entities: Set[str] = {"notify.phone", "script.printer"}
        self.actions: Set[str] = {"mobile_app_old"}
        # What the sensors among them say, and what goes with it.
        self.states: Dict[str, Any] = {}
        # What it does when told to: the state its entity takes, if any.
        self.obeys: Dict[str, Optional[str]] = {
            "/api/services/switch/turn_on": "on",
            "/api/services/switch/turn_off": "off",
            "/api/services/homeassistant/turn_on": "on",
            "/api/services/homeassistant/turn_off": "off",
            "/api/services/light/turn_on": "on",
            "/api/services/light/turn_off": "off",
            "/api/services/timer/start": "active",
            "/api/services/timer/cancel": "idle",
        }
        # What its history has: when each entity began to be in each state.
        self.past: Dict[str, List[Tuple[float, str]]] = {}
        # What fails when asked for, by its path.
        self.fails: Set[str] = set()
        # An answer to give to everything instead.
        self.instead: Optional[Tuple[int, Dict[str, str]]] = None
        self.asked: List[Tuple[str, str, Any]] = []
        self.tokens: List[Optional[str]] = []
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                pass

            def _serve(self) -> None:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                stand_in.asked.append((self.command, self.path, body))
                stand_in.tokens.append(self.headers.get("Authorization"))
                status, headers = stand_in._answer(
                    self.path, self.headers.get("Authorization")
                )
                becomes = stand_in.obeys.get(self.path)
                if status == 200 and becomes and body["entity_id"] in stand_in.states:
                    entity = body.pop("entity_id")
                    before = stand_in.states[entity].get("attributes", {})
                    if before and "hs_color" in body:
                        before = {**before, "color_mode": "hs"}
                    # A light says what it was given: its hue, how bright.
                    stand_in.states[entity] = {
                        "state": becomes,
                        **({"attributes": {**before, **body}} if before else {}),
                    }
                    body["entity_id"] = entity
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                said = stand_in.states.get(self.path.split("/")[-1], {})
                if self.path.startswith("/api/history/period/"):
                    said = stand_in.history(self.path)
                answer = json.dumps(said).encode("utf-8")
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            do_GET = do_POST = _serve

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        # Whoever asked may have hung up before being answered.
        self.server.handle_error = lambda *_: None  # type: ignore[method-assign]
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}"
        serving: threading.Thread = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        serving.start()

        def close() -> None:
            self.server.shutdown()
            self.server.server_close()
            serving.join()

        test.addCleanup(close)

    def _answer(self, path: str, token: Optional[str]) -> Tuple[int, Dict[str, str]]:
        if self.instead is not None:
            return self.instead
        if token != f"Bearer {TOKEN}":
            return 401, {}
        if path in self.fails:
            return 500, {}
        if path.startswith("/api/states/"):
            known = self.entities | set(self.states)
            return (200 if path.split("/")[-1] in known else 404), {}
        if path.startswith("/api/services/notify/"):
            known = self.actions | {"send_message"}
            return (200 if path.split("/")[-1] in known else 400), {}
        if path in self.obeys or path.startswith("/api/history/period/"):
            return 200, {}
        return (200 if path in ("/api/", "/api/services/script/turn_on") else 404), {}

    def warm(self, state: str, unit: str = "°C") -> None:
        """Have sensor.shed say that it is *state*."""
        self.states["sensor.shed"] = {
            "state": state,
            "attributes": {"unit_of_measurement": unit},
        }

    def told(self) -> List[Tuple[str, Any]]:
        """What it was told to do: the path and the body of each."""
        return [(path, body) for method, path, body in self.asked if method == "POST"]
