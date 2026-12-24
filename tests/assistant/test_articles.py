"""An article, taken apart."""

from assistant.articles import sections

ARTICLE = """
Для всіх.

## Перше

Текст.

### Дрібніше

Ще текст.

## Порожнє

## Друге ##

```
# це не заголовок
```
"""


def test_an_article_falls_apart_at_its_headings() -> None:
    found = list(sections("kb", "Назва", ARTICLE))
    assert [(each.heading, each.text) for each in found] == [
        ("Назва", "Для всіх."),
        ("Перше", "Текст.\n\n### Дрібніше\n\nЩе текст."),
        ("Друге", "```\n# це не заголовок\n```"),
    ]
    assert [each.is_introduction for each in found] == [True, False, False]


def test_an_article_without_headings_is_one_section() -> None:
    assert [each.text for each in sections("kb", "Назва", "Увесь текст.")] == ["Увесь текст."]
    assert list(sections("kb", "Назва", "")) == []
