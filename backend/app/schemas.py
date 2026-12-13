"""Contrat d'API de Basira (cahier des charges, section 6).

Ces schémas sont la référence partagée avec le mobile : toute modification
doit être reportée dans docs/API.md.
"""
from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["derja", "ar", "fr"]
CameraSource = Literal["phone", "glasses"]
VoiceSpeed = Literal["slow", "normal", "fast"]
Proximity = Literal["very_near", "near", "far"]
# Heures d'horloge : 12 = devant, de 9 (gauche) à 3 (droite).
ClockPosition = Literal[9, 10, 11, 12, 1, 2, 3]
Intent = Literal[
    "describe",     # décrire la scène
    "read_text",    # lire un panneau, une étiquette
    "money",        # reconnaître les billets
    "find_object",  # où est mon objet
    "place",        # décrire le lieu
    "hazard",       # y a-t-il un danger devant moi
    "question",     # question ouverte (orchestrateur)
]
ContextEvent = Literal["none", "privacy", "hazard", "place"]


class DetectedObject(BaseModel):
    label: str = Field(description="Classe détectée, ex. 'chair'")
    personal_name: str | None = Field(None, description="Nom donné par l'utilisateur si objet personnel, ex. 'sakchi'")
    clock_position: ClockPosition
    proximity: Proximity
    confidence: float = Field(ge=0, le=1)


class Feedback(BaseModel):
    audio_pan: float = Field(0.0, ge=-1, le=1, description="-1 = gauche, 0 = centre, 1 = droite")
    haptic_intensity: float = Field(0.0, ge=0, le=1, description="0 = pas de vibration, 1 = vibration forte")


class Hazard(BaseModel):
    label: str
    clock_position: ClockPosition
    proximity: Proximity
    confidence: float = Field(ge=0, le=1)


class BasiraResponse(BaseModel):
    """Champs communs à /api/assistant/ask et /api/context/tick."""
    success: bool = True
    language: Language = "derja"
    camera_source: CameraSource = "phone"
    frame_ok: bool = True
    frame_hint: str | None = Field(None, description="Consigne de cadrage à prononcer si frame_ok est false")
    objects: list[DetectedObject] = []
    feedback: Feedback = Feedback()
    hazard: Hazard | None = None
    privacy_mode: bool = False
    uncertainty: str | None = Field(None, description="Raison de l'incertitude, déjà intégrée à spoken_response")
    spoken_response: str | None = Field(
        None, description="Phrase à lire à voix haute (2 phrases max). Derja et arabe : en lettres arabes, pour la voix arabe d'Android."
    )
    display_text: str | None = Field(
        None, description="Texte pour l'écran : arabizi (derja) ou français. Si null, afficher spoken_response."
    )
    latency_ms: int = Field(0, description="Temps total de traitement côté serveur")
    latency_steps: dict[str, int] = Field({}, description="Temps par étape en ms : decode, frame, stt, vlm")


BanknoteValue = Literal[5, 10, 20, 50]


class Money(BaseModel):
    """Billets en dinars reconnus dans l'image (intent = money)."""
    notes: list[BanknoteValue] = Field([], description="Valeur de chaque billet identifié avec certitude, un élément par billet")
    total: int = Field(0, description="Somme des billets sûrs, recalculée par le serveur")
    unsure: int = Field(0, ge=0, description="Billets vus mais pas identifiés (pliés, retournés, cachés)")


class Guide(BaseModel):
    """Cible d'un guidage en temps réel, choisie par le VLM selon la demande."""
    target: str = Field(description="Nom anglais simple de la chose à atteindre, pour le détecteur, ex. 'door'")
    name: str = Field(description="Son nom dans la langue de la réponse, ex. 'الباب'")


class AskResponse(BasiraResponse):
    """Réponse de POST /api/assistant/ask."""
    intent: Intent | None = Field(description="null si l'image a été refusée avant analyse (frame_ok = false)")
    transcript: str | None = Field(None, description="Texte reconnu dans l'audio, ou question texte reçue")
    spoken_response: str
    money: Money | None = Field(None, description="Billets reconnus, si intent = money")
    guide: Guide | None = Field(None, description="Non null : l'appli lance le guidage temps réel (/api/guide/tick)")
    place_type: str | None = Field(None, description="Type de lieu vu par le modèle, dans la langue de la réponse")
    sensitive: bool = Field(False, description="true : l'image montre une information sensible (rien n'est mémorisé)")


GuideEvent = Literal["searching", "turn", "ahead", "arrived", "obstacle"]


class GuideTickResponse(BaseModel):
    """Réponse de POST /api/guide/tick : une image analysée par le détecteur local (YOLO)."""
    event: GuideEvent = Field(description="searching = cible pas vue ; turn = vue sur le côté ; ahead = devant ; "
                                          "arrived = très proche ; obstacle = obstacle très proche devant")
    spoken: str = Field(description="Phrase courte à dire (l'appli évite de répéter la même phrase)")
    interrupt: bool = Field(False, description="true = couper la phrase en cours (obstacle)")
    target: DetectedObject | None = None
    obstacle: DetectedObject | None = None
    feedback: Feedback = Feedback()
    latency_ms: int = 0


class ContextTickResponse(BasiraResponse):
    """Réponse de POST /api/context/tick (Context Agent, P1).

    event = 'none' : rien à dire, le mobile reste silencieux.
    """
    event: ContextEvent = "none"
    interrupt: bool = Field(False, description="true = couper la phrase en cours (alerte de danger)")
