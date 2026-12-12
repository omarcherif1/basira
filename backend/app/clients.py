"""Un seul client HTTP pour Groq (VLM et Whisper) : les connexions TLS restent ouvertes et sont
réutilisées d'une question à l'autre (pas de nouvelle poignée de main à chaque appel).

Délais d'attente explicites, et une seule nouvelle tentative courte si Groq répond 429 (quota).
"""
import logging
import time

import httpx
from openai import OpenAI, RateLimitError

log = logging.getLogger("basira")

CONNECT_TIMEOUT_S = 3.0  # serveur injoignable : on abandonne vite
RATE_LIMIT_MAX_WAIT_S = 2.0  # 429 : une seule nouvelle tentative, après 2 s au plus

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


def with_rate_limit_retry(call, **kwargs):
    """Appelle call(**kwargs) ; sur 429, attend (retry-after, 2 s au plus) et réessaie UNE fois.

    Un deuxième échec remonte : l'appelant répond alors la phrase de secours.
    """
    try:
        return call(**kwargs)
    except RateLimitError as exc:
        try:
            wait = float(exc.response.headers.get("retry-after") or 1)
        except ValueError:
            wait = 1.0
        wait = min(max(wait, 0.0), RATE_LIMIT_MAX_WAIT_S)
        log.warning("Quota Groq atteint (429), nouvelle tentative dans %.1f s", wait)
        time.sleep(wait)
        return call(**kwargs)
