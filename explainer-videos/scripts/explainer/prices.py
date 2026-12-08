"""What paid calls cost, in US dollars. The only place prices live."""
import math
from decimal import ROUND_CEILING, Decimal

ELEVENLABS_PER_1K_CHARS = 0.30
GEMINI_IMAGE = 0.07
LYRIA_TRACK = 0.08

# Google's Gemini API: one endpoint for images and music (the models and revision are named here and nowhere else).
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_REVISION = "2026-05-20"
GEMINI_IMAGE_MODEL = "gemini-3.1-flash-image"
LYRIA_MODEL = "lyria-3.5"

# service -> (price, units per price)
_RATES = {
    "elevenlabs": (ELEVENLABS_PER_1K_CHARS, 1000),  # units: characters
    "gemini-image": (GEMINI_IMAGE, 1),              # units: images
    "lyria": (LYRIA_TRACK, 1),                      # units: tracks
}


def cost_of(service: str, units: float) -> float:
    """The cost of `units` of `service`, rounded up to the cent."""
    from .errors import EVError
    if service not in _RATES:
        raise EVError(f"no price for '{service}' (known: {', '.join(sorted(_RATES))})")
    if isinstance(units, bool) or not isinstance(units, (int, float)) or not math.isfinite(units) or units < 0:
        raise EVError(f"units must be a number, 0 or more (got {units})")
    price, per = _RATES[service]
    raw = Decimal(str(price)) * Decimal(str(units)) / Decimal(per)
    return float(raw.quantize(Decimal("0.01"), rounding=ROUND_CEILING))
