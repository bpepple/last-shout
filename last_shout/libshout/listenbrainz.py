"""Function to get a user's top artists from ListenBrainz."""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from urllib.parse import quote

from liblistenbrainz import ListenBrainz, client as lb_client
from liblistenbrainz.errors import ListenBrainzAPIException, ListenBrainzException
from requests.adapters import HTTPAdapter
from requests.exceptions import JSONDecodeError, RequestException, RetryError

from .artist import TopArtist

logger = logging.getLogger(__name__)

# ListenBrainz returns at most this many entities per stats request.
MAX_ARTISTS = 100

# (connect, read) timeout in seconds for each ListenBrainz request.
REQUEST_TIMEOUT = (10, 30)


class _TimeoutHTTPAdapter(HTTPAdapter):
    """HTTPAdapter that applies a default timeout when the caller doesn't set one."""

    def __init__(self, *args, timeout, **kwargs):
        self.timeout = timeout
        super().__init__(*args, **kwargs)

    def send(self, request, *args, **kwargs):
        if kwargs.get("timeout") is None:
            kwargs["timeout"] = self.timeout
        return super().send(request, *args, **kwargs)


# liblistenbrainz (0.7.0) sends requests without a timeout and has no option to set one, so
# a stalled connection would block forever. Every request it makes goes through this
# module-level adapter; replace it with one that has a timeout and the same retry policy.
# tests/test_libshout_listenbrainz.py checks that liblistenbrainz still uses it.
lb_client.adapter = _TimeoutHTTPAdapter(
    timeout=REQUEST_TIMEOUT, max_retries=lb_client.retry_strategy
)

# Map last-shout's period codes to ListenBrainz stats time ranges. ListenBrainz ranges are
# calendar based: 'week', 'month', 'quarter' and 'half_yearly' cover the last complete period,
# while 'this_year' covers the current year so far. In January '12month' uses 'year', the
# last full calendar year, instead (see uses_last_full_year()).
PERIOD_TO_RANGE: dict[str, str] = {
    "overall": "all_time",
    "7day": "week",
    "1month": "month",
    "3month": "quarter",
    "6month": "half_yearly",
    "12month": "this_year",
}


# Time ranges that cover a single calendar year, so posts can be labelled with it.
YEAR_RANGES = ("year", "this_year")


@dataclass(frozen=True)
class TopArtistStats:
    """A user's top artists and, for yearly ranges, the calendar year they cover."""

    artists: list[TopArtist]
    year: int | None = None


class ListenBrainzError(Exception):
    """Base exception for ListenBrainz related errors."""


class UserNotFoundError(ListenBrainzError):
    """Raised when the specified user is not found."""


class NetworkError(ListenBrainzError):
    """Raised when network communication with ListenBrainz fails."""


class StatisticsNotAvailableError(ListenBrainzError):
    """Raised when ListenBrainz has not yet calculated statistics for the user."""


def uses_last_full_year(period: str, today: date | None = None) -> bool:
    """
    Whether '12month' should cover the last full calendar year instead of the current one.

    In January the current year has barely started, so its statistics are empty or not yet
    calculated. Posts made then are about the year that just ended.

    Args:
        period: Time period code
        today: The current date (defaults to today)

    Returns:
        True if the last full calendar year should be used
    """
    today = today or date.today()
    return period == "12month" and today.month == 1


def get_top_artists(
    username: str, number: int, period: str, today: date | None = None
) -> TopArtistStats:
    """
    Get the user's top artists from ListenBrainz.

    Args:
        username: ListenBrainz username
        number: Number of artists to retrieve (1-100)
        period: Time period ('overall', '7day', '1month', '3month', '6month', '12month')
        today: The current date, used to choose the year for '12month' (defaults to today)

    Returns:
        TopArtistStats with the artists sorted by descending play count and, for '12month',
        the calendar year ListenBrainz says the statistics cover

    Raises:
        ValueError: If parameters are invalid
        UserNotFoundError: If the username doesn't exist
        StatisticsNotAvailableError: If statistics haven't been calculated yet
        NetworkError: If network communication fails
        ListenBrainzError: For other ListenBrainz errors
    """
    if not isinstance(username, str) or not username.strip():
        raise ValueError("username must be a non-empty string")

    if not isinstance(number, int) or not 1 <= number <= MAX_ARTISTS:
        raise ValueError(f"number must be between 1 and {MAX_ARTISTS} for ListenBrainz")

    time_range = PERIOD_TO_RANGE.get(period)
    if time_range is None:
        valid_periods = ", ".join(PERIOD_TO_RANGE)
        raise ValueError(f"Invalid period '{period}'. Valid periods: {valid_periods}")
    if uses_last_full_year(period, today):
        time_range = "year"

    username = username.strip()
    client = ListenBrainz()

    try:
        logger.debug(f"Fetching top {number} artists for '{username}' ({time_range})")
        # liblistenbrainz puts the username into the URL path without encoding it.
        response = client.get_user_artists(
            quote(username, safe=""), count=number, time_range=time_range
        )
    except ListenBrainzAPIException as e:
        if e.status_code == 404:
            raise UserNotFoundError(f"ListenBrainz user '{username}' not found") from e
        raise ListenBrainzError(
            f"ListenBrainz API error ({e.status_code}): {e.message or 'no details'}"
        ) from e
    except ListenBrainzException as e:
        raise ListenBrainzError(f"ListenBrainz error: {e}") from e
    except RetryError as e:
        # liblistenbrainz retries 429 and 5xx responses; this is raised when they run out.
        raise ListenBrainzError(
            f"ListenBrainz kept returning errors or rate limits, try again later: {e}"
        ) from e
    except JSONDecodeError as e:
        # A subclass of RequestException, but the connection itself worked.
        raise ListenBrainzError(f"Unexpected response from ListenBrainz: {e}") from e
    except RequestException as e:
        raise NetworkError(f"Failed to connect to ListenBrainz: {e}") from e

    # liblistenbrainz returns None when the API answers 204 (stats not calculated yet).
    if response is None:
        raise StatisticsNotAvailableError(
            f"ListenBrainz has not calculated '{time_range}' statistics for '{username}' yet"
        )

    try:
        payload = response["payload"]
        artists = [
            TopArtist(name=a["artist_name"], playcount=int(a["listen_count"]))
            for a in payload["artists"]
        ]
        # Take the year from the range ListenBrainz actually returned (its ranges are UTC and
        # recalculated periodically), not from the local date.
        year = (
            datetime.fromtimestamp(int(payload["from_ts"]), UTC).year
            if time_range in YEAR_RANGES
            else None
        )
    except (KeyError, TypeError, ValueError) as e:
        raise ListenBrainzError(f"Unexpected response from ListenBrainz: {e}") from e

    logger.info(f"Successfully retrieved {len(artists)} artists for user '{username}'")
    return TopArtistStats(artists=artists, year=year)
