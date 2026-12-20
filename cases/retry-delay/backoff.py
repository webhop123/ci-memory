def retry_delay(attempt, base=2, cap=60):
    return base * attempt
