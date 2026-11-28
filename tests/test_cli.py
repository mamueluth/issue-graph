"""The command line: what -o writes from the issues fetched, and the display the window opens on."""

import json
import os
import re
import socket

import pytest
from helpers import issue, url

from issue_graph import cli

# Ready: 1 and 4 were never blocked, 3's only blocker is closed. 2 waits on 1.
ISSUES = [issue(1, type="Task", milestone="v1", labels=["zh"]), issue(2, blocked_by=(1,), closed=(9,), author=None),
          issue(3, body="Free now.", closed=(9,)), issue(4, parent=3)]


@pytest.fixture
def run(monkeypatch):
    """issue-graph o/r ARGS on the issues above, without gh."""
    monkeypatch.setattr(cli.github, "fetch", lambda slug, closed=True: ISSUES)

    def run(*args: str) -> int:
        monkeypatch.setattr(cli.sys, "argv", ["issue-graph", "o/r", *args])
        return cli.main()
    return run


def test_ready_leaves_out_the_blocked(run, tmp_path):
    assert run("-o", str(tmp_path / "graph.dot"), "--ready") == 0
    nodes = re.findall(r"^\s+(i\d+) \[", (tmp_path / "graph.dot").read_text(), re.MULTILINE)
    assert sorted(nodes) == ["i1", "i3", "i4", "i9"]  # and 9, the closed issue that blocked 3


def test_json_holds_the_issues_and_links(run, capsys, tmp_path):
    assert run("-o", "-") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["repo"] == "o/r"
    assert data["milestones"] == [{"number": 1, "title": "v1"}]
    issues = {i["number"]: i for i in data["issues"]}
    for i in ISSUES:
        assert issues.pop(i.number) == {
            "number": i.number, "title": i.title, "url": i.url, "state": "open", "type": i.type,
            "milestone": i.milestone and i.milestone.number, "labels": [label.name for label in i.labels],
            "author": i.author, "parent": i.parent, "blocked_by": [b.number for b in i.blocked_by],
            "ready": i.number != 2}
    assert issues == {9: {"number": 9, "title": "Issue 9", "url": url(9), "state": "closed"}}
    assert [(e["from"], e["to"], e["kind"]) for e in data["edges"]] == [
        (1, 2, "blocks"), (9, 2, "blocks"), (9, 3, "blocks"), (3, 4, "sub-issues")]
    assert run("-o", str(tmp_path / "graph.json")) == 0
    assert json.loads((tmp_path / "graph.json").read_text()) == data


def test_json_filtered_and_with_bodies(run, capsys):
    assert run("-o", "-", "--ready", "--links", "blocks", "--body") == 0
    data = json.loads(capsys.readouterr().out)
    assert [(i["number"], i["state"], i.get("body")) for i in data["issues"]] == [(3, "open", "Free now."),
                                                                                  (9, "closed", None)]
    assert data["edges"] == [{"from": 9, "to": 3, "kind": "blocks"}]


# The window opens on the X socket a dev container forwards, even when DISPLAY is empty there.


@pytest.fixture
def linux_without_display(monkeypatch):
    monkeypatch.setattr(cli.sys, "platform", "linux")
    monkeypatch.setenv("DISPLAY", "")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("REMOTE_CONTAINERS_DISPLAY_SOCK", raising=False)


@pytest.fixture
def x_socket(tmp_path):
    path = tmp_path / "X3"
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(path))
    yield path
    server.close()


def test_forwarded_socket_becomes_the_display(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    assert cli.has_display()
    assert os.environ["DISPLAY"] == ":3"


def test_no_display_without_a_forwarded_socket(linux_without_display):
    assert not cli.has_display()


def test_forwarded_path_that_is_no_socket(linux_without_display, monkeypatch, tmp_path):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(tmp_path / "X0"))
    assert not cli.has_display()
    assert os.environ["DISPLAY"] == ""


def test_a_set_display_stays(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("DISPLAY", ":1")
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    assert cli.has_display()
    assert os.environ["DISPLAY"] == ":1"
