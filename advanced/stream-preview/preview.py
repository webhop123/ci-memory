from itertools import islice


def split(rows, n):
    stream = iter(rows)
    head = list(islice(stream, n))
    return head, islice(stream, n, None)
