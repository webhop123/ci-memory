import copy


DEFAULTS = {"env": {"LC_ALL": "C"}, "steps": ["checkout"]}


def make_job(name):
    job = copy.copy(DEFAULTS)
    job["name"] = name
    return job
