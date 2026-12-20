def page(rows, cursor, size):
    pending = (r for r in rows if r[0] > cursor[0])
    return sorted(pending)[:size]
