def upload_batches(results, limit):
    for start in range(0, len(results) - limit, limit):
        yield results[start : start + limit]
