"""Les 3 derniers échanges de chaque session, pour comprendre « zid », « 3awed » et « w ba3d ».

En mémoire seulement (jamais sur disque, jamais dans les journaux), oubliés après 15 min sans
question. Une session = un lancement de l'appli (session_id choisi par le mobile).
"""
import threading
import time
from collections import deque

MAX_TURNS = 3
TTL_S = 15 * 60

_sessions: dict[str, tuple[float, deque]] = {}
_lock = threading.Lock()


def _purge(now: float):
    for key in [k for k, (last, _) in _sessions.items() if now - last > TTL_S]:
        del _sessions[key]


def get(session_id: str | None) -> list[dict]:
    """Échanges précédents {question, answer}, du plus ancien au plus récent."""
    if not session_id:
        return []
    with _lock:
        _purge(time.monotonic())
        entry = _sessions.get(session_id)
        return list(entry[1]) if entry else []


def last(session_id: str | None) -> dict | None:
    """Dernier échange {question, answer, display, language}, ou None."""
    turns = get(session_id)
    return turns[-1] if turns else None


def add(session_id: str | None, question: str | None, answer: str, display: str | None = None,
        language: str | None = None):
    if not session_id:
        return
    with _lock:
        now = time.monotonic()
        _purge(now)
        turns = _sessions.get(session_id, (now, deque(maxlen=MAX_TURNS)))[1]
        turns.append({"question": question or "", "answer": answer, "display": display, "language": language})
        _sessions[session_id] = (now, turns)
