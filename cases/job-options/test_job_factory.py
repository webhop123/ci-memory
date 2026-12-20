from job_factory import DEFAULTS, make_job


def test_matrix_jobs_are_independent():
    linux = make_job("linux")
    windows = make_job("windows")
    linux["env"]["RUNNER_OS"] = "Linux"
    linux["steps"].append("make")

    assert linux["name"] == "linux"
    assert windows == {"name": "windows", "env": {"LC_ALL": "C"}, "steps": ["checkout"]}
    assert DEFAULTS == {"env": {"LC_ALL": "C"}, "steps": ["checkout"]}
    assert make_job("macos") == {"name": "macos", **DEFAULTS}
