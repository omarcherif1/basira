"""Client du modèle vision-langage.

Ordre : Claude (si ANTHROPIC_API_KEY) -> Groq (VLM_BASE_URL / VLM_MODEL, API compatible OpenAI)
-> Gemini (si GEMINI_API_KEY). Chaque modèle ne sert que si le précédent est indisponible.
"""
import base64
import json
import logging
import re
from collections.abc import Callable

import anthropic
from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError

from app import config
from app.clients import VLM_GATE, QuotaBusy, count_backup, count_tokens, make_client, with_rate_limit_retry
from app.prompts import build_user_prompt, system_prompt

log = logging.getLogger("basira")
_client: OpenAI | None = None
_backup: OpenAI | None = None
_claude: anthropic.Anthropic | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = make_client(config.VLM_BASE_URL, config.VLM_API_KEY, config.VLM_TIMEOUT)
    return _client


def _get_backup() -> OpenAI | None:
    global _backup
    if _backup is None and config.GEMINI_API_KEY:
        _backup = make_client(config.BACKUP_VLM_BASE_URL, config.GEMINI_API_KEY, config.VLM_TIMEOUT)
    return _backup


def _get_claude() -> anthropic.Anthropic | None:
    global _claude
    if _claude is None and config.ANTHROPIC_API_KEY:
        # Pas de nouvelle tentative : si Claude ne répond pas, Groq prend le relais tout de suite.
        _claude = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY, base_url=config.CLAUDE_BASE_URL or None,
                                      max_retries=0,
                                      timeout=anthropic.Timeout(30.0, connect=5.0, read=config.VLM_TIMEOUT))
    return _claude


class ClaudeUnavailable(Exception):
    """Claude n'a pas répondu (erreur, quota, réseau, refus) avant d'avoir dit quoi que ce soit."""


def _ask_claude(client, jpeg, question, language, scan_note, on_sentence, detections, history, task) -> dict:
    """Même question à Claude (Messages API). Réflexion coupée (« between_tools ») : réponse plus rapide."""
    spoken_any = False
    text = ""
    splitter = SentenceSplitter()
    try:
        with client.beta.messages.stream(
            model=config.CLAUDE_VLM_MODEL,
            max_tokens=config.CLAUDE_MAX_TOKENS,
            thinking={"type": "between_tools"},
            # Le prompt système (identique d'une question à l'autre) est mis en cache : moins cher, plus rapide.
            system=[{"type": "text", "text": system_prompt(task), "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(jpeg).decode()}},
                {"type": "text", "text": build_user_prompt(question, language, detections, scan_note, history)},
            ]}],
            # Refus du modèle (filtres de sécurité) : l'API relance elle-même la question sur un autre modèle Claude.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            for chunk in stream.text_stream:
                text += chunk
                if on_sentence is None:
                    continue
                partial, closed = spoken_so_far(text)
                if partial is None:
                    continue
                lang = _language_so_far(text) or language
                for sentence in splitter.feed(partial, closed):
                    spoken_any = True
                    on_sentence(sentence, lang)
            final = stream.get_final_message()
    except anthropic.APIError as exc:
        if spoken_any:
            raise  # une partie de la réponse a déjà été dite : pas de deuxième réponse par-dessus
        raise ClaudeUnavailable(type(exc).__name__) from exc
    usage = final.usage
    log.info("Claude tokens : %d entrée (+%d en cache) + %d sortie", usage.input_tokens,
             usage.cache_read_input_tokens or 0, usage.output_tokens)  # jamais le contenu
    if final.stop_reason == "refusal" and not spoken_any:
        raise ClaudeUnavailable("refusal")
    if final.stop_reason == "max_tokens":
        log.warning("Réponse Claude coupée par CLAUDE_MAX_TOKENS=%d", config.CLAUDE_MAX_TOKENS)
    return parse_answer(text)


def _create_with_retry(**kwargs):
    """Groq d'abord ; s'il est saturé (429) ou injoignable, même question au modèle de secours (Gemini)."""
    try:
        return with_rate_limit_retry(_get_client().chat.completions.create, "vlm", **kwargs)
    except (QuotaBusy, APIConnectionError, InternalServerError) as exc:
        backup = _get_backup()
        if backup is None:
            raise
        log.warning("VLM principal indisponible (%s) : secours %s", type(exc).__name__, config.BACKUP_VLM_MODEL)
    extra = {"reasoning_effort": config.BACKUP_REASONING_EFFORT} if config.BACKUP_REASONING_EFFORT else None
    count_backup()
    try:
        return backup.chat.completions.create(**{**kwargs, "model": config.BACKUP_VLM_MODEL, "extra_body": extra})
    except RateLimitError as exc:
        raise QuotaBusy("quota du secours atteint aussi") from exc


def ask_vlm(jpeg: bytes, question: str | None, language: str, scan_note: str | None = None,
            on_sentence: Callable[[str, str], None] | None = None, detections: list[dict] | None = None,
            history: list[dict] | None = None, task: str | None = None, steps: dict[str, int] | None = None) -> dict:
    """Envoie l'image + la question, renvoie la réponse JSON du modèle sous forme de dict.

    on_sentence(texte, langue) : si fourni, la réponse est demandée en streaming et chaque phrase
    de "spoken" est transmise dès qu'elle est complète, avant la fin du JSON.
    detections / history : positions mesurées par YOLOE et derniers échanges (voir build_user_prompt).
    task : prompt spécialisé choisi par le routeur (« money », « read », « describe »), sinon prompt général.
    Une seule requête au modèle à la fois (clients.VLM_GATE) : file pleine ou quota atteint -> QuotaBusy.
    steps : reçoit « vlm_queue », l'attente dans la file en ms.
    """
    with VLM_GATE.slot(steps):
        claude = _get_claude()
        if claude is not None:
            try:
                return _ask_claude(claude, jpeg, question, language, scan_note, on_sentence, detections,
                                   history, task)
            except ClaudeUnavailable as exc:
                log.warning("Claude indisponible (%s) : relais Groq", exc)
        return _ask(jpeg, question, language, scan_note, on_sentence, detections, history, task)


def _ask(jpeg, question, language, scan_note, on_sentence, detections, history, task) -> dict:
    image_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    extra = None
    if config.VLM_REASONING_EFFORT:
        extra = {"reasoning_effort": config.VLM_REASONING_EFFORT}
        if config.VLM_REASONING_EFFORT != "none":
            extra["reasoning_format"] = "hidden"  # le raisonnement n'arrive pas dans le JSON de la réponse
    kwargs = dict(
        model=config.VLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt(task)},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": build_user_prompt(question, language, detections, scan_note, history)},
            ]},
        ],
        temperature=0.2,
        max_tokens=config.VLM_MAX_TOKENS,
        extra_body=extra,
    )
    if on_sentence is None:
        completion = _create_with_retry(**kwargs)
        _log_usage(completion.usage)
        _warn_if_cut(completion.choices[0].finish_reason)
        return parse_answer(completion.choices[0].message.content or "")

    text = ""
    splitter = SentenceSplitter()
    for chunk in _create_with_retry(**kwargs, stream=True):
        # Groq envoie le nombre de tokens dans le dernier morceau, champ « x_groq ».
        groq = getattr(chunk, "x_groq", None)
        _log_usage(getattr(chunk, "usage", None) or (groq.get("usage") if isinstance(groq, dict) else None))
        if chunk.choices:
            _warn_if_cut(chunk.choices[0].finish_reason)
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


def _warn_if_cut(finish_reason: str | None):
    if finish_reason == "length":
        log.warning("Réponse VLM coupée par VLM_MAX_TOKENS=%d", config.VLM_MAX_TOKENS)


def _log_usage(usage):
    if not usage:
        return
    if isinstance(usage, dict):
        prompt, completion = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    else:
        prompt, completion = usage.prompt_tokens, usage.completion_tokens
    log.info("VLM tokens : %d entrée + %d sortie", prompt, completion)  # jamais le contenu
    count_tokens(prompt + completion)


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
    if text.startswith("{"):
        # JSON coupé (VLM_MAX_TOKENS atteint) : on garde "spoken" s'il est complet, jamais du JSON brut.
        spoken, closed = spoken_so_far(text)
        if spoken and closed:
            log.warning("JSON VLM incomplet : seule la réponse parlée est gardée")
            return {"spoken": spoken, "language": _language_so_far(text)}
        raise ValueError("JSON du VLM incomplet, sans réponse parlée")
    # Contenu non journalisé : il peut contenir un document privé lu par le modèle.
    log.warning("Réponse VLM non JSON (%d caractères), utilisée telle quelle", len(text))
    return {"spoken": text.strip()[:400], "uncertainty": "réponse du modèle non structurée"}
