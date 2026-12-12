"""Photo envoyée dès l'appui (pendant que la personne parle), associée ensuite à l'audio par request_id.

La photo est préparée tout de suite (décodage, cadrage, image réduite pour le VLM) : au relâchement,
il ne reste que la reconnaissance vocale et le modèle. Si l'audio arrive avant la photo, la question
l'attend (WAIT_S max). Tout reste en mémoire et expire au bout de TTL_S ; rien n'est écrit sur disque.
"""
import threading
import time
from dataclasses import dataclass, field

import numpy as np

from app import config
from app.frame import FrameCheck, check_frame, decode_image, resize_for_vlm

TTL_S = 60
WAIT_S = 10


@dataclass
class PreparedFrame:
    img: np.ndarray
    raw_kb: int
    camera_source: str
    check: FrameCheck
    vlm_jpeg: bytes | None  # image réduite pour le VLM ; None si le cadrage est mauvais (pas d'appel au modèle)
    detections: list[dict] | None = field(default=None)  # YOLOE, rempli après coup (la question ne l'attend pas)


def _ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


def prepare(raw: bytes, camera_source: str, steps: dict[str, int]) -> PreparedFrame | None:
    """Décodage + Frame Agent + réduction pour le VLM. None si l'image est illisible."""
    t = time.perf_counter()
    img = decode_image(raw)
    if img is None:
        return None
    steps["decode"] = _ms(t)
    t = time.perf_counter()
    check = check_frame(img)
    steps["frame"] = _ms(t)
    vlm_jpeg = None
    if check.ok and not config.MOCK_MODE:
        t = time.perf_counter()
        vlm_jpeg = resize_for_vlm(img, config.VLM_IMAGE_SIZE)
        steps["resize"] = _ms(t)
    return PreparedFrame(img=img, raw_kb=len(raw) // 1024, camera_source=camera_source, check=check,
                         vlm_jpeg=vlm_jpeg)


class _Slot:
    def __init__(self):
        self.created = time.monotonic()
        self.ready = threading.Event()
        self.frame: PreparedFrame | None = None


_slots: dict[str, _Slot] = {}
_lock = threading.Lock()


def _slot(request_id: str) -> _Slot:
    """La case de cette requête (créée par la photo ou par l'audio, selon qui arrive en premier)."""
    with _lock:
        now = time.monotonic()
        for key in [k for k, s in _slots.items() if now - s.created > TTL_S]:
            del _slots[key]  # photo jamais réclamée (question abandonnée)
        return _slots.setdefault(request_id, _Slot())


def put(request_id: str, frame: PreparedFrame):
    slot = _slot(request_id)
    slot.frame = frame
    slot.ready.set()


def take(request_id: str, timeout: float = WAIT_S) -> PreparedFrame | None:
    """Rend la photo préparée, en l'attendant si elle n'est pas encore arrivée. None si elle n'arrive pas."""
    slot = _slot(request_id)
    slot.ready.wait(timeout)
    with _lock:
        _slots.pop(request_id, None)
    return slot.frame
