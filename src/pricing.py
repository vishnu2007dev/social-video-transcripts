"""Pay per event pricing: what a single video costs the user.

Events (set the same names and prices on the Actor's Monetization page):
  transcript            $0.01   per video, includes the first 3 minutes
  extra-minute          $0.004  per started minute after the first 3
  high-accuracy-minute  $0.01   per started minute with quality "high"
"""

import math

INCLUDED_MINUTES = 3


def started_minutes(duration_seconds: float | None) -> int:
    if not duration_seconds or duration_seconds <= 0:
        return 1
    return max(1, math.ceil(duration_seconds / 60))


def extra_minutes(duration_seconds: float | None) -> int:
    return max(0, started_minutes(duration_seconds) - INCLUDED_MINUTES)


def high_accuracy_minutes(duration_seconds: float | None, quality: str, source: str) -> int:
    # Captions cost no recognition work, so the high accuracy charge
    # applies only when speech recognition actually ran.
    if quality != 'high' or source != 'speech-recognition':
        return 0
    return started_minutes(duration_seconds)
