"""fetch keeps the closed issues that block open ones, and drops links to other repos."""

import json

from issue_graph import github
from issue_graph.github import Ref


def ref(number, state="OPEN", repo="o/r"):
    return {"number": number, "title": f"Issue {number}", "url": f"https://github.com/{repo}/issues/{number}",
            "state": state, "repository": {"nameWithOwner": repo}}


def node(number, parent=None, blocked_by=()):
    return {"number": number, "title": f"Issue {number}", "body": "", "url": f"https://github.com/o/r/issues/{number}",
            "author": {"login": "ann"}, "issueType": None, "milestone": None, "labels": {"nodes": []},
            "parent": parent, "blockedBy": {"nodes": list(blocked_by)}}


PAGE = {"data": {"repository": {"issues": {"nodes": [
    node(1),
    node(2, parent=ref(1), blocked_by=[ref(1), ref(9, "CLOSED"), ref(5, repo="o/other")]),
    node(3, parent=ref(8)),  # 8 is closed: not among the open issues
]}}}}


def test_closed_blockers_stay_and_other_repos_go(monkeypatch):
    monkeypatch.setattr(github, "gh", lambda *args: json.dumps([PAGE]))
    _, two, three = github.fetch("O/R")  # the repo's name in any case
    assert two.blocked_by == (Ref(1, "Issue 1", "https://github.com/o/r/issues/1", closed=False),
                              Ref(9, "Issue 9", "https://github.com/o/r/issues/9", closed=True))
    assert two.parent == 1
    assert three.parent is None
    assert [b.number for b in github.fetch("o/r", closed=False)[1].blocked_by] == [1]
