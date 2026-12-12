"""Backend Basira — lancer depuis backend/ :

    .venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""
import json
import logging
import re
import threading
import time

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import UploadFile as ReceivedFile  # classe réellement reçue

from app import config
from app.assistant import run_ask, run_scan
from app.frame import check_frame, decode_image, frame_hint
from app.mock import mock_ask
from app.guide import OBSTACLES, guide_step
from app.schemas import AskResponse, CameraSource, ContextTickResponse, GuideTickResponse, Language

VERSION = "0.3.0"
MAX_IMAGE_BYTES = 10 * 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("basira")

app = FastAPI(title="Basira API", version=VERSION)

# Prototype : le mobile (Expo Go) et les outils de test appellent depuis n'importe quelle origine.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

if config.MOCK_MODE:
    log.warning("MODE MAQUETTE : aucune VLM_API_KEY dans backend/.env, réponses factices.")
else:
    log.info("Mode réel : VLM=%s, STT=%s", config.VLM_MODEL, config.STT_MODEL if config.STT_API_KEY else "non configurée")



def _warm_up_detector():
    """Charge le détecteur au démarrage (sinon la 1re image du guidage attendrait ~5 s)."""
    try:
        from app import detector
        detector.detect(np.zeros((64, 64, 3), dtype=np.uint8), ["door"])
    except Exception as exc:  # ultralytics absent : seul le guidage est indisponible
        log.warning("Détecteur indisponible, guidage désactivé : %s", exc)


threading.Thread(target=_warm_up_detector, daemon=True).start()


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

    Les clés de `steps` sont en ms : decode, frame, stt, vlm, yolo, yolo_vocab, detect.
    """
    record = {"route": route, "ts": round(time.time(), 3), "total_ms": total_ms, **steps, **info}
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


@app.post("/api/assistant/ask", response_model=AskResponse)
def assistant_ask(
    image: UploadFile = File(..., description="Photo JPEG ou PNG"),
    # `str` accepté : la page /docs envoie « audio= » (chaîne vide) quand aucun fichier n'est choisi.
    audio: UploadFile | str | None = File(None, description="Question vocale (m4a, wav…)"),
    question: str | None = Form(None, description="Question texte, si pas d'audio"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    start = time.perf_counter()
    steps: dict[str, int] = {}

    t = time.perf_counter()
    raw = read_image(image)
    img = decode_image(raw)
    if img is None:
        raise HTTPException(422, "Image illisible.")
    if not isinstance(audio, ReceivedFile):
        audio = None  # champ absent ou vide = pas d'audio
    audio_bytes = audio.file.read() if audio else b""
    steps["decode"] = _ms(t)

    # Frame Agent : image floue ou mal exposée -> consigne de cadrage, sans appeler le modèle.
    t = time.perf_counter()
    check = check_frame(img)
    steps["frame"] = _ms(t)

    if not check.ok:
        spoken, display = frame_hint(check.problem, language)
        response = AskResponse(intent=None, language=language, camera_source=camera_source, transcript=question,
                               frame_ok=False, frame_hint=spoken, spoken_response=spoken, display_text=display)
    elif config.MOCK_MODE:
        response = mock_ask(question, bool(audio_bytes), language, camera_source)
    else:
        response = run_ask(img, audio_bytes, audio.filename if audio else "", question, language, camera_source, steps)

    if response.guide:
        # Prépare le vocabulaire du détecteur pendant que la personne fait le tour de la salle.
        labels = [response.guide.target] + [label for label in OBSTACLES if label != response.guide.target]
        threading.Thread(target=_prepare_detector, args=(labels,), daemon=True).start()
    response.latency_steps = steps
    response.latency_ms = _ms(start)
    log_perf("ask", steps, response.latency_ms, intent=response.intent, lang=response.language, source=camera_source,
             frame=check.problem or "ok", blur=round(check.blur_score), lum=round(check.brightness),
             img_kb=len(raw) // 1024, img_px=f"{img.shape[1]}x{img.shape[0]}", audio_kb=len(audio_bytes) // 1024,
             guide=bool(response.guide), mock=config.MOCK_MODE)
    return response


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
    """Context Agent (P1) — squelette : renvoie toujours event='none' pour l'instant."""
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
