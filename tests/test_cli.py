"""The command line: what -o writes from the issues fetched, and the display the window opens on."""

import os
import re
import socket

import pytest
from helpers import issue

from issue_graph import cli

# Ready: 1 and 4 were never blocked, 3's only blocker is closed. 2 waits on 1.
ISSUES = [issue(1), issue(2, blocked_by=(1,), closed=(9,)), issue(3, closed=(9,)), issue(4, parent=3)]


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
    nodes = re.findall(r"^  (i\d+) \[", (tmp_path / "graph.dot").read_text(), re.MULTILINE)
    assert sorted(nodes) == ["i1", "i3", "i4", "i9"]  # and 9, the closed issue that blocked 3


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
