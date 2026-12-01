from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher


# Step 1: grouping rules, calibrated on 196 real headlines from eight
# feeds (2026-12-01). Two articles are the same story when they come from
# different outlets, were published within 48 hours, share at least three
# meaningful words including one proper name (the subject: "Anthropic",
# "Vivo", "Apple"), and their titles are moderately similar. The proper
# name rule is what separates "LG prepara robô humanoide para janeiro"
# from "Samsung pode lançar robô humanoide em janeiro".
GROUPING_WINDOW = timedelta(hours=48)
TOKEN_SIMILARITY_THRESHOLD = 0.25
SEQUENCE_SIMILARITY_THRESHOLD = 0.55
MIN_SHARED_TOKENS = 3
MIN_SHARED_NAMES = 1

# Capitalized words too generic to identify the subject of a story.
GENERIC_NAMES = frozenset(
    {"ia", "ai", "ti", "brasil", "brazil", "eua", "governo", "app"}
)

PORTUGUESE_STOPWORDS = frozenset(
    """
    a o as os um uma uns umas de da do das dos em na no nas nos por pela
    pelo pelas pelos para pra com sem sobre entre ate apos e ou mas que
    se ao aos sua seu suas seus ja mais menos como quando onde ser esta
    este isso isto vai vao tem pode podem novo nova novos novas diz
    veja saiba confira agora hoje
    """.split()
)


@dataclass(frozen=True, slots=True)
class StoryCandidate:
    """Minimal data needed to compare one stored article."""

    article_id: int
    story_id: int
    source: str
    title: str
    published_at: datetime | None


def normalize_title(title: str) -> str:
    """Lowercase, remove accents and punctuation."""

    without_accents = (
        unicodedata.normalize("NFKD", title)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )

    return " ".join(re.findall(r"[a-z0-9]+", without_accents))


def title_tokens(title: str) -> frozenset[str]:
    """Meaningful words of a title (no stopwords, no one-letter words)."""

    return frozenset(
        token
        for token in normalize_title(title).split()
        if len(token) > 1 and token not in PORTUGUESE_STOPWORDS
    )


def title_names(title: str) -> frozenset[str]:
    """Capitalized words (proper names, brands, acronyms) of a title."""

    names = set()

    for word in re.findall(r"[^\W_]+", title):
        if not word[0].isupper():
            continue

        normalized = normalize_title(word)

        if (
            len(normalized) > 1
            and normalized not in PORTUGUESE_STOPWORDS
            and normalized not in GENERIC_NAMES
        ):
            names.add(normalized)

    return frozenset(names)


def title_similarity(first: str, second: str) -> tuple[float, float, int]:
    """Return token Jaccard, sequence ratio and shared-token count."""

    first_tokens = title_tokens(first)
    second_tokens = title_tokens(second)
    union = first_tokens | second_tokens
    shared = first_tokens & second_tokens

    jaccard = len(shared) / len(union) if union else 0.0
    sequence = SequenceMatcher(
        None,
        normalize_title(first),
        normalize_title(second),
    ).ratio()

    return jaccard, sequence, len(shared)


def is_same_story(first: str, second: str) -> bool:
    """Decide whether two titles describe the same story."""

    jaccard, sequence, shared = title_similarity(first, second)

    if shared < MIN_SHARED_TOKENS:
        return False

    if len(title_names(first) & title_names(second)) < MIN_SHARED_NAMES:
        return False

    return (
        jaccard >= TOKEN_SIMILARITY_THRESHOLD
        or sequence >= SEQUENCE_SIMILARITY_THRESHOLD
    )


def as_naive_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; compare everything as naive UTC."""

    if value.tzinfo is None:
        return value

    return value.astimezone(timezone.utc).replace(tzinfo=None)


def within_window(
    first: datetime | None,
    second: datetime | None,
) -> bool:
    """True when both dates are known and close enough."""

    if first is None or second is None:
        return False

    return abs(as_naive_utc(first) - as_naive_utc(second)) <= GROUPING_WINDOW


def find_story(
    *,
    source: str,
    title: str,
    published_at: datetime | None,
    candidates: Iterable[StoryCandidate],
) -> int | None:
    """Return the story_id of the best matching article, if any."""

    best_story: int | None = None
    best_score = 0.0

    for candidate in candidates:
        # Step 2: the same outlet never counts as a second report.
        if candidate.source == source:
            continue

        if not within_window(published_at, candidate.published_at):
            continue

        if not is_same_story(title, candidate.title):
            continue

        jaccard, sequence, _ = title_similarity(title, candidate.title)
        score = max(jaccard, sequence)

        if score > best_score:
            best_score = score
            best_story = candidate.story_id

    return best_story
