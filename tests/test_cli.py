"""The window opens on the X socket a dev container forwards, even when DISPLAY is empty there,
and Qt draws there without MIT-SHM."""

import os
import socket

import pytest

from issue_graph import cli


@pytest.fixture
def linux_without_display(monkeypatch):
    monkeypatch.setattr(cli.sys, "platform", "linux")
    monkeypatch.setenv("DISPLAY", "")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("REMOTE_CONTAINERS_DISPLAY_SOCK", raising=False)
    monkeypatch.delenv("QT_XCB_NO_MITSHM", raising=False)


@pytest.fixture
def x_socket(tmp_path):
    path = tmp_path / "X3"
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(path))
    yield path
    server.close()


def test_forwarded_socket_becomes_the_display(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert cli.has_display()
    assert os.environ["DISPLAY"] == ":3"
    assert os.environ["QT_XCB_NO_MITSHM"] == "1"


def test_no_display_without_a_forwarded_socket(linux_without_display):
    cli.use_forwarded_display()
    assert not cli.has_display()
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_forwarded_path_that_is_no_socket(linux_without_display, monkeypatch, tmp_path):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(tmp_path / "X0"))
    cli.use_forwarded_display()
    assert not cli.has_display()


@pytest.mark.parametrize("display, shm", [(":3", False), (":3.0", False), ("unix:3", False),
                                          (":1", True), (":33", True), ("localhost:3.0", True)])
def test_a_set_display_stays(linux_without_display, monkeypatch, x_socket, display, shm):
    """It keeps MIT-SHM unless it is the forwarded socket."""
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == display
    assert ("QT_XCB_NO_MITSHM" not in os.environ) == shm


def test_wayland_stays(linux_without_display, monkeypatch, x_socket):
    monkeypatch.delenv("DISPLAY")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert "DISPLAY" not in os.environ
    assert "QT_XCB_NO_MITSHM" not in os.environ
