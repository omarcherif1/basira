"""Backend Basira — lancer depuis backend/ :

    .venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""
import logging
import time

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import UploadFile as ReceivedFile  # classe réellement reçue

from app import config
from app.assistant import run_ask
from app.frame import check_frame, decode_image, frame_hint
from app.mock import mock_ask
from app.schemas import AskResponse, CameraSource, ContextTickResponse, Language

VERSION = "0.2.0"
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

# Les endpoints sont synchrones (def) : FastAPI les exécute dans un thread,
# donc les appels réseau bloquants (VLM, STT) ne gèlent pas le serveur.


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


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
    img = decode_image(read_image(image))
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

    response.latency_steps = steps
    response.latency_ms = _ms(start)
    log.info("ask intent=%s lang=%s source=%s frame=%s(blur=%.0f lum=%.0f) steps=%s total=%dms%s",
             response.intent, response.language, camera_source, check.problem or "ok", check.blur_score,
             check.brightness, steps, response.latency_ms, " (maquette)" if config.MOCK_MODE else "")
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
