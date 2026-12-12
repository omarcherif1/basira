"""Détecteur local à vocabulaire ouvert (YOLOE-26) : trouve n'importe quelle chose par son nom anglais.

Tourne sur le PC (carte graphique NVIDIA si présente, sinon processeur) : gratuit, illimité,
et les images ne quittent pas la machine. Le modèle (~30 Mo) est téléchargé au premier appel.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

log = logging.getLogger("basira")

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "yoloe-26s-seg.pt"
MIN_CONFIDENCE = 0.2  # les détecteurs à vocabulaire ouvert donnent des scores plus bas que YOLO classique

_model = None
_classes: list[str] = []
_lock = threading.Lock()  # le modèle et sa liste de classes sont partagés entre les requêtes
# Toujours le même thread pour le GPU : sur un nouveau thread, la 1re opération CUDA recrée ses
# ressources (cuDNN/cuBLAS), plusieurs centaines de ms. Mesuré : 136 ms ici contre > 500 ms sinon.
_gpu_thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="yoloe")


def _load():
    global _model
    if _model is None:
        import torch
        from ultralytics import YOLOE

        MODEL_PATH.parent.mkdir(exist_ok=True)
        t = time.perf_counter()
        _model = YOLOE(str(MODEL_PATH))
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _model.to(device)
        log.info("Détecteur YOLOE chargé sur %s en %.1f s", device, time.perf_counter() - t)
    return _model


def detect(img: np.ndarray, labels: list[str], steps: dict[str, int] | None = None) -> list[dict]:
    """Cherche `labels` (noms anglais) dans l'image.

    Renvoie une liste de {label, confidence, x, size} : x = centre horizontal (0 = gauche, 1 = droite),
    size = plus grande dimension de la boîte rapportée à l'image (0 à 1).
    """
    return _gpu_thread.submit(_detect, img, labels, steps).result()


def _detect(img: np.ndarray, labels: list[str], steps: dict[str, int] | None) -> list[dict]:
    global _classes
    with _lock:
        model = _load()
        if labels != _classes:
            t = time.perf_counter()
            model.set_classes(labels)  # embeddings texte : ~2 s, seulement quand la cible change
            _classes = list(labels)
            if steps is not None:
                steps["yolo_vocab"] = steps.get("yolo_vocab", 0) + round((time.perf_counter() - t) * 1000)
        t = time.perf_counter()
        result = model.predict(img, conf=MIN_CONFIDENCE, verbose=False, retina_masks=False)[0]
        if steps is not None:
            steps["yolo"] = steps.get("yolo", 0) + round((time.perf_counter() - t) * 1000)

    h, w = img.shape[:2]
    detections = []
    for (x1, y1, x2, y2), conf, cls in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(),
                                          result.boxes.cls.tolist()):
        detections.append({
            "label": labels[int(cls)],
            "confidence": float(conf),
            "x": (x1 + x2) / 2 / w,
            "size": max((x2 - x1) / w, (y2 - y1) / h),
        })
    return detections
