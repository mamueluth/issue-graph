from issue_graph.github import Issue, Label, Milestone, Ref


def url(number):
    return f"https://github.com/o/r/issues/{number}"


def issue(number, title=None, body="", author="ann", type=None, milestone=None, labels=(), parent=None, blocked_by=(),
          closed=()):
    """An open issue of o/r. blocked_by and closed: the numbers of its open and of its closed blockers."""
    refs = tuple(Ref(n, f"Issue {n}", url(n), n in closed) for n in (*blocked_by, *closed))
    return Issue(number=number, title=f"Issue {number}" if title is None else title, body=body, url=url(number),
                 author=author, type=type, milestone=Milestone(1, milestone) if milestone else None,
                 labels=tuple(Label(name, "ededed") for name in labels), parent=parent, blocked_by=refs)
