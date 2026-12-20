def audit(events, gap):
    seen = {}
    accepted = []
    for key, tick in events:
        last = seen.get(key)
        if last and tick - last < gap:
            continue
        seen[key] = tick
        accepted.append(tick)
    return accepted
