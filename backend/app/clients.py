"""Un seul client HTTP pour Groq (VLM et Whisper) : les connexions TLS restent ouvertes et sont
réutilisées d'une question à l'autre (pas de nouvelle poignée de main à chaque appel).

Délais d'attente explicites. Quota Groq gratuit (le principal risque pour la démo) :
- jamais plus d'une requête au modèle vision à la fois, avec une file d'attente courte (VLM_GATE) ;
- 429 : une seule nouvelle tentative si retry-after < 2 s, sinon QuotaBusy tout de suite
  (l'appelant répond « استنى شوية وعاود ») ;
- appels et tokens de la dernière minute comptés pour les lignes perf (last_minute()).
"""
import logging
import threading
import time
from collections import deque
from contextlib import contextmanager

import httpx
from openai import OpenAI, RateLimitError

log = logging.getLogger("basira")

CONNECT_TIMEOUT_S = 3.0  # serveur injoignable : on abandonne vite
RATE_LIMIT_MAX_WAIT_S = 2.0  # 429 : nouvelle tentative seulement si Groq demande d'attendre moins que ça
VLM_MAX_WAITING = 1  # questions en attente derrière celle en cours ; au-delà : « استنى شوية وعاود »
VLM_MAX_WAIT_S = 4.0  # attente maximale dans la file (une réponse dure 1 à 3 s)


class QuotaBusy(Exception):
    """Quota Groq atteint (429) ou modèle déjà occupé : réponse immédiate « استنى شوية وعاود »."""


HTTP = httpx.Client(limits=httpx.Limits(max_connections=20, max_keepalive_connections=10, keepalive_expiry=120))


def make_client(base_url: str, api_key: str, timeout_s: float) -> OpenAI:
    """Client compatible OpenAI branché sur le client HTTP partagé.

    timeout_s : attente maximale d'une réponse (ou, en streaming, entre deux morceaux).
    """
    return OpenAI(
        base_url=base_url or None,
        api_key=api_key,
        http_client=HTTP,
        timeout=httpx.Timeout(timeout_s, connect=CONNECT_TIMEOUT_S),
        max_retries=0,  # les nouvelles tentatives sont gérées ici, pas par la bibliothèque
    )


class OneAtATime:
    """Une seule requête à la fois, au plus `max_waiting` en file, chacune attendant `max_wait_s` au plus."""

    def __init__(self, max_waiting: int, max_wait_s: float):
        self.max_waiting = max_waiting
        self.max_wait_s = max_wait_s
        self._free = threading.Semaphore(1)
        self._lock = threading.Lock()
        self._waiting = 0

    @contextmanager
    def slot(self, steps: dict[str, int] | None = None):
        t = time.perf_counter()
        if not self._free.acquire(blocking=False):
            with self._lock:
                if self._waiting >= self.max_waiting:
                    raise QuotaBusy("modèle occupé, file d'attente pleine")
                self._waiting += 1
            try:
                got = self._free.acquire(timeout=self.max_wait_s)
            finally:
                with self._lock:
                    self._waiting -= 1
            if not got:
                raise QuotaBusy(f"modèle occupé depuis plus de {self.max_wait_s:.0f} s")
        if steps is not None:
            steps["vlm_queue"] = round((time.perf_counter() - t) * 1000)
        try:
            yield
        finally:
            self._free.release()


VLM_GATE = OneAtATime(VLM_MAX_WAITING, VLM_MAX_WAIT_S)

# Appels Groq de la dernière minute : (horodatage, type, tokens). Type : vlm, stt ou 429.
_recent: deque[tuple[float, str, int]] = deque()
_recent_lock = threading.Lock()


def _count(kind: str, tokens: int = 0):
    with _recent_lock:
        _recent.append((time.monotonic(), kind, tokens))


def count_backup():
    """Un appel au modèle de secours (Gemini), quand Groq est saturé."""
    _count("backup")


def count_tokens(tokens: int):
    """Tokens (entrée + sortie) d'une réponse du VLM : c'est la limite qui bloque en premier (7 000/min)."""
    _count("tokens", tokens)


def last_minute() -> dict[str, int]:
    """Compteurs glissants sur 60 s, ajoutés à chaque ligne perf."""
    now = time.monotonic()
    with _recent_lock:
        while _recent and now - _recent[0][0] > 60:
            _recent.popleft()
        items = list(_recent)
    return {"groq_vlm_1min": sum(k == "vlm" for _, k, _ in items),
            "groq_stt_1min": sum(k == "stt" for _, k, _ in items),
            "groq_429_1min": sum(k == "429" for _, k, _ in items),
            "backup_vlm_1min": sum(k == "backup" for _, k, _ in items),
            "groq_tokens_1min": sum(n for _, k, n in items if k == "tokens")}


def _retry_after(exc: RateLimitError) -> float | None:
    try:
        return float(exc.response.headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def with_rate_limit_retry(call, kind: str, **kwargs):
    """Appelle call(**kwargs) en comptant l'appel (kind : « vlm » ou « stt »).

    429 : si Groq demande d'attendre moins de 2 s (retry-after), on attend et on réessaie UNE fois ;
    sinon, ou si la nouvelle tentative échoue aussi, QuotaBusy est levée tout de suite.
    """
    _count(kind)
    try:
        return call(**kwargs)
    except RateLimitError as exc:
        _count("429")
        wait = _retry_after(exc)
        if wait is None or wait >= RATE_LIMIT_MAX_WAIT_S:
            log.warning("Quota Groq atteint (429, %s, retry-after=%s) : pas de nouvelle tentative", kind, wait)
            raise QuotaBusy("quota Groq atteint") from exc
        log.warning("Quota Groq atteint (429, %s), nouvelle tentative dans %.1f s", kind, wait)
        time.sleep(max(wait, 0.0))
    _count(kind)
    try:
        return call(**kwargs)
    except RateLimitError as exc:
        _count("429")
        raise QuotaBusy("quota Groq atteint après la nouvelle tentative") from exc
