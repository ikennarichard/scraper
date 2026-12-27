def is_retryable_status(status_code: int) -> bool:
    """Say whether a failed request with this HTTP status is worth sending again.

    Only called for error responses (400 and above).
    """
    raise NotImplementedError("TODO(human): decide which statuses are temporary")
