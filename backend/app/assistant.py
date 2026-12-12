"""Pipeline réel de /api/assistant/ask : (audio -> STT) -> VLM -> réponse.

La qualité de l'image a déjà été vérifiée par le Frame Agent dans main.py.
"""
import logging
import time
import typing

import numpy as np
from pydantic import ValidationError

from app import config
from app.frame import resize_for_vlm
from app.schemas import AskResponse, DetectedObject, Feedback, Hazard, Intent, Language
from app.spatial import feedback_for
from app.stt import transcribe
from app.vlm import ask_vlm

log = logging.getLogger("basira")

# (spoken_response, display_text) par langue
_NOT_HEARD = {
    "derja": ("ما سمعتكش مليح، عاود.", "Ma sma3tekch mli7, 3awed."),
    "fr": ("Je ne t'ai pas bien entendu, répète.",) * 2,
    "ar": ("لم أسمعك جيدا، أعد من فضلك.", None),
}
_VLM_ERROR = {
    "derja": ("ما نجّمتش نشوف توّا، عاود بعد شوية.", "Ma najjamtech nchouf tawa, 3awed ba3d chwaya."),
    "fr": ("Je n'arrive pas à analyser pour l'instant, réessaie dans un moment.",) * 2,
    "ar": ("لم أتمكن من التحليل الآن، حاول بعد قليل.", None),
}

_INTENTS = typing.get_args(Intent)
_LANGUAGES = typing.get_args(Language)


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


def _valid(model, data):
    """Construit un objet Pydantic à partir de la sortie du modèle, ou None si elle est invalide."""
    try:
        return model.model_validate(data) if isinstance(data, dict) else None
    except ValidationError:
        log.warning("Sortie VLM ignorée (%s) : %r", model.__name__, data)
        return None


def run_ask(img: np.ndarray, audio: bytes, audio_name: str, question: str | None,
            language: str, camera_source: str, steps: dict[str, int]) -> AskResponse:
    base = dict(language=language, camera_source=camera_source, latency_steps=steps)

    # 1. Reconnaissance vocale, seulement si audio et pas de question texte
    transcript = question
    if not transcript and audio:
        t = time.perf_counter()
        try:
            if not config.STT_API_KEY:
                raise RuntimeError("STT_API_KEY absente de backend/.env")
            transcript = transcribe(audio, audio_name)
        except Exception as exc:
            log.error("STT en échec : %s", exc)
            transcript = ""
        steps["stt"] = _ms(t)
        if not transcript:
            spoken, display = _NOT_HEARD[language]
            return AskResponse(success=False, intent=None, spoken_response=spoken, display_text=display,
                               uncertainty="audio non compris", **base)

    # 2. Modèle vision-langage (image réduite à 1024 px)
    t = time.perf_counter()
    try:
        answer = ask_vlm(resize_for_vlm(img, config.VLM_IMAGE_SIZE), transcript, language)
    except Exception as exc:
        log.error("VLM en échec : %s", exc)
        steps["vlm"] = _ms(t)
        spoken, display = _VLM_ERROR[language]
        return AskResponse(success=False, intent=None, transcript=transcript,
                           spoken_response=spoken, display_text=display, **base)
    steps["vlm"] = _ms(t)

    # 3. Sortie du modèle -> contrat d'API (on ignore les éléments mal formés)
    objects = [o for o in (_valid(DetectedObject, d) for d in answer.get("objects") or []) if o]
    hazard = _valid(Hazard, answer.get("hazard"))
    main = hazard or (objects[0] if objects else None)
    lang = answer.get("language") if answer.get("language") in _LANGUAGES else language
    intent = answer.get("intent") if answer.get("intent") in _INTENTS else "question"
    if answer.get("sensitive"):
        log.info("Information sensible signalée par le VLM (contenu non journalisé)")

    base["language"] = lang
    return AskResponse(
        intent=intent,
        transcript=transcript,
        objects=objects,
        hazard=hazard,
        feedback=feedback_for(main.clock_position, main.proximity) if main else Feedback(),
        uncertainty=answer.get("uncertainty") or None,
        spoken_response=answer["spoken"],
        display_text=answer.get("display") or None,
        **base,
    )
