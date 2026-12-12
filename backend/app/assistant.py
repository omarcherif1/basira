"""Pipeline réel de /api/assistant/ask : (audio -> STT) -> VLM -> réponse.

La qualité de l'image a déjà été vérifiée par le Frame Agent dans main.py.
"""
import logging
import time
import typing
from collections.abc import Callable

import numpy as np
from pydantic import ValidationError

from app import config
from app.frame import make_mosaic, resize_for_vlm
from app.prompts import SCAN_NOTE
from app.schemas import AskResponse, DetectedObject, Feedback, Guide, Hazard, Intent, Language, Money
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
# Phrase de secours : service indisponible, délai dépassé, quota Groq (429) après la nouvelle tentative.
_FALLBACK = {
    "derja": ("صار مشكل توّا، عاود بعد شوية.", "Sar mochkel tawa, 3awed ba3d chwaya."),
    "fr": ("Un problème est survenu, réessaie dans un instant.",) * 2,
    "ar": ("حدث خطأ، أعد المحاولة بعد قليل.", None),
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


def run_ask(vlm_jpeg: bytes, audio: bytes, audio_name: str, question: str | None,
            language: str, camera_source: str, steps: dict[str, int],
            on_sentence: Callable[[str, str], None] | None = None, detections: list[dict] | None = None,
            history: list[dict] | None = None) -> AskResponse:
    """vlm_jpeg : la photo déjà réduite pour le VLM (prefetch.prepare).
    on_sentence : si fourni, chaque phrase de la réponse lui est transmise dès qu'elle est prête.
    detections : positions mesurées par YOLOE ; history : derniers échanges de la session."""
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
            log.error("STT en échec (%s) : %s", type(exc).__name__, exc)
            steps["stt"] = _ms(t)
            spoken, display = _FALLBACK[language]
            return AskResponse(success=False, intent=None, spoken_response=spoken, display_text=display,
                               uncertainty="reconnaissance vocale indisponible", **base)
        steps["stt"] = _ms(t)
        if not transcript:
            spoken, display = _NOT_HEARD[language]
            return AskResponse(success=False, intent=None, spoken_response=spoken, display_text=display,
                               uncertainty="audio non compris", **base)

    # 2. Modèle vision-langage (image déjà réduite à 1024 px)
    t = time.perf_counter()
    try:
        answer = ask_vlm(vlm_jpeg, transcript, language, on_sentence=on_sentence, detections=detections,
                         history=history)
    except Exception as exc:
        log.error("VLM en échec (%s) : %s", type(exc).__name__, exc)
        steps["vlm"] = _ms(t)
        spoken, display = _FALLBACK[language]
        return AskResponse(success=False, intent=None, transcript=transcript,
                           spoken_response=spoken, display_text=display, **base)
    steps["vlm"] = _ms(t)

    # 3. Sortie du modèle -> contrat d'API (on ignore les éléments mal formés)
    objects = [o for o in (_valid(DetectedObject, d) for d in answer.get("objects") or []) if o]
    hazard = _valid(Hazard, answer.get("hazard"))
    guide = _valid(Guide, answer.get("guide"))
    money = _valid(Money, answer.get("money"))
    if money:
        # Le total est recalculé ici : on ne fait pas confiance à l'addition du modèle.
        money.total = sum(money.notes)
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
        guide=guide,
        money=money,
        **base,
    )


def run_scan(imgs: list[np.ndarray], question: str, target: str, name: str,
             language: str, camera_source: str, steps: dict[str, int]) -> AskResponse:
    """Tour de la salle : détecteur sur toutes les vues, puis UN appel VLM sur une mosaïque de 4 vues."""
    base = dict(language=language, camera_source=camera_source, latency_steps=steps)

    # 1. Détecteur local sur chaque vue : où la cible a-t-elle été vue ?
    t = time.perf_counter()
    best = [0.0] * len(imgs)  # meilleure confiance de la cible par vue
    try:
        from app import detector
        from app.guide import OBSTACLES
        # Même liste que /api/guide/tick : le détecteur garde son vocabulaire en cache pour la suite.
        labels = [target] + [label for label in OBSTACLES if label != target]
        for i, img in enumerate(imgs):
            hits = [d["confidence"] for d in detector.detect(img, labels, steps) if d["label"] == target]
            best[i] = max(hits, default=0.0)
    except ImportError:
        log.warning("Détecteur absent : tour de la salle analysé par le VLM seul")
    steps["detect"] = _ms(t)
    seen = sum(1 for c in best if c > 0)

    # 2. Mosaïque : la meilleure vue de la cible d'abord, puis des vues réparties sur le tour.
    chosen = [max(range(len(imgs)), key=lambda i: best[i])] if seen else []
    for i in range(len(imgs)):
        if len(chosen) == 4:
            break
        evenly = round(i * len(imgs) / 4) % len(imgs)
        if evenly not in chosen:
            chosen.append(evenly)
    for i in range(len(imgs)):  # compléter si les vues réparties se recoupent
        if len(chosen) < 4 and i not in chosen:
            chosen.append(i)
    mosaic = make_mosaic([imgs[i] for i in sorted(chosen)])

    # 3. VLM : résumé du lieu, panneaux lus, cible présente ou non.
    t = time.perf_counter()
    note = SCAN_NOTE.format(target=target, seen=seen, total=len(imgs))
    try:
        answer = ask_vlm(resize_for_vlm(mosaic, config.VLM_IMAGE_SIZE), question, language, scan_note=note)
    except Exception as exc:
        log.error("VLM en échec (tour, %s) : %s", type(exc).__name__, exc)
        steps["vlm"] = _ms(t)
        spoken, display = _FALLBACK[language]
        return AskResponse(success=False, intent=None, transcript=question,
                           spoken_response=spoken, display_text=display, **base)
    steps["vlm"] = _ms(t)

    lang = answer.get("language") if answer.get("language") in _LANGUAGES else language
    base["language"] = lang
    # On garde la cible d'origine (celle que la boucle de guidage cherchera) si le détecteur
    # ou le VLM l'a trouvée ; sinon pas de guidage.
    found = seen > 0 or answer.get("guide") is not None
    return AskResponse(
        intent="place",
        transcript=question,
        uncertainty=answer.get("uncertainty") or None,
        spoken_response=answer["spoken"],
        display_text=answer.get("display") or None,
        guide=Guide(target=target, name=name) if found else None,
        **base,
    )
