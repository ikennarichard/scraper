def is_retryable_status(status_code: int) -> bool:
    """Say whether a failed request with this HTTP status is worth sending again.

    Only called for error responses (400 and above).
    """
    RETRYABLE_STATUS_CODES = frozenset({408, 429})
    NON_RETRYABLE_5XX_CODES = frozenset({501, 505})
    if status_code in RETRYABLE_STATUS_CODES:
        return True
    if 500 <= status_code <= 599:
        return status_code not in NON_RETRYABLE_5XX_CODES
    return False