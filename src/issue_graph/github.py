"""Fetch a repo's open issues and their links through the gh CLI."""

import json
import subprocess
from dataclasses import dataclass

# One paginated GraphQL query, a second or two. parent and blockedBy are
# github.com's issue relationship fields. A blocker's state and title come
# along: a closed one is drawn, though it isn't among the open issues.
QUERY = """
query($owner: String!, $repo: String!, $endCursor: String) {
  repository(owner: $owner, name: $repo) {
    issues(states: OPEN, first: 100, after: $endCursor) {
      nodes {
        number title body url
        author { login }
        issueType { name }
        milestone { number title }
        labels(first: 20) { nodes { name color } }
        parent { number repository { nameWithOwner } }
        blockedBy(first: 50) { nodes { number title url state repository { nameWithOwner } } }
      }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""


class GhError(RuntimeError):
    """gh is missing or a gh call failed; the message is gh's own."""


@dataclass(frozen=True)
class Label:
    name: str
    color: str  # hex as GitHub sends it, without "#"


@dataclass(frozen=True)
class Milestone:
    number: int
    title: str


@dataclass(frozen=True)
class Ref:
    """A blocker: an issue of this repo, open or closed."""
    number: int
    title: str
    url: str
    closed: bool


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    body: str  # Markdown
    url: str
    author: str | None  # login; None for a deleted account
    type: str | None  # Bug, Feature, ... if the repo uses issue types
    milestone: Milestone | None
    labels: tuple[Label, ...]
    # Links within this repo only: links to other repos are dropped when fetching.
    parent: int | None  # an open issue; a closed parent is dropped
    blocked_by: tuple[Ref, ...]  # open and closed, unless fetched without closed ones


def gh(*args: str) -> str:
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise GhError("gh not found: install the GitHub CLI and run `gh auth login`") from None
    if done.returncode != 0:
        raise GhError(done.stderr.strip() or f"gh {args[0]} failed")
    return done.stdout


def current_repo() -> str:
    """OWNER/REPO of the git repo in the working directory, resolved the way gh itself does."""
    return gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner").strip()


def fetch(slug: str, closed: bool = True) -> list[Issue]:
    """Every open issue of OWNER/REPO, in GitHub's order. closed=False drops the closed blockers too."""
    owner, repo = slug.split("/")
    pages = json.loads(gh("api", "graphql", "--paginate", "--slurp",
                          "-f", f"owner={owner}", "-f", f"repo={repo}", "-f", f"query={QUERY}"))
    nodes = [n for page in pages for n in page["data"]["repository"]["issues"]["nodes"]]
    open_numbers = {n["number"] for n in nodes}

    def here(ref: dict | None) -> bool:
        return ref is not None and ref["repository"]["nameWithOwner"].lower() == slug.lower()

    def parent(ref: dict | None) -> int | None:
        return ref["number"] if here(ref) and ref["number"] in open_numbers else None

    def blockers(refs: list[dict]) -> tuple[Ref, ...]:
        found = (Ref(r["number"], r["title"], r["url"], closed=r["state"] == "CLOSED") for r in refs if here(r))
        return tuple(r for r in found if closed or not r.closed)

    return [
        Issue(
            number=n["number"],
            title=n["title"],
            body=n["body"],
            url=n["url"],
            author=n["author"]["login"] if n["author"] else None,
            type=n["issueType"]["name"] if n["issueType"] else None,
            milestone=Milestone(**n["milestone"]) if n["milestone"] else None,
            labels=tuple(Label(**label) for label in n["labels"]["nodes"]),
            parent=parent(n["parent"]),
            blocked_by=blockers(n["blockedBy"]["nodes"]),
        )
        for n in nodes
    ]
