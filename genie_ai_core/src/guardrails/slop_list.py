BANNED_WORDS = [
    "delve",
    "tapestry",
    "landscape",
    "game-changer",
    "unlock",
    "unleash",
    "elevate",
    "transformative",
    "cutting-edge",
    "robust",
    "realm",
    "demystify"
]

def check_slop(text: str) -> list[str]:
    """Returns a list of banned words found in the text."""
    found = []
    lower_text = text.lower()
    for word in BANNED_WORDS:
        if f" {word} " in lower_text: # Simple boundary check
            found.append(word)
    return found