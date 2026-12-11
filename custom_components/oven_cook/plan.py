"""Cook plan text: minutes per stage joined with plus, for example "10+15+5"."""

import re

MIN_STAGE = 5
MAX_STAGE = 180
MAX_STAGES = 5


def parse_plan(text: str | None) -> list[int]:
    """Accept "10+10" or "10,10"; raise ValueError with a readable message."""
    parts = re.split(r"\s*[+,]\s*", str(text if text is not None else "").strip())
    if not all(re.fullmatch(r"[0-9]+", p) for p in parts):
        raise ValueError("Plan not understood: use minutes such as 30 or 10+10")
    stages = [int(p) for p in parts]
    if len(stages) > MAX_STAGES:
        raise ValueError("A plan has at most five stages")
    if any(m < MIN_STAGE or m > MAX_STAGE for m in stages):
        raise ValueError(f"Each stage must be {MIN_STAGE} to {MAX_STAGE} minutes")
    return stages


def format_plan(stages: list[int]) -> str:
    """The stored form. Never commas: templates turn "5,5" into a tuple."""
    return "+".join(str(m) for m in stages)
