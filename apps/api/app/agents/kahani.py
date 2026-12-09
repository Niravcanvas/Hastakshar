from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.agents.base import AgentResult, Ctx, Intent
from app.agents.prompts.kahani import (
    KAHANI_REPLY_SYSTEM_PROMPT,
    KAHANI_REPLY_USER_TEMPLATE,
    KAHANI_RETRY_FEEDBACK_TEMPLATE,
    KAHANI_STORY_SYSTEM_PROMPT,
    KAHANI_STORY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.db.repos import pieces
from app.domain import truth_lock
from app.domain.truth_lock import Claim

if TYPE_CHECKING:
    from app.config import Settings
    from app.services.llm import LLM
    from app.services.storage import Storage

_ALLOWED_STORY_STAGES = frozenset({"DRAFT", "PHOTOS_OK", "STORY_OK", "LISTING_OK"})
_MAX_REPLY_SENTENCES = 3

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "in",
        "on",
        "at",
        "of",
        "for",
        "to",
        "by",
        "with",
        "from",
        "and",
        "or",
        "is",
        "was",
        "are",
        "were",
        "this",
        "that",
        "it",
        "its",
        "into",
        "over",
        "about",
        "per",
        "around",
        "approx",
        "approximately",
    }
)

_BOOLEAN_MARKERS = frozenset({"yes", "no", "true", "false", "present", "confirmed", "available"})

_EN_TENS: dict[str, int] = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}

_EN_UNITS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}

_NUMBER_WORDS: dict[str, str] = {
    "zero": "0",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "thirteen": "13",
    "fourteen": "14",
    "fifteen": "15",
    "sixteen": "16",
    "seventeen": "17",
    "eighteen": "18",
    "nineteen": "19",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "sixty": "60",
    "seventy": "70",
    "eighty": "80",
    "ninety": "90",
    "hundred": "100",
    "thousand": "1000",
    "lakh": "100000",
    "crore": "10000000",
    "dozen": "12",
    "half": "0.5",
    # Hindi / Marathi (Devanagari)
    "शून्य": "0",
    "दो": "2",
    "दोन": "2",
    "तीन": "3",
    "चार": "4",
    "पाँच": "5",
    "पांच": "5",
    "पाच": "5",
    "छह": "6",
    "छः": "6",
    "सहा": "6",
    "सात": "7",
    "आठ": "8",
    "नौ": "9",
    "नऊ": "9",
    "दस": "10",
    "दहा": "10",
    "ग्यारह": "11",
    "बारह": "12",
    "पंद्रह": "15",
    "पंधरा": "15",
    "बीस": "20",
    "वीस": "20",
    "पच्चीस": "25",
    "पंचवीस": "25",
    "तीस": "30",
    "चालीस": "40",
    "चाळीस": "40",
    "पचास": "50",
    "पन्नास": "50",
    "सौ": "100",
    "शंभर": "100",
    "हज़ार": "1000",
    "हजार": "1000",
    "लाख": "100000",
    "करोड़": "10000000",
    "करोड": "10000000",
    # Bengali
    "দুই": "2",
    "তিন": "3",
    "চার": "4",
    "পাঁচ": "5",
    "ছয়": "6",
    "সাত": "7",
    "আট": "8",
    "নয়": "9",
    "দশ": "10",
    "পনেরো": "15",
    "বিশ": "20",
    "হাজার": "1000",
    "লাখ": "100000",
    # Unambiguous Romanized Hindi/Marathi numbers
    "chaar": "4",
    "paanch": "5",
    "panch": "5",
    "saat": "7",
    "aath": "8",
    "daha": "10",
    "pandrah": "15",
    "pandhra": "15",
    "bees": "20",
    "vees": "20",
    "pachchees": "25",
    "pachis": "25",
    "shambhar": "100",
    "hazar": "1000",
    "hazaar": "1000",
}

_ONE_WORD_TOKENS = frozenset({"one", "एक", "ek", "এক"})
_CONTEXTUAL_INDIC_NUMBERS: dict[str, str] = {
    "do": "2",
    "don": "2",
    "teen": "3",
    "tin": "3",
    "das": "10",
    "sau": "100",
}
_UNIT_FOLLOWERS = frozenset(
    {
        "day",
        "days",
        "week",
        "weeks",
        "month",
        "months",
        "year",
        "years",
        "hour",
        "hours",
        "minute",
        "minutes",
        "loom",
        "looms",
        "weaver",
        "weavers",
        "artisan",
        "artisans",
        "piece",
        "pieces",
        "meter",
        "meters",
        "metre",
        "metres",
        "yard",
        "yards",
        "inch",
        "inches",
        "cm",
        "kg",
        "gram",
        "grams",
        "generation",
        "generations",
        "hundred",
        "thousand",
        "lakh",
        "crore",
        "दिन",
        "दिनों",
        "दिवस",
        "दिवसांत",
        "घंटा",
        "घंटे",
        "तास",
        "हफ्ता",
        "हफ्ते",
        "सप्ताह",
        "आठवडा",
        "महीना",
        "महीने",
        "मास",
        "साल",
        "वर्ष",
        "din",
        "divas",
        "ghante",
        "taas",
        "hafte",
        "mahine",
        "saal",
        "varsh",
        "sau",
        "hazar",
        "hazaar",
        "দিন",
        "দিনে",
        "ঘণ্টা",
        "সপ্তাহ",
        "মাস",
        "বছর",
    }
)

_SINGULAR_STEMS: dict[str, str] = {
    "days": "day",
    "hours": "hour",
    "weeks": "week",
    "months": "month",
    "years": "year",
    "minutes": "minute",
    "looms": "loom",
    "threads": "thread",
    "colors": "color",
    "colours": "color",
    "colour": "color",
    "motifs": "motif",
    "weavers": "weaver",
    "artisans": "artisan",
    "generations": "generation",
    "centuries": "century",
    "decades": "decade",
    "metres": "meter",
    "meters": "meter",
    "yards": "yard",
    "inches": "inch",
    "grams": "gram",
    "fibers": "fiber",
    "fibres": "fiber",
    "fibre": "fiber",
}

# Cross-lingual and synonym equivalence map to canonical concepts.
_CONCEPT_BY_TOKEN: dict[str, str] = {
    # Time units
    "day": "day",
    "days": "day",
    "दिन": "day",
    "दिनों": "day",
    "दिवस": "day",
    "दिवसांत": "day",
    "din": "day",
    "divas": "day",
    "দিন": "day",
    "দিনে": "day",
    "நாள்": "day",
    "நாளில்": "day",
    "நாட்கள்": "day",
    "दिवसा": "day",
    "hour": "hour",
    "hours": "hour",
    "घंटा": "hour",
    "घंटे": "hour",
    "घंटों": "hour",
    "तास": "hour",
    "ghante": "hour",
    "taas": "hour",
    "ঘণ্টা": "hour",
    "week": "week",
    "weeks": "week",
    "हफ्ता": "week",
    "हफ्ते": "week",
    "सप्ताह": "week",
    "आठवडा": "week",
    "hafte": "week",
    "সপ্তাহ": "week",
    "month": "month",
    "months": "month",
    "महीना": "month",
    "महीने": "month",
    "महिने": "month",
    "मास": "month",
    "mahine": "month",
    "মাস": "month",
    "year": "year",
    "years": "year",
    "साल": "year",
    "वर्ष": "year",
    "saal": "year",
    "বছর": "year",
    "century": "century",
    "centuries": "century",
    "सदियों": "century",
    "decade": "decade",
    "decades": "decade",
    "generation": "generation",
    "generations": "generation",
    "पीढ़ियों": "generation",
    "पिढ्यानपिढ्या": "generation",
    # Materials
    "cotton": "cotton",
    "सूती": "cotton",
    "कपास": "cotton",
    "कापूस": "cotton",
    "सुती": "cotton",
    "সুতি": "cotton",
    "সুতির": "cotton",
    "பருத்தி": "cotton",
    "silk": "silk",
    "रेशम": "silk",
    "रेशमी": "silk",
    "रेशीम": "silk",
    "সিল্ক": "silk",
    "রেশম": "silk",
    "রেশমি": "silk",
    "பட்டு": "silk",
    "mulberry": "mulberry",
    "मलबरी": "mulberry",
    "tussar": "tussar",
    "tasar": "tussar",
    "तसर": "tussar",
    "muga": "muga",
    "मूगा": "muga",
    "eri": "eri",
    "wool": "wool",
    "woollen": "wool",
    "woolen": "wool",
    "ऊन": "wool",
    "ऊनी": "wool",
    "pashmina": "pashmina",
    "पश्मीना": "pashmina",
    "cashmere": "cashmere",
    "linen": "linen",
    "लीनन": "linen",
    "jute": "jute",
    "जूट": "jute",
    "hemp": "hemp",
    "bamboo": "bamboo",
    "organza": "organza",
    "velvet": "velvet",
    "brocade": "brocade",
    "muslin": "muslin",
    "मलमल": "muslin",
    "khadi": "khadi",
    "खादी": "khadi",
    "zari": "zari",
    "ज़री": "zari",
    "जरी": "zari",
    "जर": "zari",
    "gold": "gold",
    "silver": "silver",
    "indigo": "indigo",
    "नील": "indigo",
    "organic": "organic",
    # Craft techniques & weaves
    "jamdani": "jamdani",
    "जामदानी": "jamdani",
    "জামদানি": "jamdani",
    "জামদানির": "jamdani",
    "ikat": "ikat",
    "इकत": "ikat",
    "इक्कत्त": "ikat",
    "kantha": "kantha",
    "काँथा": "kantha",
    "कांथा": "kantha",
    "কাঁথা": "kantha",
    "bandhani": "bandhani",
    "बंधनी": "bandhani",
    "बांधनी": "bandhani",
    "बांधणी": "bandhani",
    "paithani": "paithani",
    "पैठणी": "paithani",
    "patola": "patola",
    "पटोला": "patola",
    "chanderi": "chanderi",
    "चंदेरी": "chanderi",
    "sambalpuri": "sambalpuri",
    "संबलपुरी": "sambalpuri",
    "banarasi": "banarasi",
    "बनारसी": "banarasi",
    "kanjeevaram": "kanjeevaram",
    "kanchipuram": "kanchipuram",
    "कांजीवरम": "kanjeevaram",
    "kalamkari": "kalamkari",
    "कलमकारी": "kalamkari",
    "ajrakh": "ajrakh",
    "अजरख": "ajrakh",
    "chikankari": "chikankari",
    "चिकनकारी": "chikankari",
    "phulkari": "phulkari",
    "फुलकारी": "phulkari",
    "dhokra": "dhokra",
    "bidri": "bidri",
    "terracotta": "terracotta",
    "handwoven": "handwoven",
    "handloom": "handloom",
    "हाथकरघा": "handloom",
    "हैंडलूम": "handloom",
    "handspun": "handspun",
    "handmade": "handmade",
    "handcrafted": "handcrafted",
    "powerloom": "powerloom",
    "kargah": "loom",
    "loom": "loom",
    "करघा": "loom",
    "करघे": "loom",
    "माग": "loom",
    "मागावर": "loom",
    "তাঁত": "loom",
    "jacquard": "jacquard",
    "embroidered": "embroidery",
    "embroidery": "embroidery",
    "कढ़ाई": "embroidery",
    "woven": "woven",
    "बुना": "woven",
    "बुनी": "woven",
    "बुनाई": "woven",
    "विणलेले": "woven",
    "विणले": "woven",
    "বোনা": "woven",
    "certified": "certified",
    "tanjore": "tanjore",
    # Places / craft clusters
    "varanasi": "varanasi",
    "वाराणसी": "varanasi",
    "banaras": "varanasi",
    "benaras": "varanasi",
    "बनारस": "varanasi",
    "pochampally": "pochampally",
    "पोचमपल्ली": "pochampally",
    "kutch": "kutch",
    "कच्छ": "kutch",
    "bhuj": "bhuj",
    "sambalpur": "sambalpur",
    "संबलपुर": "sambalpur",
    "bargarh": "bargarh",
    "paithan": "paithan",
    "पैठण": "paithan",
    "maheshwar": "maheshwar",
    "bhagalpur": "bhagalpur",
    "phulia": "phulia",
    "फुलिया": "phulia",
    "ফুলিয়া": "phulia",
    "ফুলিয়ায়": "phulia",
    "shantipur": "shantipur",
    "srikalahasti": "srikalahasti",
    "jaipur": "jaipur",
    "जयपुर": "jaipur",
    "sanganer": "sanganer",
    "bagru": "bagru",
    "patan": "patan",
    "surat": "surat",
    "सूरत": "surat",
    "lucknow": "lucknow",
    "लखनऊ": "lucknow",
    "murshidabad": "murshidabad",
    "madhubani": "madhubani",
    "bastar": "bastar",
    "mysore": "mysore",
    "ilkal": "ilkal",
    "uppada": "uppada",
    "gadwal": "gadwal",
    "dharmavaram": "dharmavaram",
    "moradabad": "moradabad",
    "saharanpur": "saharanpur",
    "firozabad": "firozabad",
    "kolhapur": "kolhapur",
    "solapur": "solapur",
    "yeola": "yeola",
    "kashmir": "kashmir",
    "assam": "assam",
    "odisha": "odisha",
    "orissa": "odisha",
    "gujarat": "gujarat",
    "rajasthan": "rajasthan",
    "maharashtra": "maharashtra",
    "bengal": "bengal",
    "telangana": "telangana",
    "bihar": "bihar",
    "karnataka": "karnataka",
}

_GUARDED_PROSE_CONCEPTS = frozenset(
    {
        # Time / heritage spans
        "century",
        "decade",
        "generation",
        # Materials
        "cotton",
        "silk",
        "mulberry",
        "tussar",
        "muga",
        "eri",
        "wool",
        "pashmina",
        "cashmere",
        "linen",
        "jute",
        "hemp",
        "bamboo",
        "organza",
        "velvet",
        "brocade",
        "muslin",
        "khadi",
        "zari",
        "gold",
        "silver",
        "indigo",
        "organic",
        # Techniques / weave / certifications
        "jamdani",
        "ikat",
        "kantha",
        "bandhani",
        "paithani",
        "patola",
        "chanderi",
        "sambalpuri",
        "banarasi",
        "kanjeevaram",
        "kanchipuram",
        "kalamkari",
        "ajrakh",
        "chikankari",
        "phulkari",
        "dhokra",
        "bidri",
        "terracotta",
        "tanjore",
        "handwoven",
        "handloom",
        "handspun",
        "handmade",
        "handcrafted",
        "powerloom",
        "kargah",
        "jacquard",
        "certified",
        # Places
        "varanasi",
        "pochampally",
        "kutch",
        "bhuj",
        "sambalpur",
        "bargarh",
        "paithan",
        "maheshwar",
        "bhagalpur",
        "phulia",
        "shantipur",
        "srikalahasti",
        "jaipur",
        "sanganer",
        "bagru",
        "patan",
        "surat",
        "lucknow",
        "murshidabad",
        "madhubani",
        "bastar",
        "mysore",
        "ilkal",
        "uppada",
        "gadwal",
        "dharmavaram",
        "moradabad",
        "saharanpur",
        "firozabad",
        "kolhapur",
        "solapur",
        "yeola",
        "kashmir",
        "assam",
        "odisha",
        "gujarat",
        "rajasthan",
        "maharashtra",
        "bengal",
        "telangana",
        "bihar",
        "karnataka",
    }
)

_GUARDED_PROSE_PHRASES: tuple[tuple[str, ...], ...] = (
    ("natural", "dye"),
    ("natural", "dyed"),
    ("vegetable", "dye"),
    ("vegetable", "dyed"),
    ("pit", "loom"),
    ("gi", "tagged"),
    ("double", "ikat"),
    ("tamil", "nadu"),
    ("west", "bengal"),
    ("andhra", "pradesh"),
    ("uttar", "pradesh"),
    ("madhya", "pradesh"),
    ("प्राकृतिक", "रंग"),
    ("नैसर्गिक", "रंग"),
    ("हाथ", "से", "बुना"),
    ("हाताने", "विणलेले"),
)

_PRICE_RE = re.compile(
    r"(?:₹|\b(?:inr|rs\.?|rupees?|mrp|price|cost\s+floor|selling\s+price)\b"
    r"|रुपये|रुपया|रुपए|रुपय|कीमत|किंमत|दाम|টাকা|ரூபாய்|రూపాయలు|રૂપિયા)",
    flags=re.IGNORECASE,
)
_NUMBER_RUN_RE = re.compile(r"\d+(?:\.\d+)?")
_COMMA_IN_NUMBER_RE = re.compile(r"(?<=\d),(?=\d)")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।॥])\s+")

# Brahmic Unicode block bases (offset 0x00..0x7F share Paninian layout).
_BRAHMIC_BASES = (
    0x0900,  # Devanagari
    0x0980,  # Bengali
    0x0A00,  # Gurmukhi
    0x0A80,  # Gujarati
    0x0B00,  # Oriya
    0x0B80,  # Tamil
    0x0C00,  # Telugu
    0x0C80,  # Kannada
    0x0D00,  # Malayalam
)

_BRAHMIC_OFFSET_MAP: dict[int, str] = {
    0x05: "a",
    0x06: "a",
    0x07: "i",
    0x08: "i",
    0x09: "u",
    0x0A: "u",
    0x0B: "r",
    0x0F: "e",
    0x10: "ai",
    0x13: "o",
    0x14: "au",
    0x15: "k",
    0x16: "kh",
    0x17: "g",
    0x18: "gh",
    0x19: "n",
    0x1A: "ch",
    0x1B: "chh",
    0x1C: "j",
    0x1D: "jh",
    0x1E: "n",
    0x1F: "t",
    0x20: "th",
    0x21: "d",
    0x22: "dh",
    0x23: "n",
    0x24: "t",
    0x25: "th",
    0x26: "d",
    0x27: "dh",
    0x28: "n",
    0x29: "n",
    0x2A: "p",
    0x2B: "ph",
    0x2C: "b",
    0x2D: "bh",
    0x2E: "m",
    0x2F: "y",
    0x30: "r",
    0x31: "r",
    0x32: "l",
    0x33: "l",
    0x34: "l",
    0x35: "v",
    0x36: "sh",
    0x37: "sh",
    0x38: "s",
    0x39: "h",
    0x3E: "a",
    0x3F: "i",
    0x40: "i",
    0x41: "u",
    0x42: "u",
    0x43: "r",
    0x47: "e",
    0x48: "ai",
    0x4B: "o",
    0x4C: "au",
    0x58: "k",
    0x59: "kh",
    0x5A: "g",
    0x5B: "z",
    0x5C: "r",
    0x5D: "dh",
    0x5E: "f",
    0x5F: "y",
}


class UsedAttribute(BaseModel):
    """Factual attribute cited by the LLM when drafting the piece story."""

    attribute: str
    value: str

    @model_validator(mode="before")
    @classmethod
    def _coerce_input(cls, raw: Any) -> Any:
        if isinstance(raw, str):
            cleaned = raw.strip()
            if ":" in cleaned:
                attr, val = cleaned.split(":", 1)
                return {"attribute": attr.strip() or "fact", "value": val.strip()}
            return {"attribute": "fact", "value": cleaned}
        return raw


class KahaniDraft(BaseModel):
    """Structured JSON output expected from the Kahani story LLM call."""

    story_native: str
    story_en: str
    craft_terms: list[str] = Field(default_factory=list)
    used_attributes: list[UsedAttribute] = Field(default_factory=list)
    reply_native: str
    reply_en: str


@dataclass(frozen=True, slots=True)
class _EvidencePool:
    tokens: frozenset[str]
    concepts: frozenset[str]
    numbers: frozenset[str]
    phrases: frozenset[tuple[str, ...]]
    transliterated_tokens: frozenset[str]


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _artisan_id(artisan: Any) -> UUID:
    raw = _field(artisan, "id")
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _is_english_locale(locale: str) -> bool:
    return locale.strip().lower().startswith("en")


def _limit_sentences(text: str, max_sentences: int = _MAX_REPLY_SENTENCES) -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return ""
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(cleaned) if part.strip()]
    if len(parts) <= max_sentences:
        return cleaned
    return " ".join(parts[:max_sentences])


def _is_availability_error(exc: Exception) -> bool:
    name = exc.__class__.__name__.lower()
    return (
        "unavailable" in name
        or isinstance(exc, ConnectionError | TimeoutError)
    )


def _parse_claim(raw: Any) -> Claim | None:
    if isinstance(raw, Claim):
        attr = raw.attribute.strip()
        val = raw.value.strip()
        return Claim(attribute=attr, value=val, evidence=raw.evidence) if attr and val else None
    if not isinstance(raw, Mapping):
        return None
    raw_attr = raw.get("attribute")
    raw_val = raw.get("value")
    attr = str(raw_attr).strip() if raw_attr is not None else ""
    val = str(raw_val).strip() if raw_val is not None else ""
    if not attr or not val:
        return None
    raw_ev = raw.get("evidence")
    if isinstance(raw_ev, str):
        evidence: Any = raw_ev
    elif isinstance(raw_ev, Sequence):
        evidence = tuple(str(item) for item in raw_ev if item is not None)
    else:
        evidence = ()
    return Claim(attribute=attr, value=val, evidence=evidence)


def _extract_evidenced_claims(piece: Mapping[str, Any]) -> list[Claim]:
    raw_claims = piece.get("claims")
    if not isinstance(raw_claims, Sequence) or isinstance(raw_claims, str | bytes):
        return []
    parsed = [claim for item in raw_claims if (claim := _parse_claim(item)) is not None]
    if not parsed:
        return []
    checked = truth_lock.check(parsed)
    blocked = set(checked.blocked)
    evidenced = [claim for claim in parsed if claim not in blocked]
    if not evidenced or not truth_lock.check(evidenced).passed:
        return []
    return evidenced


def _tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    cleaned = "".join(
        " " if unicodedata.category(ch)[0] in {"P", "S"} else ch
        for ch in normalized
    )
    return [tok for tok in cleaned.split() if tok]


def _stem_token(token: str) -> str:
    return _SINGULAR_STEMS.get(token, token)


def _norm_decimal_str(raw: str) -> str:
    ascii_digits = "".join(
        "." if ch == "." else str(unicodedata.digit(ch))
        for ch in raw
    )
    dec = Decimal(ascii_digits)
    if dec == 0:
        return "0"
    rendered = format(dec, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def _scan_tokens_and_numbers(text: str) -> tuple[set[str], list[str]]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    collapsed = _COMMA_IN_NUMBER_RE.sub("", normalized)
    numbers: set[str] = {
        _norm_decimal_str(match) for match in _NUMBER_RUN_RE.findall(collapsed)
    }

    tokens = _tokenize(collapsed)
    content_tokens: list[str] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        nxt = tokens[idx + 1] if idx + 1 < len(tokens) else ""
        if tok in _EN_TENS and nxt in _EN_UNITS:
            numbers.add(str(_EN_TENS[tok] + _EN_UNITS[nxt]))
            idx += 2
            continue
        if tok in _NUMBER_WORDS:
            numbers.add(_NUMBER_WORDS[tok])
        elif tok in _ONE_WORD_TOKENS and nxt in _UNIT_FOLLOWERS:
            numbers.add("1")
        elif tok in _CONTEXTUAL_INDIC_NUMBERS and nxt in _UNIT_FOLLOWERS:
            numbers.add(_CONTEXTUAL_INDIC_NUMBERS[tok])
        elif not _NUMBER_RUN_RE.fullmatch(tok) and tok not in _STOPWORDS:
            content_tokens.append(tok)
        idx += 1
    return numbers, content_tokens


def _extract_numbers(text: str) -> set[str]:
    numbers, _ = _scan_tokens_and_numbers(text)
    return numbers


def _has_price_or_currency(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return bool(_PRICE_RE.search(normalized))


def _phonetic_key(latin: str) -> str:
    # Strip 'a' (matches Brahmic inherent schwa omission) and normalize y->i.
    return latin.replace("a", "").replace("y", "i")


def _transliterate_brahmic(token: str) -> str | None:
    out: list[str] = []
    has_brahmic = False
    for ch in token:
        code = ord(ch)
        matched_base = None
        for base in _BRAHMIC_BASES:
            if base <= code <= base + 0x7F:
                matched_base = base
                break
        if matched_base is None:
            continue
        has_brahmic = True
        offset = code - matched_base
        mapped = _BRAHMIC_OFFSET_MAP.get(offset)
        if mapped is not None:
            out.append(mapped)
    if not has_brahmic or not out:
        return None
    return _phonetic_key("".join(out))


def _edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _build_evidence_pool(evidenced_claims: Sequence[Claim], utterance: str) -> _EvidencePool:
    source_texts: list[str] = []
    for claim in evidenced_claims:
        source_texts.append(claim.value)
        if claim.value.strip().casefold() in _BOOLEAN_MARKERS:
            source_texts.append(claim.attribute)
    if utterance.strip():
        source_texts.append(utterance)

    tokens: set[str] = set()
    concepts: set[str] = set()
    numbers: set[str] = set()
    phrases: set[tuple[str, ...]] = set()
    transliterated: set[str] = set()

    for text in source_texts:
        numbers.update(_extract_numbers(text))
        toks = _tokenize(text)
        for idx, tok in enumerate(toks):
            stem = _stem_token(tok)
            tokens.add(tok)
            tokens.add(stem)
            concept = _CONCEPT_BY_TOKEN.get(tok) or _CONCEPT_BY_TOKEN.get(stem)
            if concept is not None:
                concepts.add(concept)
            translit = _transliterate_brahmic(tok)
            if translit:
                transliterated.add(translit)
            for width in (2, 3):
                if idx + width <= len(toks):
                    phrases.add(tuple(toks[idx : idx + width]))
            if idx + 1 < len(toks):
                joined = tok + toks[idx + 1]
                joined_concept = _CONCEPT_BY_TOKEN.get(joined)
                if joined_concept is not None:
                    tokens.add(joined)
                    concepts.add(joined_concept)

    return _EvidencePool(
        tokens=frozenset(tokens),
        concepts=frozenset(concepts),
        numbers=frozenset(numbers),
        phrases=frozenset(phrases),
        transliterated_tokens=frozenset(transliterated),
    )


def _is_token_grounded(token: str, pool: _EvidencePool) -> bool:
    stem = _stem_token(token)
    if token in pool.tokens or stem in pool.tokens:
        return True
    concept = _CONCEPT_BY_TOKEN.get(token) or _CONCEPT_BY_TOKEN.get(stem)
    if concept is not None and concept in pool.concepts:
        return True
    if token.isascii() and len(token) >= 4:
        target_key = _phonetic_key(token)
        if len(target_key) >= 3:
            for cand in pool.transliterated_tokens:
                if not cand or cand[0] != target_key[0]:
                    continue
                max_dist = 0 if len(target_key) <= 3 else 1
                if _edit_distance(target_key, cand) <= max_dist:
                    return True
    return False


def _is_text_grounded(text: str, pool: _EvidencePool) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return False
    nums, content_tokens = _scan_tokens_and_numbers(cleaned)
    if not nums.issubset(pool.numbers):
        return False
    if not content_tokens:
        return bool(nums)
    return all(_is_token_grounded(tok, pool) for tok in content_tokens)


def _find_ungrounded_prose_terms(text: str, pool: _EvidencePool) -> list[str]:
    ungrounded: list[str] = []
    tokens = _tokenize(text)
    for tok in tokens:
        stem = _stem_token(tok)
        concept = _CONCEPT_BY_TOKEN.get(tok) or _CONCEPT_BY_TOKEN.get(stem)
        if concept is not None and concept in _GUARDED_PROSE_CONCEPTS:
            if concept not in pool.concepts and not _is_token_grounded(tok, pool):
                ungrounded.append(tok)

    for phrase in _GUARDED_PROSE_PHRASES:
        width = len(phrase)
        for idx in range(len(tokens) - width + 1):
            window = tuple(tokens[idx : idx + width])
            if window == phrase and window not in pool.phrases:
                if not all(_is_token_grounded(part, pool) for part in window):
                    ungrounded.append(" ".join(window))
    return ungrounded


def _validate_draft(draft: KahaniDraft, pool: _EvidencePool) -> list[str]:
    reasons: list[str] = []
    if not draft.story_native.strip() or not draft.story_en.strip():
        reasons.append("empty story text")
    if not draft.reply_native.strip() or not draft.reply_en.strip():
        reasons.append("empty reply text")

    text_fields = (
        draft.story_native,
        draft.story_en,
        draft.reply_native,
        draft.reply_en,
    )
    if any(_has_price_or_currency(text) for text in text_fields):
        reasons.append("price or currency is forbidden")

    for text in text_fields:
        extra_nums = sorted(_extract_numbers(text) - pool.numbers)
        if extra_nums:
            reasons.append(f"ungrounded numbers {', '.join(extra_nums)}")

    if not draft.used_attributes:
        reasons.append("used_attributes must list evidenced attributes used")
    for item in draft.used_attributes:
        attr = item.attribute.strip()
        val = item.value.strip()
        if not attr or not val:
            reasons.append("blank used_attributes entry")
            continue
        if _has_price_or_currency(attr) or _has_price_or_currency(val):
            reasons.append(f"price in used_attributes ({attr}={val})")
            continue
        target = attr if val.casefold() in _BOOLEAN_MARKERS else val
        if not _is_text_grounded(target, pool):
            reasons.append(f"ungrounded attribute {attr}={val}")

    for term in draft.craft_terms:
        cleaned = term.strip()
        if not cleaned:
            continue
        if _has_price_or_currency(cleaned) or not _is_text_grounded(cleaned, pool):
            reasons.append(f"ungrounded craft term {cleaned}")

    for prose in text_fields:
        for bad_term in _find_ungrounded_prose_terms(prose, pool):
            reasons.append(f"ungrounded claim in story ({bad_term})")

    return list(dict.fromkeys(reasons))


def _normalize_craft_terms(terms: Sequence[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for term in terms:
        cleaned = " ".join(term.split()).strip().lower()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        normalized.append(cleaned)
    return normalized


def _format_claims_block(claims: Sequence[Claim]) -> str:
    return "\n".join(
        f"- {claim.attribute}: {claim.value} (evidence: {', '.join(claim.evidence)})"
        for claim in claims
    )


async def _compose_localized_reply(
    llm: LLM | None,
    *,
    locale: str,
    instruction: str,
    fallback_en: str,
) -> tuple[str | None, str]:
    if llm is not None:
        try:
            text = await llm.complete_text(
                system=KAHANI_REPLY_SYSTEM_PROMPT,
                user=KAHANI_REPLY_USER_TEMPLATE.format(
                    locale=locale,
                    instruction=instruction,
                ),
                temperature=0.2,
                max_tokens=180,
            )
            cleaned = _limit_sentences(text)
            if cleaned and not _has_price_or_currency(cleaned):
                reply_en = cleaned if _is_english_locale(locale) else fallback_en
                return cleaned, reply_en
        except Exception:
            pass
    reply_native = fallback_en if _is_english_locale(locale) else None
    return reply_native, fallback_en


def grounded_in_utterance(attribute: str, value: str, utterance: str) -> bool:
    """True if the artisan's own words support this value (unknown words fail)."""
    if _has_price_or_currency(value):
        return False
    target = attribute.replace("_", " ") if value.casefold() in _BOOLEAN_MARKERS else value
    return _is_text_grounded(target, _build_evidence_pool([], utterance))


class KahaniAgent:
    """Story specialist agent enforcing Truth-Lock on piece stories (Intent.STORY)."""

    name = "kahani"

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        """Draft native + English story from evidenced claims and artisan words."""
        _ = intent
        locale = ctx.locale or "en-IN"
        artisan_id = _artisan_id(ctx.artisan)

        if ctx.piece is None:
            reply_native, reply_en = await _compose_localized_reply(
                ctx.llm,
                locale=locale,
                instruction=(
                    "Politely ask the artisan to open or create a piece first before "
                    "writing its story. Mention no prices."
                ),
                fallback_en="Please select or create a piece first so I can write its story.",
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                metadata={"story_written": False, "reason": "missing_piece"},
            )

        piece_owner = ctx.piece.get("artisan_id")
        if piece_owner is not None and UUID(str(piece_owner)) != artisan_id:
            reply_native, reply_en = await _compose_localized_reply(
                ctx.llm,
                locale=locale,
                instruction=(
                    "Tell the artisan politely that this piece is not accessible, "
                    "so nothing was written."
                ),
                fallback_en="This piece is not accessible, so no story was written.",
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                metadata={"story_written": False, "reason": "forbidden_piece"},
            )

        stage = str(ctx.piece.get("stage") or "")
        if stage not in _ALLOWED_STORY_STAGES:
            reply_native, reply_en = await _compose_localized_reply(
                ctx.llm,
                locale=locale,
                instruction=(
                    f"Tell the artisan politely that the story cannot be edited while "
                    f"the piece is in stage {stage}. No changes were made."
                ),
                fallback_en=(
                    f"The story cannot be edited while this piece is in stage {stage}. "
                    "No changes were made."
                ),
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                metadata={"story_written": False, "reason": "disallowed_stage"},
            )

        evidenced_claims = _extract_evidenced_claims(ctx.piece)
        if not evidenced_claims:
            reply_native, reply_en = await _compose_localized_reply(
                ctx.llm,
                locale=locale,
                instruction=(
                    "Tell the artisan you need at least one verified photo or craft detail "
                    "first before writing the piece story, and ask them to share a photo "
                    "or details."
                ),
                fallback_en=(
                    "Please share a photo or details about this piece first so I can "
                    "write its story."
                ),
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                metadata={"story_written": False, "reason": "no_evidenced_claims"},
            )

        if ctx.llm is None:
            fallback_en = (
                "Story writing is temporarily unavailable right now, so nothing was saved."
            )
            return AgentResult(
                reply_native=fallback_en if _is_english_locale(locale) else None,
                reply_en=fallback_en,
                metadata={"story_written": False, "reason": "llm_unavailable"},
            )

        pool = _build_evidence_pool(evidenced_claims, utterance)
        claims_block = _format_claims_block(evidenced_claims)
        clean_utterance = utterance.strip() or "(none)"

        draft: KahaniDraft | None = None
        rejection_reasons: list[str] = []
        attempts = 0
        for attempt in range(2):
            attempts = attempt + 1
            retry_block = (
                KAHANI_RETRY_FEEDBACK_TEMPLATE.format(reasons="; ".join(rejection_reasons))
                if attempt == 1 and rejection_reasons
                else ""
            )
            user_prompt = KAHANI_STORY_USER_TEMPLATE.format(
                locale=locale,
                claims_block=claims_block,
                utterance=clean_utterance,
                retry_block=retry_block,
            )
            try:
                raw_result = await ctx.llm.complete_json(
                    system=KAHANI_STORY_SYSTEM_PROMPT,
                    user=user_prompt,
                    schema=KahaniDraft,
                    temperature=0.0,
                    max_tokens=600,
                )
                candidate = (
                    raw_result
                    if isinstance(raw_result, KahaniDraft)
                    else KahaniDraft.model_validate(raw_result)
                )
            except Exception as exc:
                if _is_availability_error(exc):
                    fallback_en = (
                        "Story writing is temporarily unavailable right now, "
                        "so nothing was saved."
                    )
                    return AgentResult(
                        reply_native=fallback_en if _is_english_locale(locale) else None,
                        reply_en=fallback_en,
                        metadata={
                            "story_written": False,
                            "reason": "llm_unavailable",
                            "attempts": attempts,
                        },
                    )
                reply_native, reply_en = await _compose_localized_reply(
                    ctx.llm,
                    locale=locale,
                    instruction=(
                        "Tell the artisan honestly that you could not generate a valid story "
                        "just now and nothing was saved. Ask them to try again or share a "
                        "short detail."
                    ),
                    fallback_en=(
                        "I could not prepare a valid story right now, so nothing was saved. "
                        "Please try again."
                    ),
                )
                return AgentResult(
                    reply_native=reply_native,
                    reply_en=reply_en,
                    metadata={
                        "story_written": False,
                        "reason": "llm_invalid_output",
                        "attempts": attempts,
                    },
                )

            rejection_reasons = _validate_draft(candidate, pool)
            if not rejection_reasons:
                draft = candidate
                break

        if draft is None:
            reply_native, reply_en = await _compose_localized_reply(
                ctx.llm,
                locale=locale,
                instruction=(
                    "Tell the artisan honestly that you could not verify all details in the "
                    "story against their photos or words, so nothing was saved. Ask them "
                    "to share only the verified details they want included."
                ),
                fallback_en=(
                    "I could not verify every detail in the draft against your photos or "
                    "words, so no story was saved. Please share the details you want me "
                    "to include."
                ),
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                metadata={
                    "story_written": False,
                    "reason": "grounding_refused",
                    "attempts": attempts,
                },
            )

        piece_id = UUID(str(ctx.piece["id"]))
        stage_moved: str | None = None
        if stage == "PHOTOS_OK" and ctx.conn is not None:
            moved = pieces.set_stage_unapproved(ctx.conn, artisan_id, piece_id, "STORY_OK")
            if moved is None:
                reply_native, reply_en = await _compose_localized_reply(
                    ctx.llm,
                    locale=locale,
                    instruction=(
                        "Tell the artisan honestly that the piece could not be found, "
                        "so nothing was saved."
                    ),
                    fallback_en="I could not find this piece, so no story was saved.",
                )
                return AgentResult(
                    reply_native=reply_native,
                    reply_en=reply_en,
                    metadata={"story_written": False, "reason": "piece_not_found"},
                )
            stage_moved = "STORY_OK"

        craft_terms = _normalize_craft_terms(draft.craft_terms)
        reply_native_clean = _limit_sentences(draft.reply_native)
        reply_en_clean = _limit_sentences(draft.reply_en)
        return AgentResult(
            reply_native=reply_native_clean,
            reply_en=reply_en_clean,
            piece_updates={
                "story_native": draft.story_native.strip(),
                "story_en": draft.story_en.strip(),
                "craft_terms": craft_terms,
            },
            proposal=None,
            needs=None,
            metadata={
                "story_written": True,
                "stage_moved": stage_moved,
                "attempts": attempts,
                "evidenced_claims": len(evidenced_claims),
            },
        )


def register(
    registry: AgentRegistry,
    *,
    storage: Storage | None = None,
    settings: Settings | None = None,
) -> None:
    """Register the Kahani story agent for Intent.STORY."""
    _ = (storage, settings)
    registry.register(Intent.STORY, KahaniAgent())
