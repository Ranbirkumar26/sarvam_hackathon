"""What a line can feel like, and how the voice model is told about it."""
import re

# key -> (tag sent to the voice model, description Sarvam Prism decides with)
FEELINGS = {
    "plain": (None, "Calm, ordinary or informational speech with no strong feeling"),
    "happy": ("happy", "Joy, warmth, relief, excitement or good news"),
    "sad": ("sad", "Grief, regret, disappointment or a goodbye"),
    "angry": ("angry", "Anger, irritation, blame or a confrontation"),
    "afraid": ("fear", "Fear, panic, dread or suspense"),
    "confused": ("confused", "Doubt, puzzlement or disbelief"),
    "whisper": ("whisper", "Spoken under the breath: a secret, or not wanting to be heard"),
    "shout": ("shout", "Shouted: calling out, warning or cheering loudly"),
}
SOUNDS = {"none": None, "laugh": "LAUGH", "cry": "CRY", "sigh": "SIGH", "cough": "COUGH"}
MAX_LINE = 300


def clean(text: str) -> str:
    """Remove anything the voice model could read as markup, then tidy spaces."""
    text = re.sub(r"<[^<>]*>|\[[^\[\]]*\]", " ", text)
    text = re.sub(r"[<>\[\]{}*_#`]", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:MAX_LINE]


def perform(text: str, feeling: str, sound: str = "none") -> str:
    """Add the feeling and sound to a line. Tags are always English."""
    tag, mark = FEELINGS[feeling][0], SOUNDS[sound]
    return (f"<{tag}>" if tag else "") + (f"[{mark}] " if mark else "") + clean(text)
