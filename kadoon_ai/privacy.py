"""Helpers for keeping personal data out of logs and screens."""
import re


def mask_phone(phone: str) -> str:
    """Hide all but the last 4 digits: '+966 50 123 4567' -> '*********4567'."""
    digits = re.sub(r"\D", "", phone)  # keep digits only
    if len(digits) <= 4:
        return "*" * len(digits)
    return "*" * (len(digits) - 4) + digits[-4:]