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


def test_has_display_only_looks(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    assert cli.has_display()
    assert os.environ["DISPLAY"] == ""
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_forwarded_socket_becomes_the_display_without_shm(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == ":3"
    assert os.environ["QT_XCB_NO_MITSHM"] == "1"


def test_no_display_without_a_forwarded_socket(linux_without_display):
    assert not cli.has_display()
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == ""
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_forwarded_path_that_is_no_socket(linux_without_display, monkeypatch, tmp_path):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(tmp_path / "X0"))
    assert not cli.has_display()
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == ""


@pytest.mark.parametrize("display", [":3", ":3.0", "unix:3"])
def test_set_display_on_the_forwarded_socket_draws_without_shm(linux_without_display, monkeypatch, x_socket,
                                                               display):
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == display
    assert os.environ["QT_XCB_NO_MITSHM"] == "1"


@pytest.mark.parametrize("display", [":1", ":33", "localhost:3.0"])
def test_another_display_stays_with_shm(linux_without_display, monkeypatch, x_socket, display):
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == display
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_wayland_stays(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.use_forwarded_display()
    assert os.environ["DISPLAY"] == ""
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_display_without_a_forwarded_socket_stays_with_shm(linux_without_display, monkeypatch):
    monkeypatch.setenv("DISPLAY", ":3")
    cli.use_forwarded_display()
    assert "QT_XCB_NO_MITSHM" not in os.environ
