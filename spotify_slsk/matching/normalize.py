"""Text normalisation shared by the matchers.

Everything here is used by both the slskd search-phase matcher
(`matching.candidates`, strict, judges a peer's file *name*) and the
local-phase matcher (`matching.tracks`, judges a file's *tags* against a DB
row): accent/punctuation folding, artist-credit splitting, and the version
keywords that make a recording a different version.

The two phases keep their own scoring on purpose (strict rules vs difflib
similarity) - see `matching/__init__.py`.
"""
import re
import unicodedata

# Neutral release words: not required when matching the expected title.
NEUTRAL_TITLE_WORDS = frozenset({
    "original", "extended", "radio", "album", "single", "mix", "edit",
    "version", "remastered", "remaster", "mono", "stereo", "and",
})


# An artist matched with spaces removed ("FormatB" for "Format:B") must be at
# least this long, so short names can't hide inside other words.
MIN_COMPACT_ARTIST_LEN = 6


FEAT_RE = re.compile(
    r"[\(\[]\s*(?:feat|ft|featuring)\b[^\)\]]*[\)\]]"
    r"|\b(?:feat|ft|featuring)\b.*?(?=\s[-–—]\s|[\(\[]|$)",
    re.IGNORECASE,
)
BRACKETS_RE = re.compile(r"[\(\[\{][^\)\]\}]*[\)\]\}]")
# Credit separators. A bare "/" is part of names (AC/DC, Tri/xon); only a
# spaced " / " or the fullwidth "／" separates. "x" may be the Cyrillic "х"
# or "×" ("MEDUZA х Becky Hill").
ARTIST_SPLIT_RE = re.compile(
    r"\s*(?:,|;|&|／|\bfeat\b\.?|\bft\b\.?|\bfeaturing\b"
    r"|\s+/\s+|\s+[xх×]\s+|\s+vs\b\.?|\s+with\s+|\s+and\s+)\s*",
    re.IGNORECASE,
)


# Release-site watermarks glued onto titles and filenames: "Get Down
# (Extended Mix)www.electronicfresh.com", "[www.site.com]", " - site.ru".
# A domain needs "www." or a known TLD with no space before the dot, so
# "Mr. Brightside", "U.N.I.T.Y.", "Vol. 2" and "5.5" are left alone.
_DOMAIN = (
    r"(?:https?://)?(?:www\.[\w-]+(?:\.[\w-]+)+"
    r"|[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|ru|info|io|biz|pro)\b)"
)
WEB_NOISE_RE = re.compile(
    rf"\s*[\[\(\{{]\s*{_DOMAIN}\s*[\]\)\}}]|(?:\s+[-–—])?\s*{_DOMAIN}",
    re.IGNORECASE,
)


def strip_web_noise(text: str | None) -> str:
    """Drop website watermarks from a title or filename stem."""
    return WEB_NOISE_RE.sub("", text or "").strip()


# Letters NFKD leaves alone ("JØRD" is spelled "JoRD" by peers).
_UNDECOMPOSABLE = str.maketrans({
    "Ø": "O", "ø": "o", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe",
    "ß": "ss", "Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "Þ": "Th", "þ": "th",
})


def fold(text: str | None) -> str:
    """Lowercase, strip accents, collapse every non-alphanumeric run to a
    space, and spell "rmx" as "remix"."""
    t = unicodedata.normalize("NFKD", (text or "").translate(_UNDECOMPOSABLE))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return " ".join("remix" if w == "rmx" else w for w in re.findall(r"[^\W_]+", t))


def expected_title_tokens(title: str | None) -> set[str]:
    """Words a file must contain to be this title. Featured artists, neutral
    release words and bare numbers (years) are not required."""
    folded = fold(FEAT_RE.sub(" ", title or "")).split()
    core = {t for t in folded if t not in NEUTRAL_TITLE_WORDS and not t.isdigit()}
    return core or {t for t in folded if not t.isdigit()} or set(folded)


# Disambiguators that tag sites and Discogs append to an artist name:
# "HILLS (US)", "Ajna [BE]", "Dominus (2)". Only 2-3 letters or a small
# number, so real bracketed credits ("(feat. X)", "(VIP)") are untouched.
ARTIST_DISAMBIGUATOR_RE = re.compile(r"\s*[\(\[](?:[^\W\d_]{2,3}|\d{1,2})[\)\]]")


def credited_names(artist_str: str | None) -> list[str]:
    """The full credit plus each credited artist, folded, "The " dropped
    along with any "(US)"-style disambiguator."""
    artist_str = ARTIST_DISAMBIGUATOR_RE.sub("", artist_str or "")
    names = []
    for part in [artist_str] + ARTIST_SPLIT_RE.split(artist_str):
        name = fold(part)
        if name.startswith("the "):
            name = name[4:]
        if name and name not in names:
            names.append(name)
    return names


def artist_in(name: str, folded_text: str) -> bool:
    """Whole-name match: the artist's words as a contiguous run, never a
    single shared word ("kris m" is not in "kris kross")."""
    if f" {name} " in f" {folded_text} ":
        return True
    compact = name.replace(" ", "")
    return len(compact) >= MIN_COMPACT_ARTIST_LEN and compact in folded_text.replace(" ", "")


# Words that make a recording a *different* version. Compared as a set on both
# sides, so "Dustup (Original Mix)" can't stand in for "Dustup (Mefjus Remix)"
# and vice versa. Neutral variants (original/extended mix, radio edit,
# remastered, album version) are deliberately absent — `version_tier` ranks
# those instead.
VERSION_KEYWORDS = (
    "remix", "dub", "vip", "club mix", "live", "acoustic", "unplugged",
    "instrumental", "karaoke", "cover", "sped up", "slowed", "nightcore", "8d",
    "bootleg", "rework", "remake", "reedit", "flip", "mashup", "acapella",
    "hotmix", "megamix",
)
_VERSION_WORDS = frozenset(w for kw in VERSION_KEYWORDS for w in kw.split())
# "<word> Mix" / "<word> Edit" is a named version ("Kris M Edit", "Strings
# Mix") unless the word is one of these neutral qualifiers.
_NEUTRAL_QUALIFIERS = frozenset({
    "original", "extended", "radio", "album", "single", "short", "clean",
    "explicit", "main", "full", "long",
})


def version_keywords(text: str | None, artist: str = "") -> frozenset[str]:
    """Version keywords in `text`, ignoring words of the credited artists
    (so an artist called "Dub FX" doesn't make every file a dub)."""
    t = " " + fold(text) + " "
    for name in credited_names(artist):
        t = t.replace(f" {name} ", " ")
    found = {kw for kw in VERSION_KEYWORDS if f" {kw} " in t}
    for word, kind in re.findall(r"(?<= )(\w+) (mix|edit)(?= )", t):
        if word not in _NEUTRAL_QUALIFIERS and word not in _VERSION_WORDS:
            found.add(f"named {kind}")
    return frozenset(found)


def has_version_marker(text: str) -> str | None:
    found = version_keywords(text)
    return next((kw for kw in VERSION_KEYWORDS if kw in found), None)


# "<X> Remix" and friends: the words before the last of these name who made
# the version. Words in _CREDIT_FILLER around the name are not part of it
# ("Super Flu Extended Remix", "Noisia VIP Mix", "Gabe's Remix").
_CREDIT_KWS = frozenset({"remix", "mix", "edit", "rework", "vip", "dub"})
_CREDIT_FILLER = _NEUTRAL_QUALIFIERS | _VERSION_WORDS | {"s"}
_SEGMENT_SPLIT_RE = re.compile(r"\s+[-–—]\s+")
_CREDIT_SEP_RE = re.compile(r" (?:and|x|vs|with) ")


def _title_core(title: str) -> set[str]:
    """Folded words of a title before its first " - " or bracket."""
    head = re.split(r"\s+[-–—]\s+|[\(\[\{]", FEAT_RE.sub(" ", title or ""), maxsplit=1)[0]
    return set(fold(head).split())


def version_credits(text: str | None, title: str = "") -> list[frozenset[str]]:
    """Who made each named version in `text`, one set of folded names per
    bracket or " - " segment: "(Walker & Royce Remix)" -> {walker, royce}.
    In an unbracketed segment the leading words of `title`'s core and track
    numbers are dropped, so "Heart To Find Kris M Remix" credits Kris M.
    Segments that name nobody ("(Original Mix)", "- Dub") are left out."""
    core = _title_core(title)
    text = ARTIST_DISAMBIGUATOR_RE.sub("", FEAT_RE.sub(" ", text or ""))
    segments = [(m[1:-1], False) for m in BRACKETS_RE.findall(text)] + [
        (seg, True) for seg in _SEGMENT_SPLIT_RE.split(BRACKETS_RE.sub(" - ", text))
    ]
    credits = []
    for seg, bare in segments:
        words = fold(re.sub(r"[&,;+]", " and ", seg)).split()
        hits = [i for i, w in enumerate(words) if w in _CREDIT_KWS]
        if not hits:
            continue
        words = words[:hits[-1]]
        while words and (words[-1] in _CREDIT_FILLER or words[-1].isdigit()):
            words.pop()
        while words and (
            words[0] in _NEUTRAL_QUALIFIERS or words[0].isdigit() or (bare and words[0] in core)
        ):
            words.pop(0)
        names = frozenset(n for n in _CREDIT_SEP_RE.split(" ".join(words)) if n)
        if names:
            credits.append(names)
    return credits


def remixer_mismatch(expected_title: str, file_title: str) -> bool:
    """True when both sides name who made the version and the file does not
    name exactly the expected people: each expected segment's set must be a
    segment of the file ("- Gabe Remix - Dave Edit"), or all of them together
    one segment. Whole names: "Gabe" is not "Gabe Gurnsey". A side that names
    nobody gives no verdict."""
    expected = version_credits(expected_title, expected_title)
    found = version_credits(file_title, expected_title)
    if not expected or not found:
        return False
    return not (all(e in found for e in expected) or frozenset().union(*expected) in found)


def version_mismatch(expected_title: str, file_title: str, artist: str = "") -> bool:
    """True when the two sides declare different sets of version keywords,
    or name different remixers (`remixer_mismatch`). Expected side first."""
    return (
        version_keywords(expected_title, artist) != version_keywords(file_title, artist)
        or remixer_mismatch(expected_title, file_title)
    )


# DJ-oriented version preference. Lower = more preferred. Extended Mix is the
# DJ-friendly long cut; Original Mix is the producer's studio version; everything
# else (radio edits, plain titles) is the fallback. Note: this is intentionally
# orthogonal to `VERSION_KEYWORDS` / `version_mismatch` — those reject *wrong*
# versions (e.g. Live when expecting Studio); this only ranks compatible ones.
def version_tier(text: str) -> int:
    t = (text or "").lower().replace("_", " ")  # "body_work_(extended_mix)"
    if re.search(r"\bextended\b", t):  # "(Extended)", "Extended Mix", "Extended Remix"
        return 0
    if re.search(r"\boriginal\s+(mix|version)\b", t):
        return 1
    return 2
