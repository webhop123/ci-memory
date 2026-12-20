def finish(active, report):
    job, run, attempt = report
    lease = active.get(job)
    if lease and lease[0] == run:
        del active[job]
        return True
    return False
