"""Client du modèle vision-langage (Qwen3-VL) via une API compatible OpenAI.

Changer de fournisseur = changer VLM_BASE_URL / VLM_API_KEY / VLM_MODEL dans .env.
"""
import base64
import json
import logging
import re

from openai import OpenAI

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


def ask_vlm(jpeg: bytes, question: str | None, language: str) -> dict:
    """Envoie l'image + la question, renvoie la réponse JSON du modèle sous forme de dict."""
    image_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    completion = _get_client().chat.completions.create(
        model=config.VLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": build_user_prompt(question, language)},
            ]},
        ],
        temperature=0.2,
        max_tokens=config.VLM_MAX_TOKENS,
    )
    return parse_answer(completion.choices[0].message.content or "")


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
