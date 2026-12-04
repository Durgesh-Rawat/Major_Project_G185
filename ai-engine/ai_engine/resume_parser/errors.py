class ResumeParseError(Exception):
    """Raised when a resume cannot be read (corrupt, unsupported, or has no extractable text)."""
