def records(chunks):
    tail = b""
    for chunk in chunks:
        lines = (tail + chunk).split(b"\n")
        tail = lines.pop()
        for line in lines:
            yield line.decode()
    if tail:
        yield tail.decode()
