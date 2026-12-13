"""Backend Basira — lancer depuis backend/ :

    .venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""
import json
import logging
import queue
import re
import threading
import time
from collections.abc import Callable

import numpy as np
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from starlette.datastructures import UploadFile as ReceivedFile  # classe réellement reçue

from app import clients, config, db, history, money, prefetch, router, stt
from app.assistant import listen, repeat_last, run_ask, run_scan
from app.frame import decode_image, frame_hint
from app.mock import mock_ask
from app.guide import OBSTACLES, guide_step
from app.schemas import AskResponse, CameraSource, ContextTickResponse, GuideTickResponse, Language, VoiceSpeed

VERSION = "0.7.0"
MAX_IMAGE_BYTES = 10 * 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("basira")

app = FastAPI(title="Basira API", version=VERSION)

# Prototype : le mobile (Expo Go) et les outils de test appellent depuis n'importe quelle origine.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

if config.MOCK_MODE:
    log.warning("MODE MAQUETTE : aucune VLM_API_KEY dans backend/.env, réponses factices.")
else:
    log.info("Mode réel : VLM principal=%s, puis %s, secours VLM=%s, STT=%s",
             config.CLAUDE_VLM_MODEL if config.ANTHROPIC_API_KEY else config.VLM_MODEL,
             config.VLM_MODEL if config.ANTHROPIC_API_KEY else "-",
             config.BACKUP_VLM_MODEL if config.GEMINI_API_KEY else "aucun",
             config.STT_MODEL if config.STT_API_KEY else "non configurée")



def _warm_up_detector():
    """Charge le détecteur et le vocabulaire des questions au démarrage (sinon la 1re photo attendrait ~5 s)."""
    try:
        from app import detector
        # Une image paysage et une portrait : la 1re image de chaque forme coûte ~1 s (réglage du GPU).
        for shape in ((720, 1280, 3), (1280, 720, 3)):
            detector.detect(np.zeros(shape, dtype=np.uint8), prefetch.SCENE_LABELS)
    except Exception as exc:  # ultralytics absent : seul le guidage est indisponible
        log.warning("Détecteur indisponible, guidage désactivé : %s", exc)


def _load_money_agent():
    try:
        money.load()
    except Exception as exc:  # fichiers absents : les questions d'argent passent au prompt dinars de Groq
        log.warning("Money Agent indisponible, secours Groq pour les billets : %s", exc)


def _warm_up():
    # L'un après l'autre : deux imports d'ultralytics en parallèle se bloquent (verrou d'import de torchvision).
    _warm_up_detector()
    _load_money_agent()


threading.Thread(target=_warm_up, daemon=True).start()


def _prepare_detector(labels: list[str]):
    try:
        from app import detector
        detector.detect(np.zeros((64, 64, 3), dtype=np.uint8), labels)
    except Exception as exc:
        log.warning("Préparation du détecteur impossible : %s", exc)

# Les endpoints sont synchrones (def) : FastAPI les exécute dans un thread,
# donc les appels réseau bloquants (VLM, STT) ne gèlent pas le serveur.


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


def log_perf(route: str, steps: dict[str, int], total_ms: int, **info):
    """Une ligne de mesure par requête, structurée (JSON), sans aucun contenu (ni image, ni texte).

    Les clés de `steps` sont en ms : decode, frame, stt, vlm, vlm_queue, yolo, yolo_vocab, detect.
    groq_*_1min : appels Groq (vlm, stt), refus 429 et tokens du VLM sur les 60 dernières secondes,
    pour vérifier qu'on reste sous le quota gratuit (7 000 tokens/min).
    """
    record = {"route": route, "ts": round(time.time(), 3), "total_ms": total_ms, **steps, **info,
              **clients.last_minute()}
    log.info("perf %s", json.dumps(record, ensure_ascii=False))


def read_image(image: UploadFile) -> bytes:
    """Lit l'image en mémoire (jamais écrite sur disque) et vérifie que c'est un JPEG ou un PNG."""
    data = image.file.read()
    if not data:
        raise HTTPException(422, "Image vide.")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image trop lourde (10 Mo max).")
    if not (data.startswith(b"\xff\xd8") or data.startswith(b"\x89PNG")):
        raise HTTPException(422, "L'image doit être un JPEG ou un PNG.")
    return data


@app.get("/api/health")
def health():
    return {"status": "ok", "version": VERSION, "mock_mode": config.MOCK_MODE}


def _require_user(authorization: str | None) -> dict:
    user = db.user_from_authorization(authorization)
    if user is None:
        raise HTTPException(401, "Jeton absent ou inconnu.")
    return user


@app.post("/api/auth/register")
def auth_register(
    name: str = Form(..., description="Prénom dit à la création du compte"),
    language: Language = Form("derja"),
    voice_speed: VoiceSpeed = Form("normal"),
):
    """Crée un compte et renvoie son jeton secret, une seule fois (l'appli le garde chiffré).
    Pas de mot de passe : sur le téléphone, l'empreinte ou le code déverrouille le jeton."""
    name = " ".join(name.split())[:40]
    if not name:
        raise HTTPException(422, "Prénom vide.")
    user_id, token = db.create_user(name, language, voice_speed)
    log.info("Compte créé (id=%s)", user_id)  # jamais le prénom ni le jeton dans le journal
    return {"user_id": user_id, "token": token}


@app.get("/api/me")
def me(authorization: str | None = Header(None, description="« Bearer <jeton> »")):
    """Profil à l'ouverture de l'appli : préférences, derniers lieux, objets personnels, phrase d'accueil."""
    return db.profile(_require_user(authorization))


@app.patch("/api/me")
def me_update(
    language: Language | None = Form(None),
    voice_speed: VoiceSpeed | None = Form(None),
    authorization: str | None = Header(None, description="« Bearer <jeton> »"),
):
    user = _require_user(authorization)
    db.update_prefs(user["id"], language, voice_speed)
    return db.profile(_require_user(authorization))


@app.delete("/api/me")
def me_delete(authorization: str | None = Header(None, description="« Bearer <jeton> »")):
    """Supprime le compte et tout ce qui est mémorisé (lieux, objets)."""
    db.delete_user(_require_user(authorization)["id"])
    return {"deleted": True}


MAX_AUDIO_BYTES = 5 * 1024 * 1024


@app.post("/api/transcribe")
def transcribe_only(audio: UploadFile = File(..., description="Enregistrement court (m4a, wav…), ex. le prénom")):
    """Audio -> texte, sans photo ni modèle vision (création du compte : dire son prénom).

    Réponse : {"text": "..."} ; "" si l'audio est vide, trop court ou non compris (l'appli fait répéter),
    et 503 si la reconnaissance vocale est indisponible. Rien n'est stocké ni journalisé (ni audio, ni texte).
    """
    start = time.perf_counter()
    data = audio.file.read()
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio trop lourd (5 Mo max).")
    if config.MOCK_MODE:
        text = "Amine"
    else:
        try:
            # Sans la liste de mots tunisiens : un prénom n'en fait pas partie (et elle fait halluciner « a9ra »).
            text = stt.transcribe(data, audio.filename or "prenom.m4a", prompt=None)
        except Exception as exc:
            log.warning("Transcription seule en échec (%s)", type(exc).__name__)
            raise HTTPException(503, "Reconnaissance vocale indisponible.")
    log_perf("transcribe", {}, _ms(start), audio_kb=len(data) // 1024, heard=bool(text))
    return {"text": text}


REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")


@app.post("/api/assistant/frame")
def assistant_frame(
    image: UploadFile = File(..., description="Photo JPEG ou PNG, prise dès l'appui sur le bouton"),
    request_id: str = Form(..., description="Identifiant choisi par l'appli, renvoyé ensuite avec l'audio"),
    camera_source: CameraSource = Form("phone"),
):
    """Photo envoyée pendant que la personne parle : préparée tout de suite, gardée en mémoire (60 s max)
    jusqu'à ce que /api/assistant/ask(/stream) la réclame avec le même request_id."""
    start = time.perf_counter()
    if not REQUEST_ID.fullmatch(request_id):
        raise HTTPException(422, "request_id invalide (8 à 64 caractères : lettres, chiffres, - ou _).")
    steps: dict[str, int] = {}
    raw = read_image(image)
    frame = prefetch.prepare(raw, camera_source, steps)
    if frame is None:
        raise HTTPException(422, "Image illisible.")
    prefetch.put(request_id, frame)
    ready_ms = _ms(start)

    # YOLOE après coup (positions pour le VLM) : la photo est déjà disponible pour la question.
    prefetch.detect_scene(frame, steps)
    log_perf("frame", steps, _ms(start), ready_ms=ready_ms, source=camera_source, img_kb=frame.raw_kb,
             img_px=f"{frame.img.shape[1]}x{frame.img.shape[0]}", frame_check=frame.check.problem or "ok",
             detections=len(frame.detections or []))
    return {"request_id": request_id, "frame_ok": frame.check.ok, "latency_ms": ready_ms}


class AskInput:
    """Entrées de /ask lues en mémoire avant toute réponse (pour pouvoir renvoyer un 422).

    La photo vient soit du champ `image` (comme avant), soit de /api/assistant/frame via `request_id`.
    """

    def __init__(self, image, audio, question: str | None, language: str, camera_source: str,
                 request_id: str | None, session_id: str | None, authorization: str | None = None):
        self.start = time.perf_counter()
        # Compte facultatif : sans jeton (ou jeton inconnu), l'assistant répond quand même, sans mémoire.
        self.user = _user_or_none(authorization)
        self.steps: dict[str, int] = {}
        if not isinstance(audio, ReceivedFile):
            audio = None  # champ absent ou vide = pas d'audio
        self.audio = audio.file.read() if audio else b""
        self.audio_name = audio.filename if audio else ""
        self.question, self.language = question, language
        if session_id and not REQUEST_ID.fullmatch(session_id):
            raise HTTPException(422, "session_id invalide (8 à 64 caractères : lettres, chiffres, - ou _).")
        self.session_id = session_id
        self.prefetched = not isinstance(image, ReceivedFile)

        if not self.prefetched:
            frame = prefetch.prepare(read_image(image), camera_source, self.steps)
            if frame is None:
                raise HTTPException(422, "Image illisible.")
        elif request_id and REQUEST_ID.fullmatch(request_id):
            # La photo a pu partir avant l'audio sans être encore arrivée : on l'attend.
            t = time.perf_counter()
            frame = prefetch.take(request_id)
            self.steps["frame_wait"] = _ms(t)
            if frame is None:
                raise HTTPException(422, "Photo introuvable pour ce request_id (jamais reçue ou expirée).")
        else:
            raise HTTPException(422, "Il faut une image, ou le request_id d'une photo envoyée à /api/assistant/frame.")
        self.frame = frame
        self.camera_source = frame.camera_source


def answer_ask(q: AskInput, route: str, on_sentence: Callable[[str, str], None] | None = None) -> AskResponse:
    """Question (audio -> texte), routeur, Frame Agent (déjà fait par prefetch.prepare), puis modèle.
    Partagé par /ask et /ask/stream."""
    check = q.frame.check
    task = None
    if not config.MOCK_MODE:
        # La question d'abord : « عاود » se répond sans photo ni modèle.
        heard = listen(q.audio, q.audio_name, q.question, q.language, q.camera_source, q.steps)
        if isinstance(heard, AskResponse):
            return _finish(q, route, heard, check)
        q.question = heard
        t = time.perf_counter()
        task = router.route(heard)
        q.steps["route"] = _ms(t)
        if task == "repeat":
            return _finish(q, route, repeat_last(history.last(q.session_id), heard, q.language, q.camera_source,
                                                 q.steps), check, task)
    if not check.ok:
        # Image floue ou mal exposée -> consigne de cadrage, sans appeler le modèle.
        spoken, display = frame_hint(check.problem, q.language)
        response = AskResponse(intent=None, language=q.language, camera_source=q.camera_source,
                               transcript=q.question, frame_ok=False, frame_hint=spoken,
                               spoken_response=spoken, display_text=display)
    elif config.MOCK_MODE:
        response = mock_ask(q.question, bool(q.audio), q.language, q.camera_source)
    elif task == "money" and (response := _money_local(q)) is not None:
        pass  # billets reconnus en local : aucun appel Groq
    else:
        # Positions mesurées par YOLOE : déjà calculées pendant que la personne parlait, sinon lancées
        # maintenant. Dans les deux cas, la question attend le détecteur 0,5 s au plus.
        if not q.prefetched:
            threading.Thread(target=prefetch.detect_scene, args=(q.frame, {}), daemon=True).start()
        t = time.perf_counter()
        detections = [] if task == "money" else prefetch.scene_objects(q.frame)  # billets : inutile
        q.steps["detect_wait"] = _ms(t)
        response = run_ask(q.frame.vlm_jpeg, b"", "", q.question, q.language, q.camera_source, q.steps,
                           on_sentence=on_sentence, detections=detections,
                           # Prompts spécialisés : une seule question, sans l'historique.
                           history=None if task else history.get(q.session_id), task=task)
        if task == "money" and not response.success and "money" in q.steps:
            # Secours Groq indisponible (quota…) : on dit ce que le modèle local a vu, c'est-à-dire rien.
            response = money.nothing_seen(q.question, q.language, q.camera_source, q.steps)
    if response.success and check.ok and not config.MOCK_MODE:
        history.add(q.session_id, response.transcript, response.spoken_response, response.display_text,
                    response.language)
    if q.user and response.success and check.ok:
        _remember_place(q.user, response)
    return _finish(q, route, response, check, task)


def _user_or_none(authorization: str | None) -> dict | None:
    try:
        return db.user_from_authorization(authorization)
    except Exception as exc:  # base indisponible : jamais bloquant pour l'assistant
        log.warning("Base de données indisponible (%s) : réponse sans mémoire", type(exc).__name__)
        return None


def _remember_place(user: dict, response: AskResponse):
    """Dernier lieu de l'utilisateur. Jamais si l'image montre une information sensible."""
    if response.sensitive or response.privacy_mode or not response.place_type:
        return
    # La description n'est gardée que si la personne a demandé de décrire le lieu (pas le texte d'une question).
    summary = response.spoken_response if response.intent in ("place", "describe") else None
    try:
        db.save_place(user["id"], response.place_type, summary, response.language)
    except Exception as exc:
        log.warning("Lieu non mémorisé (%s)", type(exc).__name__)


def _money_local(q: AskInput) -> AskResponse | None:
    """Money Agent local (YOLO billets, processeur). None : aucun billet >= 0,4, ou agent indisponible."""
    try:
        return money.answer(q.frame.img, q.question, q.language, q.camera_source, q.steps)
    except Exception as exc:
        log.warning("Money Agent en échec, secours Groq : %s", exc)
        return None


def _finish(q: AskInput, route: str, response: AskResponse, check, task: str | None = None) -> AskResponse:
    """Préparation du guidage, mesures, journal (sans contenu)."""
    if response.guide:
        # Prépare le vocabulaire du détecteur pendant que la personne fait le tour de la salle.
        labels = [response.guide.target] + [label for label in OBSTACLES if label != response.guide.target]
        threading.Thread(target=_prepare_detector, args=(labels,), daemon=True).start()
    response.latency_steps = q.steps
    response.latency_ms = _ms(q.start)
    img = q.frame.img
    log_perf(route, q.steps, response.latency_ms, intent=response.intent, lang=response.language,
             source=q.camera_source, prefetched=q.prefetched, frame_check=check.problem or "ok",
             blur=round(check.blur_score), lum=round(check.brightness), img_kb=q.frame.raw_kb,
             img_px=f"{img.shape[1]}x{img.shape[0]}", audio_kb=len(q.audio) // 1024, guide=bool(response.guide),
             task=task or "general", mock=config.MOCK_MODE)
    return response


_IMAGE_DOC = "Photo JPEG ou PNG (ou rien si request_id)"
_REQUEST_ID_DOC = "Identifiant d'une photo déjà envoyée à /api/assistant/frame (à la place de image)"
_SESSION_ID_DOC = "Identifiant de session (un par lancement de l'appli) : les 3 derniers échanges servent de contexte"
_AUTH_DOC = "Facultatif : « Bearer <jeton> » reçu de /api/auth/register, pour mémoriser le dernier lieu"


@app.post("/api/assistant/ask", response_model=AskResponse)
def assistant_ask(
    # `str` accepté : la page /docs envoie « image= » / « audio= » (chaîne vide) quand aucun fichier n'est choisi.
    image: UploadFile | str | None = File(None, description=_IMAGE_DOC),
    audio: UploadFile | str | None = File(None, description="Question vocale (m4a, wav…)"),
    question: str | None = Form(None, description="Question texte, si pas d'audio"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
    request_id: str | None = Form(None, description=_REQUEST_ID_DOC),
    session_id: str | None = Form(None, description=_SESSION_ID_DOC),
    authorization: str | None = Header(None, description=_AUTH_DOC),
):
    return answer_ask(AskInput(image, audio, question, language, camera_source, request_id, session_id,
                               authorization), "ask")


@app.post("/api/assistant/ask/stream")
def assistant_ask_stream(
    image: UploadFile | str | None = File(None, description=_IMAGE_DOC),
    audio: UploadFile | str | None = File(None, description="Question vocale (m4a, wav…)"),
    question: str | None = Form(None, description="Question texte, si pas d'audio"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
    request_id: str | None = Form(None, description=_REQUEST_ID_DOC),
    session_id: str | None = Form(None, description=_SESSION_ID_DOC),
    authorization: str | None = Header(None, description=_AUTH_DOC),
):
    """Même entrée que /ask, réponse en flux NDJSON (une ligne JSON par événement) :

    - {"type": "sentence", "text": "...", "language": "derja"} : une phrase de spoken_response,
      envoyée dès qu'elle est complète (à lire tout de suite) ;
    - {"type": "final", "response": {...}} : la réponse complète, même contenu que /ask ;
    - {"type": "error"} : échec inattendu côté serveur.
    S'il n'y a eu aucun « sentence » (image floue, audio non compris…), lire final.spoken_response.
    """
    q = AskInput(image, audio, question, language, camera_source, request_id, session_id, authorization)
    events: queue.Queue = queue.Queue()

    def on_sentence(text: str, lang: str):
        q.steps.setdefault("first_sentence", _ms(q.start))
        events.put({"type": "sentence", "text": text, "language": lang})

    def work():
        try:
            response = answer_ask(q, "ask_stream", on_sentence)
            events.put({"type": "final", "response": response.model_dump(mode="json")})
        except Exception as exc:
            log.error("ask/stream en échec : %s", exc)
            events.put({"type": "error"})
        events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


MAX_SCAN_IMAGES = 10


@app.post("/api/guide/scan", response_model=AskResponse)
def guide_scan(
    images: list[UploadFile] = File(..., description="Vues du tour de la salle (une tous les 45°, 10 max)"),
    question: str = Form(..., description="La demande de départ (transcript de /api/assistant/ask)"),
    target: str = Form(..., description="guide.target reçu de /api/assistant/ask"),
    name: str = Form(..., description="guide.name reçu de /api/assistant/ask"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    """Tour de la salle : comprendre le lieu avant de guider. Un seul appel VLM (mosaïque)."""
    start = time.perf_counter()
    steps: dict[str, int] = {}
    target = target.strip().lower()
    if not re.fullmatch(r"[a-z][a-z \-]{0,39}", target):
        raise HTTPException(422, "Cible invalide : un nom anglais simple, ex. 'door'.")
    if not 1 <= len(images) <= MAX_SCAN_IMAGES:
        raise HTTPException(422, f"Entre 1 et {MAX_SCAN_IMAGES} images.")
    t = time.perf_counter()
    imgs = [decode_image(read_image(image)) for image in images]
    if any(img is None for img in imgs):
        raise HTTPException(422, "Image illisible.")
    steps["decode"] = _ms(t)

    if config.MOCK_MODE:
        response = AskResponse(intent="place", language=language, camera_source=camera_source, transcript=question,
                               spoken_response="انت في قاعة. لقيت الباب، توّا نرشدك.",
                               display_text="Enti f 9a3a. L9it el beb, tawa nrachdek.",
                               guide={"target": target, "name": name})
    else:
        response = run_scan(imgs, question, target, name.strip()[:40], language, camera_source, steps)
    response.latency_steps = steps
    response.latency_ms = _ms(start)
    log_perf("scan", steps, response.latency_ms, views=len(imgs), guide=bool(response.guide),
             img_px=f"{imgs[0].shape[1]}x{imgs[0].shape[0]}")
    return response


@app.post("/api/context/tick", response_model=ContextTickResponse)
def context_tick(
    image: UploadFile = File(..., description="Image de la boucle de contexte (toutes les 1 à 2 s)"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    """Context Agent (P1) — squelette : renvoie toujours event='none' pour l'instant.

    Boucle automatique : elle ne doit JAMAIS appeler le modèle vision (quota Groq), seulement le
    détecteur local (YOLOE). Le modèle n'est appelé que sur une question de l'utilisateur.
    Vérifié par tests/test_quota.py.
    """
    start = time.perf_counter()
    read_image(image)
    return ContextTickResponse(language=language, camera_source=camera_source, latency_ms=_ms(start))


@app.post("/api/guide/tick", response_model=GuideTickResponse)
def guide_tick(
    image: UploadFile = File(..., description="Image de la boucle de guidage (environ 1 par seconde)"),
    target: str = Form(..., description="Cible en anglais, reçue dans `guide.target` de /api/assistant/ask"),
    name: str = Form(..., description="Nom de la cible à prononcer, reçu dans `guide.name`"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    """Guidage en temps réel : détecteur local uniquement (pas de VLM, pas de quota)."""
    start = time.perf_counter()
    target = target.strip().lower()
    if not re.fullmatch(r"[a-z][a-z \-]{0,39}", target):
        raise HTTPException(422, "Cible invalide : un nom anglais simple, ex. 'door'.")
    steps: dict[str, int] = {}
    t = time.perf_counter()
    raw = read_image(image)
    img = decode_image(raw)
    if img is None:
        raise HTTPException(422, "Image illisible.")
    steps["decode"] = _ms(t)

    try:
        from app import detector
        labels = [target] + [label for label in OBSTACLES if label != target]
        detections = detector.detect(img, labels, steps)
    except ImportError:
        raise HTTPException(503, "Détecteur non installé sur le serveur (voir requirements.txt).")
    response = guide_step(detections, target, name.strip()[:40], language)
    response.latency_ms = _ms(start)
    log_perf("tick", steps, response.latency_ms, event=response.event, source=camera_source,
             img_kb=len(raw) // 1024, img_px=f"{img.shape[1]}x{img.shape[0]}", detections=len(detections))
    return response
