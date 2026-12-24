"""Decides what to answer: which section, in whose words, or that nobody has written it down yet."""

from collections.abc import Sequence
from dataclasses import dataclass

from assistant.articles import Section
from assistant.model import PROMPT_VERSION, Model, ModelError
from assistant.search import Index

# With less of the question in the best section it is better to say "I do not know". The exam would
# also allow a little less, but then small talk about the court on Monday finds something, and one
# question too many for a person is better than a wrong answer.
ENOUGH = 0.4
# From here on six of seven answers are right. Below it every second one is, and the letter says so.
SURE = 0.5
# So much has to be there to be worth a look.
WORTH_A_LOOK = 0.2
MOST_LINKS = 2

# All instructions together have some 23 000 characters, so a model can read them all. That matters:
# for one in six of the questions that it was not tuned for, the search does not have the right
# section among its first twelve. When there is more to read, the likeliest have to do.
ROOM_FOR_SECTIONS = 30_000


@dataclass(frozen=True)
class Verdict:
    # None when there is no answer in the instructions.
    section: Section | None
    also: tuple[Section, ...] = ()
    is_sure: bool = True
    # The model's own words, if they passed the check.
    words: str = ""
    # For the log and the exam: the model and its prompt, if one was asked, and how long it took.
    asked: str = "search alone"
    seconds: float = 0


def consider(question: str, sections: Sequence[Section], model: Model | None) -> Verdict:
    found = Index(sections).find(question)
    if model:
        try:
            return _with_model(question, sections, model, [each.section for each in found])
        except ModelError as error:
            print(f"{model.name} does not help, the search answers alone: {error}", flush=True)
    near = [each.section for each in found if each.score >= WORTH_A_LOOK]
    if found and found[0].score >= ENOUGH:
        also = tuple(near[1 : MOST_LINKS + 1])
        return Verdict(found[0].section, also, is_sure=found[0].score >= SURE)
    return Verdict(None, tuple(near[:MOST_LINKS]))


def _with_model(
    question: str, sections: Sequence[Section], model: Model, likely: Sequence[Section]
) -> Verdict:
    said = model.answer(question, _for_the_model(sections, likely))
    others = [section for section in likely if section != said.section][:MOST_LINKS]
    asked = f"{model.name}, prompt {PROMPT_VERSION}"
    return Verdict(said.section, tuple(others), words=said.words, asked=asked, seconds=said.seconds)


def _for_the_model(sections: Sequence[Section], likely: Sequence[Section]) -> list[Section]:
    """In their usual order. Ollama does not read again what is the same as the last time."""
    chosen, room = set[Section](), ROOM_FOR_SECTIONS
    for section in dict.fromkeys([*likely, *sections]):
        if len(section.text) <= room:
            chosen.add(section)
            room -= len(section.text)
    return [section for section in sections if section in chosen]
