import shlex


def arguments(line):
    return shlex.split(line)
