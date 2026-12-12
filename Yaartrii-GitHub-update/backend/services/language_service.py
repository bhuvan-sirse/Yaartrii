"""Automatic language detection for English, Kannada, and Romanized Kannada."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

LanguageCode = Literal["en", "kn", "kn-Latn"]
LanguageInput = Literal["auto", "en", "kn", "kn-Latn"]

LANGUAGE_NAMES: dict[LanguageCode, str] = {
    "en": "English",
    "kn": "Kannada",
    "kn-Latn": "Romanized Kannada",
}

_KANNADA_CHAR_RE = re.compile(r"[\u0C80-\u0CFF]")
_LATIN_WORD_RE = re.compile(r"[a-zA-Z]+")

_GREETING_ONLY_ROMANIZED = {"namaskara", "namskara", "shubhodaya", "shubharatri"}

# Unambiguous Romanized Kannada / Kanglish words that do not collide with English.
_STRONG_ROMANIZED_KANNADA = {
    "namaskara",
    "namskara",
    "hegiddira",
    "hegidiya",
    "hegiddiya",
    "chennagide",
    "chennagiddira",
    "chennagidini",
    "dhanyavada",
    "dhanyavadagalu",
    "shubhodaya",
    "shubharatri",
    "naanu",
    "nanu",
    "neevu",
    "nivu",
    "neenu",
    "ninu",
    "namma",
    "nimma",
    "nanna",
    "ninna",
    "yaava",
    "yava",
    "yaavaga",
    "yavaga",
    "ellide",
    "ellinda",
    "hegide",
    "yaake",
    "yake",
    "eshtu",
    "yestu",
    "yaaru",
    "yaru",
    "aagide",
    "agide",
    "banni",
    "hogbeku",
    "hogona",
    "hogoke",
    "nodoke",
    "baroke",
    "madoke",
    "nodbeku",
    "madbeku",
    "beku",
    "beda",
    "gottilla",
    "gottide",
    "helri",
    "kodri",
    "maadi",
    "nodona",
    "sigutte",
    "sigutta",
    "barutte",
    "barutta",
    "hogutte",
    "madbahuda",
    "hogbahuda",
    "bandidini",
    "hogtidini",
    "bartini",
    "tumbane",
    "tumba",
    "swalpa",
    "jaasti",
    "oorige",
    "pravasa",
    "sthalagalu",
    "devalaya",
    "hattira",
    "howdu",
    "haudu",
    "andre",
    "aadre",
    "jothe",
    "indha",
    "iruttade",
    "irutte",
    "aagutta",
    "tindi",
    "oota",
    "neeru",
}

# Shorter or context-dependent Kannada tokens; require >=2 hits or pairing with suffixes.
_MEDIUM_ROMANIZED_KANNADA = {
    "elli",
    "hege",
    "enu",
    "yenu",
    "ide",
    "illa",
    "hogi",
    "heli",
    "kodi",
    "madi",
    "nodi",
    "sari",
    "alla",
    "matte",
    "bagge",
    "ooru",
    "sthala",
    "betta",
    "kere",
    "raste",
    "doora",
    "olage",
    "horage",
    "mele",
    "kelage",
    "munde",
    "hinde",
    "jote",
    "inda",
    "alli",
    "ge",
    "bande",
    "kelsa",
}

_KANNADA_SUFFIX_RE = re.compile(
    r"^(?:[a-z]+(?:galu|gala|beku|bahuda|utte|utta|iddira|idini|thini)|"
    r"(?:bengalur|mysur|mysor|hampi|coorg|kodagu|chikmagalur|gokarna|udupi|mangalur|badami|belur|hubballi|dharwad|belagavi|shivamogga)"
    r"(?:ige|ge|alli|inda|indha|annu))$",
    re.IGNORECASE,
)

_COMMON_ENGLISH_WORDS = {
    "the",
    "is",
    "are",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "how",
    "can",
    "could",
    "would",
    "should",
    "please",
    "plan",
    "trip",
    "visit",
    "best",
    "time",
    "places",
    "place",
    "suggest",
    "recommend",
    "tell",
    "about",
    "from",
    "with",
    "for",
    "and",
    "in",
    "to",
    "of",
    "a",
    "an",
}


@dataclass(frozen=True)
class LanguageDetectionResult:
    """Detected language code, human-readable name, and detection source."""

    code: LanguageCode
    name: str
    source: Literal["auto", "override"]


def resolve_language(text: str, preferred: LanguageInput = "auto") -> LanguageDetectionResult:
    """Detect English, Kannada script, or Romanized Kannada unless explicitly overridden."""
    if preferred != "auto":
        return LanguageDetectionResult(
            code=preferred,
            name=LANGUAGE_NAMES[preferred],
            source="override",
        )

    detected = detect_language(text)
    return LanguageDetectionResult(
        code=detected,
        name=LANGUAGE_NAMES[detected],
        source="auto",
    )


def detect_language(text: str) -> LanguageCode:
    """Heuristically detect Kannada script ('kn'), Romanized Kannada ('kn-Latn'), or English ('en')."""
    cleaned = text.strip()
    if not cleaned:
        return "en"

    kannada_chars = len(_KANNADA_CHAR_RE.findall(cleaned))
    alpha_chars = sum(1 for ch in cleaned if ch.isalpha())
    if kannada_chars >= 2 or (kannada_chars == 1 and alpha_chars <= 6):
        return "kn"

    tokens = [tok.lower() for tok in _LATIN_WORD_RE.findall(cleaned)]
    if not tokens:
        return "en"

    strong_hits = [tok for tok in tokens if tok in _STRONG_ROMANIZED_KANNADA]
    medium_hits = [tok for tok in tokens if tok in _MEDIUM_ROMANIZED_KANNADA]
    suffix_hits = [tok for tok in tokens if _KANNADA_SUFFIX_RE.match(tok)]
    english_hits = sum(1 for tok in tokens if tok in _COMMON_ENGLISH_WORDS)

    # Greeting-only token like "Namaskara! Suggest 3 places in Mysuru" stays English.
    if (
        len(strong_hits) == 1
        and strong_hits[0] in _GREETING_ONLY_ROMANIZED
        and not medium_hits
        and not suffix_hits
        and english_hits >= 2
    ):
        return "en"

    if strong_hits:
        return "kn-Latn"
    if len(medium_hits) >= 2:
        return "kn-Latn"
    if suffix_hits and (medium_hits or english_hits <= 2):
        return "kn-Latn"
    if len(suffix_hits) >= 2:
        return "kn-Latn"

    return "en"
