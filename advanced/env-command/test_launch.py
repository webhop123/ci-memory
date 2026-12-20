from launch import arguments


def test_description():
    assert arguments('run "tag#7" ""') == ["run", "tag#7", ""]


def test_selector():
    assert arguments(r"run \#9") == ["run", "#9"]


def test_deploy_job():
    assert arguments("run staging#nightly") == ["run", "staging"]
    assert arguments("run # later") == ["run"]
