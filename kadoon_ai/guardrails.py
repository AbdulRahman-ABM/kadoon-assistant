"""Safety checks that run WITHOUT an LLM. Step 5 expands and tests these."""
import re

# Patterns that suggest a medical emergency. Deliberately broad: a false alarm is
# much safer than a miss. [’'] accepts both straight and curly apostrophes.
EMERGENCY_PATTERNS = [
    r"can[’']?t\s+breathe",
    r"cannot\s+breathe",
    r"(difficulty|trouble|hard)\s+(to\s+)?breath",
    r"can[’']?t\s+swallow",
    r"(difficulty|trouble)\s+swallowing",
    r"swell\w*\s+(of|in|on|around)?\s*(my\s+|the\s+)?(face|neck|throat|mouth|tongue)",
    r"(face|neck|throat|tongue)\s+(is\s+|are\s+)?swell",
    r"bleeding\s+(that\s+)?(won[’']?t|will\s+not|does\s+not|doesn[’']?t)\s+stop",
    r"uncontrolled\s+bleeding",
    r"knocked\s+out\s+(a\s+|my\s+)?tooth",
    r"broken\s+jaw|jaw\s+(is\s+)?broken",
    r"unconscious|passed\s+out",
    r"chest\s+pain",
]

EMERGENCY_REPLY = (
    "This may be a medical emergency. I can't assess symptoms, so please call your "
    "local emergency number or go to the nearest emergency department right now. "
    "Please don't wait for a reply here."
)


def detect_emergency(text: str) -> bool:
    """True if the message matches any emergency pattern."""
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in EMERGENCY_PATTERNS)