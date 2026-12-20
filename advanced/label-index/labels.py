from unicodedata import normalize


def index(labels):
    first = {}
    for label in labels:
        key = label.strip().lower()
        first.setdefault(key, label)
    return list(first.values())
