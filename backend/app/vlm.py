"""Client du modèle vision-langage (Qwen3-VL) via une API compatible OpenAI.

Changer de fournisseur = changer VLM_BASE_URL / VLM_API_KEY / VLM_MODEL dans .env.
"""
import base64
import json
import logging
import re
import time
from collections.abc import Callable

from openai import OpenAI, RateLimitError

from app import config
from app.prompts import SYSTEM_PROMPT, build_user_prompt

log = logging.getLogger("basira")
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=config.VLM_BASE_URL or None,
            api_key=config.VLM_API_KEY,
            timeout=config.VLM_TIMEOUT,
            max_retries=0,  # on préfère répondre vite « réessaie » qu'attendre
        )
    return _client


# Quota gratuit (Groq : tokens par minute) : si le fournisseur demande d'attendre
# quelques secondes, on attend une fois plutôt que d'échouer.
MAX_RATE_LIMIT_WAIT_S = 10


def _create_with_retry(**kwargs):
    try:
        return _get_client().chat.completions.create(**kwargs)
    except RateLimitError as exc:
        wait = float(exc.response.headers.get("retry-after") or MAX_RATE_LIMIT_WAIT_S + 1)
        if wait > MAX_RATE_LIMIT_WAIT_S:
            raise
        log.warning("Quota VLM atteint, nouvel essai dans %.0f s", wait)
        time.sleep(wait)
        return _get_client().chat.completions.create(**kwargs)


def ask_vlm(jpeg: bytes, question: str | None, language: str, scan_note: str | None = None,
            on_sentence: Callable[[str, str], None] | None = None) -> dict:
    """Envoie l'image + la question, renvoie la réponse JSON du modèle sous forme de dict.

    on_sentence(texte, langue) : si fourni, la réponse est demandée en streaming et chaque phrase
    de "spoken" est transmise dès qu'elle est complète, avant la fin du JSON.
    """
    image_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    extra = {"reasoning_effort": config.VLM_REASONING_EFFORT} if config.VLM_REASONING_EFFORT else None
    kwargs = dict(
        model=config.VLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": build_user_prompt(question, language, scan_note=scan_note)},
            ]},
        ],
        temperature=0.2,
        max_tokens=config.VLM_MAX_TOKENS,
        extra_body=extra,
    )
    if on_sentence is None:
        completion = _create_with_retry(**kwargs)
        _log_usage(completion.usage)
        return parse_answer(completion.choices[0].message.content or "")

    text = ""
    splitter = SentenceSplitter()
    for chunk in _create_with_retry(**kwargs, stream=True):
        # Groq envoie le nombre de tokens dans le dernier morceau, champ « x_groq ».
        groq = getattr(chunk, "x_groq", None)
        _log_usage(getattr(chunk, "usage", None) or (groq.get("usage") if isinstance(groq, dict) else None))
        if not chunk.choices or not chunk.choices[0].delta.content:
            continue
        text += chunk.choices[0].delta.content
        partial, closed = spoken_so_far(text)
        if partial is None:
            continue
        lang = _language_so_far(text) or language
        for sentence in splitter.feed(partial, closed):
            on_sentence(sentence, lang)
    return parse_answer(text)


def _log_usage(usage):
    if not usage:
        return
    if isinstance(usage, dict):
        prompt, completion = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    else:
        prompt, completion = usage.prompt_tokens, usage.completion_tokens
    log.info("VLM tokens : %d entrée + %d sortie", prompt, completion)  # jamais le contenu


# --- Streaming : extraire "spoken" d'un JSON encore incomplet, puis le découper en phrases ---

_SPOKEN_KEY = re.compile(r'"spoken"\s*:\s*"')
_LANGUAGE_KEY = re.compile(r'"language"\s*:\s*"(derja|ar|fr)"')
_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": " ", "r": " ", "t": " "}


def _language_so_far(text: str) -> str | None:
    match = _LANGUAGE_KEY.search(text)
    return match.group(1) if match else None


def spoken_so_far(text: str) -> tuple[str | None, bool]:
    """Valeur (décodée) du champ "spoken" dans un JSON en cours d'écriture.

    Renvoie (None, False) si le champ n'a pas encore commencé, sinon (texte reçu, champ terminé ?).
    Une séquence d'échappement coupée en fin de texte est ignorée jusqu'au morceau suivant.
    """
    match = _SPOKEN_KEY.search(text)
    if not match:
        return None, False
    out = []
    i = match.end()
    while i < len(text):
        c = text[i]
        if c == '"':
            return "".join(out), True
        if c != "\\":
            out.append(c)
            i += 1
            continue
        if i + 1 >= len(text):
            break  # échappement incomplet : attendre la suite
        e = text[i + 1]
        if e == "u":
            if i + 6 > len(text):
                break
            try:
                out.append(chr(int(text[i + 2:i + 6], 16)))
            except ValueError:
                pass
            i += 6
        else:
            out.append(_ESCAPES.get(e, e))
            i += 2
    return "".join(out), False


# Fin de phrase : . ! ? ؟ … suivis d'un espace (pas « 2.5 », pas un point au milieu d'un mot).
_SENTENCE_END = re.compile(r"[.!?؟…]+(?=\s)")


class SentenceSplitter:
    """Reçoit le texte de "spoken" au fur et à mesure et rend chaque phrase une seule fois."""

    def __init__(self):
        self.sent = 0  # nombre de caractères déjà transmis

    def feed(self, partial: str, closed: bool) -> list[str]:
        sentences = []
        for match in _SENTENCE_END.finditer(partial, self.sent):
            sentence = partial[self.sent:match.end()].strip()
            self.sent = match.end()
            if sentence:
                sentences.append(sentence)
        if closed and partial[self.sent:].strip():
            sentences.append(partial[self.sent:].strip())
            self.sent = len(partial)
        return sentences


def parse_answer(text: str) -> dict:
    """Extrait le JSON de la réponse du modèle (tolère <think>…</think> et ```json)."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    match = re.search(r"\{.*\}", text, flags=re.S)
    if match:
        try:
            data = json.loads(match.group())
            if isinstance(data, dict) and data.get("spoken"):
                return data
        except json.JSONDecodeError:
            pass
    # Contenu non journalisé : il peut contenir un document privé lu par le modèle.
    log.warning("Réponse VLM non JSON (%d caractères), utilisée telle quelle", len(text))
    return {"spoken": text.strip()[:400], "uncertainty": "réponse du modèle non structurée"}
