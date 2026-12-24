"""Finds the section that answers a question, without a model: BM25 over the beginnings of words."""

import math
import re
import tomllib
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from assistant.articles import Section

WORDS = Path(__file__).with_name("words.toml")

# Ukrainian words change at the end, so the last vowels do not count, nor does what is far from the
# beginning. That is crude, and on the questions of the exam a real dictionary was no better.
_ENDING = re.compile("(?<=...)[аеєиіїйоуюяь]+$")
_BEGINNING = 6

# The usual numbers of BM25: how soon a repeated word stops to count, and how much a long section
# has to pay for its length.
_REPEATED, _LENGTH = 1.2, 0.5
_HEADING_COUNTS = 2
# An introduction speaks of everything, and answers little.
_INTRODUCTION_COUNTS = 0.8
# In a longer letter, a part with fewer words says less about what somebody wants.
_ENOUGH_WORDS = 4

# "How to do that: [another instruction]" is where the answer is not.
_ELSEWHERE = re.compile(r"[^\n.?!]*\[[^]]+]\(#KnowledgeBaseArticle/[^)]*\)[^\n.?!]*")

_WORD = re.compile(r"[a-zа-яіїєґ0-9]+(?:['@.-][a-zа-яіїєґ0-9]+)*@?")


@dataclass(frozen=True)
class Found:
    section: Section
    # How much of the question is in it, about 0 to 1.
    score: float


class Index:
    def __init__(self, sections: Sequence[Section]) -> None:
        self._sections = sections
        self._counts = [Counter(_words_of(section)) for section in sections]
        lengths = [counts.total() for counts in self._counts]
        average = sum(lengths) / len(lengths) if lengths else 1
        self._penalties = [
            _REPEATED * (1 - _LENGTH + _LENGTH * length / average) for length in lengths
        ]
        self._rarity = {
            word: self._worth(sum(word in counts for counts in self._counts))
            for word in {word for counts in self._counts for word in counts}
        }

    def _worth(self, sections_with_it: int) -> float:
        """A word that few sections have says more. One that nobody has counts against all."""
        return math.log(
            1 + (len(self._sections) - sections_with_it + 0.5) / (sections_with_it + 0.5)
        )

    def find(self, question: str) -> list[Found]:
        """The best first, and only those that have a word of the question. Every part is looked up
        by itself, because people also write about their holidays and the court on Monday."""
        best: dict[Section, float] = {}
        enough = min(_ENOUGH_WORDS, len(set(beginnings(question))))
        for asked in (set(beginnings(part)) for part in parts(question)):
            says_enough = min(1, len(asked) / enough) if enough else 0
            for section, score in self._scores(asked):
                best[section] = max(says_enough * score, best.get(section, 0))
        return sorted((Found(*each) for each in best.items()), key=lambda found: -found.score)

    def _scores(self, asked: set[str]) -> Iterator[tuple[Section, float]]:
        most = sum(self._rarity.get(word, self._worth(0)) for word in asked) * (_REPEATED + 1) / 2
        for section, counts, penalty in zip(
            self._sections, self._counts, self._penalties, strict=True
        ):
            score = sum(
                self._rarity[word] * counts[word] * (_REPEATED + 1) / (counts[word] + penalty)
                for word in asked & counts.keys()
            )
            if score:
                part = _INTRODUCTION_COUNTS if section.is_introduction else 1
                yield section, part * score / most


def parts(text: str) -> list[str]:
    """Every sentence, and what stands between its commas. Many write a line instead of a sentence,
    but a long line was only broken by the mail program."""
    whole = re.sub(r"(?<=[^\n]{60})\n(?=\S)", " ", text)
    found = []
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", whole):
        clauses = re.split(r"[,;:]\s+|\s+[-–—]\s+", sentence)
        found += [sentence, *clauses] if len(clauses) > 1 else [sentence]
    return found


def _words_of(section: Section) -> list[str]:
    names = [section.title, *[section.heading] * _HEADING_COUNTS]
    return beginnings("\n".join([*names, _ELSEWHERE.sub("", section.text)]))


def beginnings(text: str) -> list[str]:
    """What is compared. Words that mean the same have the same."""
    same, common = _vocabulary()
    words = (word for word in _WORD.findall(_plain(text)) if word not in common)
    return [same.get(beginning, beginning) for beginning in map(_beginning, words)]


def _beginning(word: str) -> str:
    return _ENDING.sub("", word)[:_BEGINNING]


@cache
def _vocabulary() -> tuple[dict[str, str], frozenset[str]]:
    data = tomllib.loads(WORDS.read_text(encoding="utf-8"))
    same: dict[str, str] = {}
    for group in data["same"]:
        first, *others = dict.fromkeys(_beginning(_plain(word)) for word in group)
        for beginning in (first, *others):
            if same.setdefault(beginning, first) != first:
                raise ValueError(f"{WORDS.name}: {beginning}... stands in two groups")
    return same, frozenset(data["common"].split())


def _plain(text: str) -> str:
    return re.sub("[’ʼ`]", "'", text.lower())
