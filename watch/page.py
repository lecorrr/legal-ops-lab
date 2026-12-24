"""The page on which colleagues see whether it is them or the server."""

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from string import Template

from watch.history import DAYS
from watch.plan import Check
from watch.states import State
from watch.words import clock, day

_PAGE = Template(Path(__file__).with_name("page.html").read_text(encoding="utf-8"))

_ROW = Template("""<li class="$mood">
<p><span class="name">$name</span> <span class="state">$state</span></p>
<p><span class="days" role="img" aria-label="$label">$days</span>
<span class="part">$part</span></p>
</li>""")


def render(
    checks: Mapping[str, Check],
    states: Mapping[str, State],
    days: Mapping[str, Mapping[date, float]],
    now: datetime,
) -> str:
    shown = [check for check in checks.values() if check.is_public]
    down = [check for check in shown if states[check.id].is_down]
    if down:
        heading = f"Не працює: {', '.join(check.name for check in down)}"
        note = '<p class="note">Адміністратор уже знає.</p>'
    else:
        heading, note = "Усе працює", ""
    return _PAGE.substitute(
        title=f"{escape(heading)} | Fictio",
        heading=escape(heading),
        mood="down" if down else "well",
        note=note,
        rows="\n".join(_row(c, states[c.id], days.get(c.id, {}), now) for c in shown),
        updated=clock(now, now),
    )


def _row(check: Check, state: State, days: Mapping[date, float], now: datetime) -> str:
    last = [day(now) - timedelta(days=back) for back in reversed(range(DAYS))]
    known = [days[each] for each in last if each in days]
    part = _percent(sum(known) / len(known)) if known else ""
    since = clock(state.failing_since or now, now)
    return _ROW.substitute(
        name=escape(check.name),
        mood="is-down" if state.is_down else "",
        state=f"Не працює з {since}" if state.is_down else "Працює",
        label=f"За останні 30 днів працювало {part}" if part else "Ще немає даних",
        days="".join(_day(each, days.get(each)) for each in last),
        part=part,
    )


def _day(each: date, part: float | None) -> str:
    if part is None:
        return f'<span class="none" title="{each:%d.%m}: немає даних"></span>'
    mood = "" if part == 1 else ' class="some"'
    return f'<span{mood} title="{each:%d.%m}: {_percent(part)}"></span>'


def _percent(part: float) -> str:
    """Never 100 when something was wrong."""
    shown = 100.0 if part == 1 else min(round(part * 100, 1), 99.9)
    return f"{shown:g} %".replace(".", ",")
