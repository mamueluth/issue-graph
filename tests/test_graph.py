"""Graphviz comes bundled with pygraphviz: the window's layout and -o's files need no Graphviz install."""

import pytest

from issue_graph import graph
from issue_graph.github import Issue, Milestone, Ref


def url(number):
    return f"https://github.com/o/r/issues/{number}"


def issue(number, milestone=None, parent=None, blocked_by=(), closed=()):
    """blocked_by and closed: the numbers of open and of closed blockers."""
    refs = tuple(Ref(n, f"Issue {n}", url(n), n in closed) for n in (*blocked_by, *closed))
    return Issue(number=number, title=f"Issue {number}", body="", url=url(number),
                 author="ann", type=None, milestone=Milestone(1, milestone) if milestone else None, labels=(),
                 parent=parent, blocked_by=refs)


ISSUES = [issue(1, milestone="v1"), issue(2, parent=1, blocked_by=(1,), closed=(9,))]
DOT = graph.to_dot(ISSUES)


def test_layout_has_what_the_window_draws():
    layout = graph.layout(DOT)
    assert layout["_subgraph_cnt"] == 1  # the milestone box
    nodes = layout["objects"][layout["_subgraph_cnt"]:]
    assert sorted(n["name"] for n in nodes) == ["i1", "i2", "i9"]
    assert all(n["_draw_"] and n["_ldraw_"] for n in nodes)
    assert len(layout["edges"]) == 3  # blocks, has sub-issue, and the closed 9 blocks 2


def test_a_closed_blocker_is_drawn_greyed():
    lines = [line.strip() for line in DOT.splitlines()]
    assert f'i9 [label="#9 Issue 9" URL="{url(9)}" {graph.CLOSED}]' in lines
    assert f'i9 -> i2 [label="blocks" color="{graph.GREY}" fontcolor="{graph.GREY}" style=solid]' in lines
    assert not any(line.startswith("i1 [") and graph.CLOSED in line for line in lines)  # open issues aren't
    assert "i9" not in graph.to_dot(ISSUES, "sub-issues")  # drawn only with its link


def test_files():
    assert graph.render(DOT, "png").startswith(b"\x89PNG")
    assert b'href="https://github.com/o/r/issues/2"' in graph.render(DOT, "svg")


def test_a_graphviz_error_is_graphvizs_message():
    with pytest.raises(graph.GraphvizError, match="syntax error"):
        graph.render("digraph { a -> }", "json")
