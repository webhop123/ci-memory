def cache_enabled(env):
    value = env.get("CI_CACHE", "on")
    return bool(value)
