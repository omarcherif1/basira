"""Reconnaissance vocale (Whisper) via une API compatible OpenAI (Groq par défaut)."""
from openai import OpenAI

from app import config

# Pas de paramètre `prompt` : testé avec des phrases de derja en exemple, Whisper
# recopiait ces phrases à la place de ce qui était réellement dit (hallucination).

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=config.STT_BASE_URL or None,
            api_key=config.STT_API_KEY,
            timeout=config.STT_TIMEOUT,
            max_retries=0,
        )
    return _client


def transcribe(audio: bytes, filename: str) -> str:
    """Audio (m4a, wav, mp3…) -> texte. La langue n'est pas imposée : derja, arabe et français mélangés."""
    result = _get_client().audio.transcriptions.create(
        model=config.STT_MODEL,
        file=(filename or "question.m4a", audio),
    )
    return result.text.strip()
