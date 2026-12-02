class TransientError(Exception):
    """Worth one retry: timeouts, 429, 5xx."""


class PermanentError(Exception):
    """Retrying will not help: bad credentials, invalid request, policy refusal."""


class QualityRejected(Exception):
    """Content failed quality checks after the allowed rewrites; the video is parked."""
