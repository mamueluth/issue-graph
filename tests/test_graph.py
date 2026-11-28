"""Graphviz comes bundled with pygraphviz: the window's layout and -o's files need no Graphviz install."""

import pytest
from helpers import issue, url

from issue_graph import graph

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


@pytest.mark.parametrize("blocked, ready", [
    (issue(3), True),  # never blocked
    (issue(3, closed=(9, 7)), True),  # every blocker closed
    (issue(3, parent=1), True),  # a sub-issue isn't blocked by its parent
    (issue(3, blocked_by=(1,), closed=(9,)), False),  # one blocker open
])
def test_ready_means_no_open_blocker(blocked, ready):
    assert graph.ready(blocked) == ready


def test_files():
    assert graph.render(DOT, "png").startswith(b"\x89PNG")
    assert b'href="https://github.com/o/r/issues/2"' in graph.render(DOT, "svg")


def test_a_graphviz_error_is_graphvizs_message():
    with pytest.raises(graph.GraphvizError, match="syntax error"):
        graph.render("digraph { a -> }", "json")
