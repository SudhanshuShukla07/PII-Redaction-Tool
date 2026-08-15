from dataclasses import dataclass

@dataclass(frozen=True)
class PIIEntity:
    pii_type: str      # e.g. "EMAIL", "PERSON", "PHONE", "COMPANY", "ADDRESS", "SSN", "CREDIT_CARD", "DOB", "IP_ADDRESS"
    original: str      # The original matched substring
    start: int         # Start character offset within the parent string
    end: int           # End character offset (exclusive) within the parent string

    def __post_init__(self):
        if self.start < 0 or self.end < 0:
            raise ValueError("Offsets must be non-negative")
        if self.start > self.end:
            raise ValueError("Start offset cannot be greater than end offset")
