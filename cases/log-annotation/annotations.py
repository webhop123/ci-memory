def warning(message):
    escaped = message.replace("\n", "%0A")
    return f"::warning::{escaped}"
