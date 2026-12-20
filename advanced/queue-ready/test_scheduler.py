from scheduler import dispatch


def test_merge():
    tasks = {"deploy": {"test"}, "test": {"build"}, "docs": set()}
    assert dispatch(tasks, {"build"}, set()) == ["test", "docs"]


def test_hotfix():
    assert dispatch({"push": {"lint"}}, set(), {"lint"}) == []


def test_resume():
    tasks = {"lint": set(), "docs": set(), "test": {"lint"}}
    assert dispatch(tasks, {"lint"}, {"docs"}) == ["test"]
