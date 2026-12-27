"""Function to create the command-line argument parser with improved validation."""

import argparse
import ipaddress
import re
import sys
from urllib.parse import urlparse

from last_shout import __version__

SOURCE_LASTFM = "lastfm"
SOURCE_LISTENBRAINZ = "listenbrainz"
SOURCES = (SOURCE_LASTFM, SOURCE_LISTENBRAINZ)

_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_BARE_SCHEME_NAMES = frozenset(
    {"http", "https", "ftp", "ftps", "mailto", "javascript", "data", "file", "ws", "wss", "urn"}
)


class ValidationError(Exception):
    """Raised when argument validation fails."""


def validate_number(value_: str) -> int:
    """
    Validate and convert the number of artists argument.

    Args:
        value_: String value to validate

    Returns:
        Validated integer value

    Raises:
        argparse.ArgumentTypeError: If validation fails
    """
    try:
        num = int(value_)
        if num < 1:
            raise argparse.ArgumentTypeError("Number must be at least 1")
        if num > 1000:
            raise argparse.ArgumentTypeError("Number cannot exceed 1000 (Last.fm limit)")
        return num
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value_}' is not a valid number")


def validate_source(value_: str) -> str:
    """
    Validate the statistics source argument.

    Args:
        value_: String value to validate

    Returns:
        Validated source string

    Raises:
        argparse.ArgumentTypeError: If validation fails
    """
    if value_ not in SOURCES:
        raise argparse.ArgumentTypeError(
            f"'{value_}' is not a valid source. Choose from: {', '.join(SOURCES)}"
        )
    return value_


def validate_period(value_: str) -> str:
    """
    Validate the time period argument.

    Args:
        value_: String value to validate

    Returns:
        Validated period string

    Raises:
        argparse.ArgumentTypeError: If validation fails
    """
    valid_periods = {"overall", "7day", "1month", "3month", "6month", "12month"}

    if value_ not in valid_periods:
        valid_list = ", ".join(sorted(valid_periods))
        raise argparse.ArgumentTypeError(
            f"'{value_}' is not a valid period. Choose from: {valid_list}"
        )

    return value_


def normalize_mastodon_url(value: str) -> str:
    """
    Normalize and validate a Mastodon instance base URL.

    Args:
        value: Raw Mastodon instance URL or hostname

    Returns:
        Normalized instance URL (e.g., 'https://mastodon.social')

    Raises:
        TypeError: If value is not a string
        ValueError: If the URL is empty, uses an unsupported scheme, or is malformed
    """
    if not isinstance(value, str):
        raise TypeError("URL must be a string")

    url = value.strip()
    if not url:
        raise ValueError("URL cannot be empty")

    if any(ch.isspace() for ch in url):
        raise ValueError("URL cannot contain whitespace")

    if "://" in url:
        scheme, rest = url.split("://", 1)
        scheme_lower = scheme.lower()
        if scheme_lower not in ("http", "https"):
            raise ValueError(f"Unsupported URL scheme '{scheme}'; only http and https are allowed")
        if not rest or "://" in rest:
            raise ValueError("Invalid URL format")
        candidate = f"{scheme_lower}://{rest}"
    else:
        if url.startswith("/"):
            raise ValueError("Invalid URL format")
        authority = url.split("/", 1)[0]
        if not authority.startswith("[") and ":" in authority:
            host_part, port_part = authority.split(":", 1)
            if host_part.lower() in _BARE_SCHEME_NAMES:
                raise ValueError("Invalid URL scheme format")
            if not port_part or not (port_part.isascii() and port_part.isdigit()):
                raise ValueError("Invalid URL format")
        candidate = f"https://{url}"

    try:
        parsed = urlparse(candidate)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as e:
        raise ValueError(f"Invalid URL format: {e}") from e

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Invalid URL scheme")

    if not parsed.netloc or not hostname:
        raise ValueError("URL must include a valid host")

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("URL must not contain user credentials")

    if parsed.netloc.endswith(":"):
        raise ValueError("URL port cannot be empty")

    if port is not None and not (1 <= port <= 65535):
        raise ValueError("URL port must be between 1 and 65535")

    if (
        parsed.params
        or parsed.query
        or parsed.fragment
        or "?" in candidate
        or "#" in candidate
        or ";" in candidate
    ):
        raise ValueError("Instance URL must not include query parameters or fragments")

    if parsed.path.rstrip("/"):
        raise ValueError("Instance URL must not include a path")

    if parsed.netloc.startswith("[") or ":" in hostname:
        try:
            ipaddress.ip_address(hostname)
        except ValueError as e:
            raise ValueError(f"Invalid IPv6 host: {e}") from e
        formatted_host = f"[{hostname}]"
    else:
        try:
            ascii_host = hostname.encode("idna").decode("ascii").lower()
        except UnicodeError as e:
            raise ValueError(f"Invalid hostname: {e}") from e
        labels = ascii_host.split(".")
        if (
            not ascii_host
            or len(ascii_host) > 253
            or any(not _HOST_LABEL_RE.match(label) for label in labels)
        ):
            raise ValueError("Invalid hostname")
        formatted_host = hostname

    normalized = f"{parsed.scheme}://{formatted_host}"
    if port is not None:
        normalized = f"{normalized}:{port}"
    return normalized


def validate_url(value_: str) -> str:
    """
    Validate URL format for Mastodon instances.

    Args:
        value_: URL string to validate

    Returns:
        Validated URL string

    Raises:
        argparse.ArgumentTypeError: If URL format is invalid
    """
    try:
        return normalize_mastodon_url(value_)
    except (ValueError, TypeError) as e:
        raise argparse.ArgumentTypeError(str(e)) from e


class CustomHelpFormatter(
    argparse.ArgumentDefaultsHelpFormatter, argparse.RawDescriptionHelpFormatter
):
    """Custom formatter with improved help text formatting.

    Keeps the line breaks in the description and examples epilog.
    """

    def _format_action_invocation(self, action):
        """Format action invocation with better alignment."""
        if not action.option_strings:
            (metavar,) = self._metavar_formatter(action, action.dest)(1)
            return metavar
        else:
            parts = []
            if action.nargs == 0:
                parts.extend(action.option_strings)
            else:
                default = action.dest.upper()
                args_string = self._format_args(action, default)
                for option_string in action.option_strings:
                    parts.append(f"{option_string} {args_string}")
            return ", ".join(parts)


def create_parser() -> argparse.ArgumentParser:
    """
    Create and configure the command-line argument parser with comprehensive validation.

    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        prog="last-shout",
        description=(
            "A program to post Last.fm or ListenBrainz statistics to social media platforms.\n"
            "Share your music listening habits on Twitter, Mastodon, and Bluesky."
        ),
        formatter_class=CustomHelpFormatter,
        epilog=(
            "Examples:\n"
            "  %(prog)s -u my_username --toot\n"
            "  %(prog)s -n 5 -p 1month --skeet\n"
            "  %(prog)s --set-lastfm\n"
            "  %(prog)s --listenbrainz-user my_username --set-listenbrainz\n"
            "  %(prog)s --mastodon-instance https://mastodon.social --set-mastodon\n"
            "  %(prog)s --source listenbrainz --toot\n"
        ),
        add_help=True,
    )

    # Last.fm configuration
    lastfm_group = parser.add_argument_group("Last.fm Configuration")
    lastfm_group.add_argument("-u", "--user", metavar="USERNAME", help="Last.fm username")
    lastfm_group.add_argument("--last-access-key", metavar="KEY", help="Last.fm API access key")
    lastfm_group.add_argument(
        "--set-lastfm",
        action="store_true",
        help="Save Last.fm credentials to configuration file",
    )

    # ListenBrainz configuration
    listenbrainz_group = parser.add_argument_group("ListenBrainz Configuration")
    listenbrainz_group.add_argument(
        "--listenbrainz-user", metavar="USERNAME", help="ListenBrainz username"
    )
    listenbrainz_group.add_argument(
        "--set-listenbrainz",
        action="store_true",
        help="Save ListenBrainz credentials to configuration file",
    )

    # Statistics configuration
    stats_group = parser.add_argument_group("Statistics Configuration")
    stats_group.add_argument(
        "-s",
        "--source",
        type=validate_source,
        default=None,
        metavar="SOURCE",
        help=(
            "Where to get statistics from. Options: lastfm, listenbrainz. "
            "If omitted, the source whose options are given is used, then ListenBrainz "
            "when configured, otherwise Last.fm"
        ),
    )
    stats_group.add_argument(
        "-n",
        "--number",
        type=validate_number,
        default=10,
        metavar="NUM",
        help="Number of top artists to include (1-1000 for Last.fm, 1-100 for ListenBrainz)",
    )
    stats_group.add_argument(
        "-p",
        "--period",
        type=validate_period,
        default="7day",
        metavar="PERIOD",
        help=(
            "Time period for top artists. Options: overall, 7day, 1month, 3month, 6month, 12month"
        ),
    )

    # Social media posting
    posting_group = parser.add_argument_group("Social Media Posting")
    posting_group.add_argument(
        "-t",
        "--tweet",
        action="store_true",
        help="Post music statistics to Twitter (deprecated)",
    )
    posting_group.add_argument(
        "--toot", action="store_true", help="Post music statistics to Mastodon"
    )
    posting_group.add_argument(
        "--skeet", action="store_true", help="Post music statistics to Bluesky"
    )

    # Mastodon configuration
    mastodon_group = parser.add_argument_group("Mastodon Configuration")
    mastodon_group.add_argument(
        "--set-mastodon",
        action="store_true",
        help="Create and save Mastodon credentials to configuration file",
    )
    mastodon_group.add_argument(
        "--create-mastodon-app",
        action="store_true",
        help="Create and register a new Mastodon application (deprecated; use --set-mastodon)",
    )
    mastodon_group.add_argument(
        "--create-mastodon-user",
        action="store_true",
        help="Generate Mastodon user access token (deprecated; use --set-mastodon)",
    )
    mastodon_group.add_argument(
        "--mastodon-instance",
        type=validate_url,
        metavar="URL",
        help="Mastodon instance URL (e.g., https://mastodon.social)",
    )

    # Bluesky configuration
    bluesky_group = parser.add_argument_group("Bluesky Configuration")
    bluesky_group.add_argument(
        "--bluesky-handle", metavar="HANDLE", help="Bluesky handle (e.g., user.bsky.social)"
    )
    bluesky_group.add_argument(
        "--bluesky-password", metavar="PASSWORD", help="Bluesky password or app password"
    )
    bluesky_group.add_argument(
        "--set-bluesky",
        action="store_true",
        help="Save Bluesky credentials to configuration file",
    )

    # General options
    general_group = parser.add_argument_group("General Options")
    general_group.add_argument(
        "--config-dir", metavar="PATH", help="Custom configuration directory path"
    )
    general_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be posted without actually posting",
    )
    general_group.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose logging output"
    )
    general_group.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Show version number and exit",
    )

    return parser


def validate_args(args_: argparse.Namespace) -> None:
    """
    Validate argument combinations and dependencies.

    Args:
        args_: Parsed arguments namespace

    Raises:
        ValidationError: If argument validation fails
    """
    # Check for conflicting actions
    setup_actions = [
        args_.set_mastodon,
        args_.create_mastodon_app,
        args_.create_mastodon_user,
        args_.set_lastfm,
        args_.set_listenbrainz,
        args_.set_bluesky,
    ]

    posting_actions = [args_.toot, args_.skeet, args_.tweet]

    if sum(setup_actions) > 1:
        raise ValidationError("Only one setup action can be performed at a time")

    # If doing setup, don't allow posting
    if any(setup_actions) and any(posting_actions):
        raise ValidationError("Cannot perform setup and posting actions in the same command")

    # Warn about deprecated options
    if args_.tweet:
        print("Warning: Twitter posting is deprecated and may not work", file=sys.stderr)
    if args_.create_mastodon_app:
        print(
            "Warning: --create-mastodon-app is deprecated; use --set-mastodon instead",
            file=sys.stderr,
        )
    if args_.create_mastodon_user:
        print(
            "Warning: --create-mastodon-user is deprecated; use --set-mastodon instead",
            file=sys.stderr,
        )

    # Check for posting without credentials (will be handled by main logic)
    if args_.toot and not (
        args_.set_mastodon or args_.create_mastodon_app or args_.create_mastodon_user
    ):
        # This will be validated in main() with actual settings
        pass

    if args_.skeet and not args_.set_bluesky:
        # This will be validated in main() with actual settings
        pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """
    Parse command line arguments with validation.

    Args:
        argv: Optional list of arguments (for testing)

    Returns:
        Parsed and validated arguments namespace

    Raises:
        SystemExit: If parsing fails or validation errors occur
    """
    parser = create_parser()

    try:
        args_ = parser.parse_args(argv)
        validate_args(args_)
        return args_
    except ValidationError as e:
        parser.error(str(e))
    except Exception as e:  # noqa: BLE001
        parser.error(f"Argument parsing failed: {e}")
