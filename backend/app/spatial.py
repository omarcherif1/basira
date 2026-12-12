"""Conversions spatiales partagées (heures d'horloge -> son stéréo, proximité -> vibration)."""
from app.schemas import Feedback

# 9 h = tout à gauche, 12 h = devant, 3 h = tout à droite.
_CLOCK_TO_PAN = {9: -1.0, 10: -0.67, 11: -0.33, 12: 0.0, 1: 0.33, 2: 0.67, 3: 1.0}
_PROXIMITY_TO_HAPTIC = {"very_near": 1.0, "near": 0.6, "far": 0.3}


def feedback_for(clock_position: int, proximity: str) -> Feedback:
    return Feedback(
        audio_pan=_CLOCK_TO_PAN[clock_position],
        haptic_intensity=_PROXIMITY_TO_HAPTIC[proximity],
    )
