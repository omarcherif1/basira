"""Pipeline réel de /api/assistant/ask : (audio -> STT) -> VLM -> réponse.

La qualité de l'image a déjà été vérifiée par le Frame Agent dans main.py.
"""
import logging
import re
import time
import typing
from collections.abc import Callable

import numpy as np
from pydantic import ValidationError

from app import config
from app.clients import QuotaBusy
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
# Phrase de secours : service indisponible, délai dépassé, réponse illisible.
_FALLBACK = {
    "derja": ("صار مشكل توّا، عاود بعد شوية.", "Sar mochkel tawa, 3awed ba3d chwaya."),
    "fr": ("Un problème est survenu, réessaie dans un instant.",) * 2,
    "ar": ("حدث خطأ، أعد المحاولة بعد قليل.", None),
}
# Quota Groq atteint (429) ou modèle déjà occupé par une autre question : réponse immédiate.
_BUSY = {
    "derja": ("استنى شوية وعاود.", "Stanna chwaya w 3awed."),
    "fr": ("Attends un peu et réessaie.",) * 2,
    "ar": ("انتظر قليلا ثم أعد المحاولة.", None),
}


def _failure(exc: Exception, what: str, language: str) -> tuple[str, str | None, str]:
    """(spoken, display, uncertainty) après l'échec d'un appel à Groq ; journalise sans aucun contenu."""
    if isinstance(exc, QuotaBusy):
        log.warning("%s : %s", what, exc)
        return *_BUSY[language], "quota atteint ou modèle occupé"
    log.error("%s en échec (%s) : %s", what, type(exc).__name__, exc)
    return *_FALLBACK[language], f"{what} indisponible"

# « عاود » sans réponse précédente dans la session.
_NOTHING_TO_REPEAT = {
    "derja": ("ما عندي حتى جواب نعاودو. اسألني.", "Ma 3andi 7atta jweb n3awdou. Es2alni."),
    "fr": ("Je n'ai encore rien dit à répéter. Pose-moi une question.",) * 2,
    "ar": ("لا توجد إجابة سابقة لأكررها. اسألني.", None),
}
# Intention du routeur -> champ intent de la réponse.
_TASK_INTENTS = {"money": "money", "read": "read_text", "describe": "place"}

_INTENTS = typing.get_args(Intent)
_LANGUAGES = typing.get_args(Language)


_LATIN = re.compile(r"[A-Za-zÀ-ÿ]")
# Suite de mots latins (« Salle de formation n° 3 ») : gardée ou retirée d'un bloc.
# Le « و » qui la précède (« خروج و SORTIE ») part avec elle.
_LATIN_WORD = re.compile(r"(?:(?<=\s)و\s+)?[«\"']?[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9'’\-.°]*(?:\s+[A-Za-zÀ-ÿ0-9'’\-.°]+)*[»\"']?")
_ARABIC = re.compile(r"[\u0600-\u06FF]")


# Mots après lesquels un mot latin EST le texte lu (« مكتوب عليها SORTIE ») : on le garde.
_READ_MARKERS = ("عليها", "عليه", "مكتوب", "كلمة", "اسمها", "اسمه", ":", "«", '"')


def arabic_letters_only(text: str, language: str) -> str:
    """Filet de sécurité de la règle du prompt : en derja et en arabe, la voix arabe lit mal les lettres
    latines. Un mot latin qui double sa traduction (« خروج SORTIE ») est retiré de la phrase lue ; celui
    qui est le seul texte lu (« مكتوب عليها SORTIE ») est gardé. display_text n'est jamais modifié."""
    if language == "fr" or not _LATIN.search(text):
        return text

    def drop(match: re.Match) -> str:
        before = text[:match.start()].rstrip()
        return match.group() if before.endswith(_READ_MARKERS) or not before else " "

    cleaned = _LATIN_WORD.sub(drop, text)
    if cleaned == text:
        return text
    cleaned = re.sub(r"\s+([،,.!?؟…:])", r"\1", cleaned)
    cleaned = re.sub(r"([،,.!?؟…:])(?:\s*[،,.!?؟…:])+", r"\1", cleaned)  # « التطبيق. . » -> « التطبيق. »
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if not _ARABIC.search(cleaned):
        return text
    log.warning("Mot latin en double retiré de la réponse parlée (règle du prompt non suivie)")
    return cleaned


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


def _valid(model, data):
    """Construit un objet Pydantic à partir de la sortie du modèle, ou None si elle est invalide."""
    try:
        return model.model_validate(data) if isinstance(data, dict) else None
    except ValidationError:
        log.warning("Sortie VLM ignorée (%s) : %r", model.__name__, data)
        return None


def listen(audio: bytes, audio_name: str, question: str | None, language: str, camera_source: str,
           steps: dict[str, int]) -> str | None | AskResponse:
    """La question en texte : `question` si fournie, sinon la transcription de l'audio (None si ni l'un ni
    l'autre : description). Rend une AskResponse (« répète » ou phrase de secours) si l'audio échoue."""
    if question or not audio:
        return question
    base = dict(language=language, camera_source=camera_source, latency_steps=steps)
    t = time.perf_counter()
    try:
        if not config.STT_API_KEY:
            raise RuntimeError("STT_API_KEY absente de backend/.env")
        transcript = transcribe(audio, audio_name)
    except Exception as exc:
        steps["stt"] = _ms(t)
        spoken, display, why = _failure(exc, "STT", language)
        return AskResponse(success=False, intent=None, spoken_response=spoken, display_text=display,
                           uncertainty=why, **base)
    steps["stt"] = _ms(t)
    if not transcript:
        spoken, display = _NOT_HEARD[language]
        return AskResponse(success=False, intent=None, spoken_response=spoken, display_text=display,
                           uncertainty="audio non compris", **base)
    return transcript


def repeat_last(last: dict | None, transcript: str, language: str, camera_source: str,
                steps: dict[str, int]) -> AskResponse:
    """« عاود » / « répète » : relit la dernière réponse de la session, sans appel au modèle."""
    if not last:
        spoken, display = _NOTHING_TO_REPEAT[language]
        return AskResponse(intent="question", language=language, camera_source=camera_source, transcript=transcript,
                           spoken_response=spoken, display_text=display, latency_steps=steps)
    return AskResponse(intent="question", language=last.get("language") or language, camera_source=camera_source,
                       transcript=transcript, spoken_response=last["answer"], display_text=last.get("display"),
                       latency_steps=steps)


def run_ask(vlm_jpeg: bytes, audio: bytes, audio_name: str, question: str | None,
            language: str, camera_source: str, steps: dict[str, int],
            on_sentence: Callable[[str, str], None] | None = None, detections: list[dict] | None = None,
            history: list[dict] | None = None, task: str | None = None) -> AskResponse:
    """vlm_jpeg : la photo déjà réduite pour le VLM (prefetch.prepare).
    on_sentence : si fourni, chaque phrase de la réponse lui est transmise dès qu'elle est prête.
    detections : positions mesurées par YOLOE ; history : derniers échanges de la session.
    task : intention du routeur (« money », « read », « describe ») -> prompt spécialisé."""
    base = dict(language=language, camera_source=camera_source, latency_steps=steps)

    # 1. Reconnaissance vocale, seulement si audio et pas de question texte
    transcript = listen(audio, audio_name, question, language, camera_source, steps)
    if isinstance(transcript, AskResponse):
        return transcript

    # 2. Modèle vision-langage (image déjà réduite à 1024 px)
    t = time.perf_counter()
    try:
        speak = (lambda text, lang: on_sentence(arabic_letters_only(text, lang), lang)) if on_sentence else None
        answer = ask_vlm(vlm_jpeg, transcript, language, on_sentence=speak, detections=detections,
                         history=history, task=task, steps=steps)
    except Exception as exc:
        steps["vlm"] = _ms(t)
        spoken, display, why = _failure(exc, "VLM", language)
        return AskResponse(success=False, intent=None, transcript=transcript, uncertainty=why,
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
    intent = _TASK_INTENTS.get(task, intent)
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
        spoken_response=arabic_letters_only(answer["spoken"], lang),
        display_text=answer.get("display") or None,
        guide=guide,
        money=money,
        place_type=str(answer.get("place_type") or "").strip()[:60] or None,
        sensitive=bool(answer.get("sensitive")),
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
        answer = ask_vlm(resize_for_vlm(mosaic, config.VLM_IMAGE_SIZE), question, language, scan_note=note,
                         steps=steps)
    except Exception as exc:
        steps["vlm"] = _ms(t)
        spoken, display, why = _failure(exc, "VLM (tour)", language)
        return AskResponse(success=False, intent=None, transcript=question, uncertainty=why,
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
