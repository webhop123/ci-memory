from urllib.parse import urlencode


def runs_url(filters):
    return "/runs?" + urlencode(dict(filters))
