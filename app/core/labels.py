"""How stored values such as "non_veg" are shown to people."""

SPECIAL_LABELS = {
    "non_veg": "Non-veg",
    "ok": "OK",
    "not_ok": "Not OK",
    "ok_with_pets": "OK with pets",
    "pan": "PAN card",
    "aadhaar": "Masked Aadhaar",
}


def label(value: str) -> str:
    return SPECIAL_LABELS.get(value) or value.replace("_", " ").capitalize()
