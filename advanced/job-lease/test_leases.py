from leases import finish


def test_build():
    jobs = {"build": (4, 2)}
    assert finish(jobs, ("build", 4, 2))
    assert not finish(jobs, ("build", 4, 2))


def test_publish():
    jobs = {"publish": (4, 2)}
    assert not finish(jobs, ("publish", 4, 1))
    assert jobs == {"publish": (4, 2)}


def test_lint():
    jobs = {"lint": (4, 1)}
    assert not finish(jobs, ("lint", 3, 1))
    assert not finish(jobs, ("lint", 5, 1))
