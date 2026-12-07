"""issue-graph: a GitHub repo's open issues and their blocked-by and sub-issue links as a graph.

Opens a window to browse them; with -o renders to a file instead, without a display.
"""

import argparse
import os
import re
import sys
from pathlib import Path

from . import github, graph

FORMATS = {".png": "png", ".svg": "svg", ".dot": "dot"}


def repo(text: str) -> str:
    if text.count("/") != 1 or not all(text.split("/")):
        raise argparse.ArgumentTypeError(f"expected OWNER/REPO, got {text!r}")
    return text


def forwarded_display() -> str | None:
    """The number n of the X socket X<n> that a VS Code dev container forwards from the host, if there is one.

    Dev Containers name it in REMOTE_CONTAINERS_DISPLAY_SOCK.
    """
    sock = Path(os.environ.get("REMOTE_CONTAINERS_DISPLAY_SOCK", ""))
    number = re.fullmatch(r"X(\d+)", sock.name)
    return number[1] if number and sock.is_socket() else None


def has_display() -> bool:
    """Whether the window has a display to open on.

    On Linux, that is DISPLAY, WAYLAND_DISPLAY or a dev container's forwarded X socket, which
    use_forwarded_display() makes the display.
    """
    return (sys.platform != "linux" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
            or forwarded_display() is not None)


def use_forwarded_display() -> None:
    """Set the process up for a dev container's forwarded X socket, if there is one. Call it before Qt starts.

    With DISPLAY and WAYLAND_DISPLAY empty (a container may empty DISPLAY to keep browsers off that display),
    X<n> becomes DISPLAY=:<n>. Child processes inherit it.

    On that display, Qt draws without MIT-SHM (QT_XCB_NO_MITSHM, any value): with it, the window freezes.
    VS Code relays the socket byte for byte, and a relay cannot pass file descriptors. Qt draws through
    MIT-SHM when the X server offers it and a System V segment attaches, as one does when the container
    shares the host's IPC namespace (--ipc=host). Since the server offers MIT-SHM 1.2, Qt then asks it for
    each segment as a file descriptor (ShmCreateSegment). The reply arrives without the descriptor and xcb
    waits for it forever, before the window has drawn anything. Without MIT-SHM, Qt sends the pixels
    through the socket instead. Another display, such as an Xvfb in the container, keeps MIT-SHM.
    """
    number = forwarded_display()
    if number is None:
        return
    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        os.environ["DISPLAY"] = f":{number}"
    display = re.fullmatch(r"(?:unix)?:(\d+)(?:\.\d+)?", os.environ.get("DISPLAY", ""))
    if display and display[1] == number:
        os.environ.setdefault("QT_XCB_NO_MITSHM", "1")


def main() -> int:
    parser = argparse.ArgumentParser(prog="issue-graph", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", nargs="?", type=repo, metavar="OWNER/REPO",
                        help="default: the GitHub repo of the current directory")
    parser.add_argument("-o", "--output", type=Path, metavar="FILE",
                        help="render to FILE (.png, .svg or .dot) instead of opening the window")
    parser.add_argument("--links", choices=graph.LINKS,
                        help="only this kind of link and the issues it connects; both = either kind")
    args = parser.parse_args()
    if args.output and args.output.suffix.lower() not in FORMATS:
        parser.error(f"-o: unknown format {args.output.suffix!r}, use .png, .svg or .dot")
    if not args.output and not has_display():
        parser.error("no display to open the window on; render to a file with -o FILE")

    try:
        slug = args.repo or github.current_repo()
        issues = github.fetch(slug)
        if args.output:
            dot = graph.to_dot(issues, args.links)
            fmt = FORMATS[args.output.suffix.lower()]
            args.output.write_bytes(dot.encode() if fmt == "dot" else graph.render(dot, fmt))
            return 0
        use_forwarded_display()
        from . import ui  # Qt only for the window: rendering to a file needs neither Qt nor a display
        return ui.run(slug, issues, args.links)
    except (github.GhError, graph.GraphvizError) as e:
        print(f"issue-graph: {e}", file=sys.stderr)
        return 1
