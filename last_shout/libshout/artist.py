"""Source-independent representation of a user's top artist."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TopArtist:
    """An artist and the number of times the user played them."""

    name: str
    playcount: int
