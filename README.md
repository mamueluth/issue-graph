# issue-graph

A GitHub repo's open issues as a graph: which issue blocks which (red) and
which has which sub-issues (blue, dashed), grouped by milestone. A closed
issue that blocks an open one is drawn grey, with its link: it shows why
the issue was blocked, and that it's free now. GitHub itself shows these
links only per issue, in the sidebar.

## Install

```sh
uv tool install git+https://github.com/mamueluth/issue-graph
```

Needs `gh` (logged in, read access to the repo's issues); Graphviz comes
bundled. github.com only: the blocked-by and sub-issue fields. The window
needs a display. In a VS Code dev container it opens on the X display the
container forwards (`REMOTE_CONTAINERS_DISPLAY_SOCK`), even when `DISPLAY`
is empty there to keep browsers off it. On Linux, the bundled Graphviz and Qt need a few system
libraries and a font: a desktop has them, a bare container does not. On
Debian/Ubuntu:

```sh
sudo apt-get install -y --no-install-recommends fonts-dejavu-core \
  libglib2.0-0 libxrender1 libegl1 libgl1 libfontconfig1 libdbus-1-3 \
  libx11-xcb1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 \
  libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 \
  libxcb-xfixes0 libxcb-xkb1
```

Working on issue-graph itself: `uv tool install --editable .` in a clone,
so code edits apply at once; a new dependency needs the same command
again, with `--force`. `uv run pytest` runs the tests.

## Use

```sh
issue-graph                          # window for the repo of the current directory
issue-graph OWNER/REPO               # window for OWNER/REPO
issue-graph OWNER/REPO -o graph.png  # render to .png, .svg or .dot instead; needs no display
issue-graph OWNER/REPO -o graph.json # the issues and links as data, see JSON below
issue-graph -o - --ready             # the same JSON on stdout: what can be started now
issue-graph --links blocks           # only that kind of link (blocks, sub-issues, both)
issue-graph --ready                  # only the issues to start now: no blocker, or all closed
issue-graph --hide-closed            # leave out the closed blockers drawn grey
issue-graph -o - --body              # JSON: with each issue's body
```

In the window: click an issue to read it, drag to pan, wheel to zoom;
Reset zoom (Ctrl+0) brings the whole graph back in view. In the issue
pane, the blocked-by/blocks/sub-issue links jump to that issue; "open on
GitHub" opens the browser. Refresh (F5) fetches the issues again; both
search lines and the selected issue stay. In an SVG, every issue links to
GitHub.

The left panel filters the graph, in two lines; hover either for the
whole syntax.

- The search line finds issues with any of its words, by close match, in
  the title, body, labels, type, author, milestone or number: `sensr`
  finds "sensor", `fus` finds "fusion", `bug` finds issues labelled bug
  and issues mentioning it.
- The category line narrows by category: `label:[bug, editor] type:[Bug]
  issue:[12]`. A list means either, several categories all of them;
  `-label:[wontfix]` excludes, `no:milestone` means none set. Typing
  offers the categories, then the chosen one's values (issues by their
  title); Enter or Tab takes the highlighted one. A line that doesn't
  parse says why right below it, and the graph keeps its last valid one.

Ticking an author, label, milestone or type below writes it into the
category line; click the Name or Issues header to sort them. *no label*,
on top of the labels, ticks `no:label`, and it and the labels untick each
other; likewise *no milestone* and *no type*. Issues that
don't match are hidden and the rest laid out anew; the issue pane still
lists every link. Reset, the button beside the two lines, clears both.

### JSON

`-o FILE.json` and `-o -` write the graph as data, not a layout: in one
call, a script or an agent gets what the window shows.

```json
{
  "repo": "OWNER/REPO",
  "milestones": [{"number": 1, "title": "v1"}],
  "issues": [
    {"number": 20, "title": "…", "url": "…", "state": "open",
     "type": "Task", "milestone": 1, "labels": ["bug"], "author": "…",
     "parent": null, "blocked_by": [14, 4, 2], "ready": false},
    {"number": 2, "title": "…", "url": "…", "state": "closed"}
  ],
  "edges": [{"from": 2, "to": 20, "kind": "blocks"}]
}
```

- `issues`: the open issues in GitHub's order, then the closed issues that
  block them, which carry only number, title, url and state.
- `ready`: no open blocker. `type`, `milestone` (its number) and `author`
  are `null` when not set. `body` (Markdown) only with `--body`.
- `parent` and `blocked_by` are each issue's own links, also to issues
  left out. `edges` link only the issues listed, from the blocker or the
  parent; `kind` is `blocks` or `sub-issues`.
- `--links`, `--ready` and `--hide-closed` select the issues and edges as
  they select what the graph draws.

## How it works

`gh api graphql` fetches the open issues. Graphviz's `dot` lays the graph
out (`dot -Tjson`), and Qt (PySide6) draws its drawing operations in a
`QGraphicsScene`, which gives zoom, pan and clicking. Files (`-o`) come
straight from `dot`, without Qt; JSON from the issues fetched, without
`dot`. `dot` is the Graphviz that pygraphviz's
wheels bundle, run in a child process: see
[dot.py](src/issue_graph/dot.py) for why.

The search runs on the issues already fetched, without asking GitHub
again; close matches are edit distances (rapidfuzz) to every word of every
issue. Only open issues of the repo are drawn, plus the closed ones that block
them; other closed issues and links to other repos are left out. Only GitHub's relationship fields are links;
"depends on #53" written in an issue's text is not.
