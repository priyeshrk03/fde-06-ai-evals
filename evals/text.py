"""Normalisation helpers shared by graders and the built-in target."""

from __future__ import annotations

import re

STOPWORDS = frozenset(
    """a an and are as at be by can do does for from has have how i if in into is it its me my of on or our
    should so than that the their them then there these this to was we what when where which who why will with
    you your""".split()
)
_CITATION = re.compile(r"\[[A-Za-z]+-\d+(?:#\d+)?\]")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_ARTICLES = re.compile(r"\b(a|an|the)\b")


def strip_citations(text: str) -> str:
    return _CITATION.sub("", text)


def normalize(text: str) -> str:
    text = strip_citations(text or "").lower()
    text = re.sub(r"[\u2010-\u2015]", "-", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = _ARTICLES.sub(" ", text)
    return " ".join(text.split())


def tokens(text: str) -> list[str]:
    return normalize(text).split()


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS]


def numbers(text: str) -> set[str]:
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in _NUMBER.findall(strip_citations(text or ""))}


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", strip_citations(text or "")) if s.strip()]
