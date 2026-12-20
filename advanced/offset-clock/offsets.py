def minutes(text):
    hours, part = map(int, text.split(":"))
    return hours * 60 + part
