"""Asks the questions in questions.toml, and counts. The numbers say how good the assistant is with
the instructions as they are now, and which change has made it better."""

import tomllib
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from assistant.answers import MOST_LINKS, Verdict, consider
from assistant.articles import Section
from assistant.model import Model

QUESTIONS = Path(__file__).with_name("questions.toml")


@dataclass(frozen=True)
class Asked:
    text: str
    # Empty when the instructions have no answer.
    answers: frozenset[str]
    verdict: Verdict

    @property
    def place(self) -> str:
        return place(self.verdict.section) if self.verdict.section else ""

    @property
    def is_right(self) -> bool:
        return self.place in self.answers if self.answers else not self.place

    @property
    def is_in_the_letter(self) -> bool:
        """The right section, or at least a link to it."""
        links = {place(section) for section in self.verdict.also[:MOST_LINKS]}
        return bool(self.answers & {self.place, *links})


@dataclass(frozen=True)
class Result:
    asked: Sequence[Asked]

    @property
    def known(self) -> list[Asked]:
        return [each for each in self.asked if each.answers]

    @property
    def unknown(self) -> list[Asked]:
        return [each for each in self.asked if not each.answers]

    def lines(self) -> Iterator[str]:
        """What was asked, how it went, and every mistake."""
        yield self.asked[0].verdict.asked
        yield _row("the right section", (each.is_right for each in self.known))
        yield _row("  or at least a link to it", (each.is_in_the_letter for each in self.known))
        yield _row("says that it does not know", (each.is_right for each in self.unknown))
        times = [each.verdict.seconds for each in self.asked]
        if any(times):
            found = [each for each in self.known if each.place]
            yield _row("in its own words, all true", (bool(each.verdict.words) for each in found))
            yield f"seconds: {median(times):.1f} as a rule, {max(times):.1f} at most"
        for each in self.asked:
            if not each.is_right:
                question = " ".join(each.text.split())
                yield f"  {question:.60} => {each.place or 'does not know'}"


def place(section: Section) -> str:
    """As in questions.toml, where articles have the names of their files without hyphens."""
    return f"{section.article.removeprefix('kb')}#{section.heading}"


def questions(part: str) -> Iterator[tuple[str, frozenset[str]]]:
    """Each with the places that answer it, or none."""
    for question in tomllib.loads(QUESTIONS.read_text(encoding="utf-8"))[part]:
        answers = frozenset(_without_hyphens(each) for each in question.get("answer", []))
        yield question["text"], answers


def hold(sections: Sequence[Section], model: Model | None, part: str) -> Result:
    return Result(
        [Asked(text, answers, consider(text, sections, model)) for text, answers in questions(part)]
    )


def _without_hyphens(answer: str) -> str:
    article, _, heading = answer.partition("#")
    return f"{article.replace('-', '')}#{heading}"


def _row(name: str, answers: Iterable[bool]) -> str:
    """With the interval in which the true share is likely to be. With few questions it is wide."""
    each = list(answers)
    if not each:
        return f"{name:28}none"
    low, high = wilson_interval(sum(each), len(each))
    share = f"{sum(each) / len(each):.0%}, likely {low:.0%} to {high:.0%}"
    return f"{name:28}{sum(each)} of {len(each)}: {share}"


def wilson_interval(passed: int, total: int, z: float = 1.96) -> tuple[float, float]:
    share = passed / total
    denominator = 1 + z * z / total
    centre = (share + z * z / (2 * total)) / denominator
    half = z * ((share * (1 - share) / total + z * z / (4 * total * total)) ** 0.5) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)
