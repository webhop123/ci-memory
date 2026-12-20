def report_label(path):
    filename = path.rsplit("/", 1)[-1]
    return filename.split(".", 1)[0]
