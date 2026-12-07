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


def test_no_shm_on_the_display_has_display_set(linux_without_display, monkeypatch, x_socket):
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    assert cli.has_display()
    cli.no_shm_on_forwarded_display()
    assert os.environ["QT_XCB_NO_MITSHM"] == "1"


@pytest.mark.parametrize("display", [":3", ":3.0", "unix:3"])
def test_no_shm_on_the_forwarded_display(linux_without_display, monkeypatch, x_socket, display):
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.no_shm_on_forwarded_display()
    assert os.environ["QT_XCB_NO_MITSHM"] == "1"


@pytest.mark.parametrize("display", [":1", ":33", "localhost:3.0"])
def test_shm_stays_on_another_display(linux_without_display, monkeypatch, x_socket, display):
    monkeypatch.setenv("DISPLAY", display)
    monkeypatch.setenv("REMOTE_CONTAINERS_DISPLAY_SOCK", str(x_socket))
    cli.no_shm_on_forwarded_display()
    assert "QT_XCB_NO_MITSHM" not in os.environ


def test_shm_stays_without_a_forwarded_socket(linux_without_display, monkeypatch):
    monkeypatch.setenv("DISPLAY", ":3")
    cli.no_shm_on_forwarded_display()
    assert "QT_XCB_NO_MITSHM" not in os.environ
