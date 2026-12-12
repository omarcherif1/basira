"""Backend Basira — lancer depuis backend/ :

    .venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""
import logging
import time

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.mock import mock_ask
from app.schemas import AskResponse, CameraSource, ContextTickResponse, Language

VERSION = "0.1.0"
MAX_IMAGE_BYTES = 10 * 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("basira")

app = FastAPI(title="Basira API", version=VERSION)

# Prototype : le mobile (Expo Go) et les outils de test appellent depuis n'importe quelle origine.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

if config.MOCK_MODE:
    log.warning("MODE MAQUETTE : aucune VLM_API_KEY dans backend/.env, réponses factices.")


async def read_image(image: UploadFile) -> bytes:
    """Lit l'image en mémoire (jamais écrite sur disque) et vérifie que c'est un JPEG ou un PNG."""
    data = await image.read()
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
async def assistant_ask(
    image: UploadFile = File(..., description="Photo JPEG ou PNG"),
    audio: UploadFile | None = File(None, description="Question vocale (m4a, wav…)"),
    question: str | None = Form(None, description="Question texte, si pas d'audio"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    start = time.perf_counter()
    await read_image(image)
    has_audio = audio is not None and bool(await audio.read())

    if not config.MOCK_MODE:
        raise HTTPException(501, "Pipeline réel pas encore branché : retirez VLM_API_KEY de backend/.env pour le mode maquette.")

    response = mock_ask(question, has_audio, language, camera_source)
    response.latency_ms = round((time.perf_counter() - start) * 1000)
    log.info("ask intent=%s lang=%s source=%s frame_ok=%s %dms (maquette)",
             response.intent, language, camera_source, response.frame_ok, response.latency_ms)
    return response


@app.post("/api/context/tick", response_model=ContextTickResponse)
async def context_tick(
    image: UploadFile = File(..., description="Image de la boucle de contexte (toutes les 1 à 2 s)"),
    language: Language = Form("derja"),
    camera_source: CameraSource = Form("phone"),
):
    """Context Agent (P1) — squelette : renvoie toujours event='none' pour l'instant."""
    start = time.perf_counter()
    await read_image(image)
    return ContextTickResponse(
        language=language,
        camera_source=camera_source,
        latency_ms=round((time.perf_counter() - start) * 1000),
    )
