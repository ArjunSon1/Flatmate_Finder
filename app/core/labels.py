"""How stored values such as "non_veg" are shown to people."""

SPECIAL_LABELS = {
    "non_veg": "Non-veg",
    "ok": "OK",
    "not_ok": "Not OK",
    "ok_with_pets": "OK with pets",
    "1_bhk": "1 BHK",
    "2_bhk": "2 BHK",
    "3_bhk": "3 BHK",
    "4_plus_bhk": "4+ BHK",
    "semi_furnished": "Semi-furnished",
    "wifi": "Wi-Fi",
    "ac": "AC",
    "pan": "PAN card",
    "aadhaar": "Masked Aadhaar",
}


def label(value: str) -> str:
    return SPECIAL_LABELS.get(value) or value.replace("_", " ").capitalize()


def rupees(amount: int) -> str:
    """Uses Indian grouping: 1,50,000."""
    digits = str(amount)
    head, tail = digits[:-3], digits[-3:]
    groups = [head[max(end - 2, 0) : end] for end in range(len(head), 0, -2)]
    return "₹" + ",".join([*reversed(groups), tail])
