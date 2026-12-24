"""What the editor of the CRM writes, and what mail programs send."""

import pytest

from assistant.markdown import from_html


@pytest.mark.parametrize(
    ("html", "markdown"),
    [
        ("<h2>Кава</h2><p>Миють <b>щодня</b>.</p>", "## Кава\n\nМиють щодня."),
        ("<p>Раз.</p><h1>Два</h1>\n<p>Три.</p>", "Раз.\n\n## Два\n\nТри."),
        ("<ul><li>одне</li><li>друге</li></ul><p>Далі</p>", "- одне\n- друге\n\nДалі"),
        ("<ol><li><p>одне</p></li></ol>", "- одне"),
        ("рядок<br>ще&nbsp;один &lt;b&gt;", "рядок\nще один <b>"),
        ("<table><tr><td>Порт</td><td>993</td></tr></table>", "Порт 993"),
        ("<head><title>Лист</title></head><style>p {}</style>текст", "текст"),
        ("</style>не закрито <p>нічого", "не закрито\nнічого"),
        ("", ""),
    ],
)
def test_the_text_and_its_headings_stay(html: str, markdown: str) -> None:
    assert from_html(html) == markdown
