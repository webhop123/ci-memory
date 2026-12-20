def dispatch(tasks, done, failed):
    ready = []
    for job, deps in tasks.items():
        if deps <= done:
            ready.append(job)
    return ready
