"""Issues as a Graphviz graph: the DOT text, and dot to lay it out or render it; or the same graph as JSON.

  A --blocks--> B          A blocks B            (solid, red)
  P --has sub-issue--> C   C is a sub-issue of P (dashed, blue)
  X --blocks--> B          X is closed, blocked B (grey box, grey link)

Issues are grouped by milestone. A closed issue is drawn only when it blocks an issue drawn.
"""

import json
import subprocess
import sys
from dataclasses import dataclass
from itertools import groupby
from typing import Literal

from .github import Issue, Ref

Kind = Literal["blocks", "sub-issues"]
LINKS = ("blocks", "sub-issues", "both")
GREY = "#8c959f"  # a closed blocker's link, and its box's border
CLOSED = f'fillcolor="#eaeef2" color="{GREY}" fontcolor="#6e7781"'  # a closed blocker's box


@dataclass(frozen=True)
class Edge:
    tail: int
    head: int
    kind: Kind
    closed: bool = False  # tail is a closed blocker


@dataclass(frozen=True)
class EdgeStyle:
    label: str
    color: str
    style: str


STYLES: dict[Kind, EdgeStyle] = {
    "blocks": EdgeStyle("blocks", "#cf222e", "solid"),
    "sub-issues": EdgeStyle("has sub-issue", "#0969da", "dashed"),
}


class GraphvizError(RuntimeError):
    """dot failed; the message is Graphviz's own."""


def ready(issue: Issue) -> bool:
    """Whether the (open) issue can be started: every blocker is closed, or there was none. Sub-issues don't block."""
    return all(b.closed for b in issue.blocked_by)


def closed(issues: list[Issue]) -> dict[int, Ref]:
    """The closed issues that block these, by number."""
    return {b.number: b for i in issues for b in i.blocked_by if b.closed}


def edges(issues: list[Issue], links: str | None = None) -> list[Edge]:
    """The links between these issues and from their closed blockers, not to other open issues;
    links = "blocks" or "sub-issues" keeps only that kind."""
    numbers = {i.number for i in issues}
    out: list[Edge] = []
    for issue in issues:
        out += [Edge(b.number, issue.number, "blocks", b.closed) for b in issue.blocked_by]
        if issue.parent is not None:
            out.append(Edge(issue.parent, issue.number, "sub-issues"))
    return [e for e in out if (e.closed or e.tail in numbers) and (links in (None, "both") or e.kind == links)]


def wrap(text: str, width: int = 30) -> list[str]:
    """dot does not wrap labels: break text into lines of about width characters."""
    lines = [""]
    for word in filter(None, text.split(" ")):
        if not lines[-1]:
            lines[-1] = word
        elif len(lines[-1]) + 1 + len(word) > width:
            lines.append(word)
        else:
            lines[-1] += " " + word
    return lines


def quote(lines: list[str]) -> str:
    """A quoted DOT string: backslashes and quotes escaped, lines joined by \\n."""
    escaped = (line.replace("\\", "\\\\").replace('"', '\\"') for line in lines)
    return '"' + "\\n".join(escaped) + '"'


def node(issue: Issue | Ref) -> str:
    grey = f" {CLOSED}" if isinstance(issue, Ref) and issue.closed else ""
    return f"i{issue.number} [label={quote(wrap(f'#{issue.number} {issue.title}'))} URL={quote([issue.url])}{grey}]"


def rows(group: list[Issue], linked: set[int]) -> list[str]:
    """dot stacks a group's unlinked issues in one column; invisible edges set them in rows of three instead."""
    free = [f"i{i.number}" for i in group if i.number not in linked]
    return [" -> ".join(free[k:k + 3]) + " [style=invis]" for k in range(0, len(free), 3) if len(free[k:k + 3]) > 1]


def view(issues: list[Issue], links: str | None = None) -> tuple[list[Issue], list[Ref], list[Edge]]:
    """What a graph of these issues shows: every issue, or with links set, the issues that kind of link connects;
    the closed issues that block them; the links."""
    es = edges(issues, links)
    linked = {n for e in es for n in (e.tail, e.head)}
    blockers = closed(issues)
    return ([i for i in issues if links is None or i.number in linked],
            [blockers[n] for n in dict.fromkeys(e.tail for e in es if e.closed)],
            es)


def to_dot(issues: list[Issue], links: str | None = None) -> str:
    """DOT of view(issues, links): the closed blockers greyed."""
    shown, greyed, es = view(issues, links)
    linked = {n for e in es for n in (e.tail, e.head)}
    out = [
        "digraph issues {",
        "  rankdir=LR",
        '  node [shape=box style="rounded,filled" fillcolor="#ececff" color="#9370db"'
        ' fontname="Helvetica" fontsize=11]',
        '  edge [fontname="Helvetica" fontsize=10]',
    ]

    def milestone(i: Issue) -> int:
        return i.milestone.number if i.milestone else 0

    # sorted() is stable: issues keep GitHub's order inside their milestone.
    for _, members in groupby(sorted(shown, key=milestone), key=milestone):
        group = list(members)
        m = group[0].milestone
        if m is None:
            out += ["  " + line for line in [*map(node, group), *rows(group, linked)]]
            continue
        out += [
            f"  subgraph cluster_m{m.number} {{",
            f'    label={quote([m.title])} style=filled fillcolor="#ffffde" color="#aaaa33" fontname="Helvetica"',
            *("    " + line for line in [*map(node, group), *rows(group, linked)]),
            "  }",
        ]
    out += ["  " + node(b) for b in greyed]  # outside the milestones: a closed blocker's isn't fetched
    for e in es:
        s = STYLES[e.kind]
        c = GREY if e.closed else s.color
        out.append(f'  i{e.tail} -> i{e.head} [label="{s.label}" color="{c}" fontcolor="{c}" style={s.style}]')
    out.append("}")
    return "\n".join(out) + "\n"


def to_json(slug: str, issues: list[Issue], links: str | None = None, bodies: bool = False) -> str:
    """view(issues, links) as data, not a layout: what the window shows, for scripts and agents. README has the shape."""
    shown, greyed, es = view(issues, links)
    milestones = {i.milestone.number: i.milestone for i in shown if i.milestone}

    def entry(i: Issue) -> dict:
        return {"number": i.number, "title": i.title, "url": i.url, "state": "open", "type": i.type,
                "milestone": i.milestone.number if i.milestone else None,
                "labels": [label.name for label in i.labels], "author": i.author,
                "parent": i.parent, "blocked_by": [b.number for b in i.blocked_by], "ready": ready(i),
                **({"body": i.body} if bodies else {})}

    data = {
        "repo": slug,
        "milestones": [{"number": m.number, "title": m.title} for _, m in sorted(milestones.items())],
        "issues": [*map(entry, shown),
                   *({"number": b.number, "title": b.title, "url": b.url, "state": "closed"} for b in greyed)],
        "edges": [{"from": e.tail, "to": e.head, "kind": e.kind} for e in es],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def render(dot: str, fmt: str) -> bytes:
    """dot's output for the DOT text in format fmt (png, svg, json, ...): Graphviz bundled, see dot.py.

    -I: the child neither imports from the working directory nor reads PYTHON* variables.
    """
    done = subprocess.run([sys.executable, "-I", "-m", "issue_graph.dot", fmt], input=dot.encode(),
                          capture_output=True)
    if done.returncode != 0:
        raise GraphvizError(done.stderr.decode().strip() or f"dot -T{fmt} failed")
    return done.stdout


def layout(dot: str) -> dict:
    """dot's layout of the DOT text: positions plus drawing operations (xdot) as JSON."""
    return json.loads(render(dot, "json"))
