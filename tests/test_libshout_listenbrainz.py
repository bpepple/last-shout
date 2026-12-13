"""Tests for the ListenBrainz statistics source"""

from datetime import date
from unittest import TestCase, main
from unittest.mock import patch

from liblistenbrainz import ListenBrainz
from liblistenbrainz.errors import ListenBrainzAPIException
from requests import Response
from requests.adapters import HTTPAdapter
from requests.exceptions import (
    ConnectionError as RequestsConnectionError,
    JSONDecodeError,
    RetryError,
)

from last_shout.libshout.artist import TopArtist
from last_shout.libshout.listenbrainz import (
    REQUEST_TIMEOUT,
    ListenBrainzError,
    NetworkError,
    StatisticsNotAvailableError,
    TopArtistStats,
    UserNotFoundError,
    get_top_artists,
)

PAYLOAD = {
    "payload": {
        "artists": [
            {"artist_name": "Low", "listen_count": 42, "artist_mbids": []},
            {"artist_name": "Slint", "listen_count": 7, "artist_mbids": []},
        ],
        "range": "week",
        "from_ts": 1767225600,  # 2026-01-01T00:00:00Z
        "user_id": "test",
    }
}

CLIENT = "last_shout.libshout.listenbrainz.ListenBrainz"


class TestListenBrainz(TestCase):
    @patch(CLIENT)
    def test_get_top_artists(self, mock_client):
        mock_client.return_value.get_user_artists.return_value = PAYLOAD
        result = get_top_artists("test", 2, "7day")
        self.assertEqual(
            result, TopArtistStats([TopArtist("Low", 42), TopArtist("Slint", 7)], year=None)
        )
        mock_client.return_value.get_user_artists.assert_called_once_with(
            "test", count=2, time_range="week"
        )

    @patch(CLIENT)
    def test_period_mapping(self, mock_client):
        mock_client.return_value.get_user_artists.return_value = PAYLOAD
        get_top_artists("test", 5, "12month")
        _, kwargs = mock_client.return_value.get_user_artists.call_args
        self.assertEqual(kwargs["time_range"], "this_year")

    @patch(CLIENT)
    def test_12month_uses_last_full_year_in_january(self, mock_client):
        mock_client.return_value.get_user_artists.return_value = PAYLOAD
        get_top_artists("test", 5, "12month", today=date(2027, 1, 2))
        _, kwargs = mock_client.return_value.get_user_artists.call_args
        self.assertEqual(kwargs["time_range"], "year")

        get_top_artists("test", 5, "12month", today=date(2026, 12, 13))
        _, kwargs = mock_client.return_value.get_user_artists.call_args
        self.assertEqual(kwargs["time_range"], "this_year")

    @patch(CLIENT)
    def test_12month_year_comes_from_response(self, mock_client):
        """The year label uses the range ListenBrainz returned, not the local date"""
        mock_client.return_value.get_user_artists.return_value = PAYLOAD
        result = get_top_artists("test", 5, "12month", today=date(2027, 1, 1))
        self.assertEqual(result.year, 2026)

    @patch(CLIENT)
    def test_stats_not_calculated(self, mock_client):
        mock_client.return_value.get_user_artists.return_value = None
        with self.assertRaises(StatisticsNotAvailableError):
            get_top_artists("test", 5, "7day")

    @patch(CLIENT)
    def test_user_not_found(self, mock_client):
        mock_client.return_value.get_user_artists.side_effect = ListenBrainzAPIException(404)
        with self.assertRaises(UserNotFoundError):
            get_top_artists("nobody", 5, "7day")

    @patch(CLIENT)
    def test_api_error(self, mock_client):
        mock_client.return_value.get_user_artists.side_effect = ListenBrainzAPIException(
            500, "boom"
        )
        with self.assertRaises(ListenBrainzError):
            get_top_artists("test", 5, "7day")

    @patch(CLIENT)
    def test_network_error(self, mock_client):
        mock_client.return_value.get_user_artists.side_effect = RequestsConnectionError()
        with self.assertRaises(NetworkError):
            get_top_artists("test", 5, "7day")

    @patch(CLIENT)
    def test_invalid_json_response(self, mock_client):
        mock_client.return_value.get_user_artists.side_effect = JSONDecodeError("bad", "<html>", 0)
        with self.assertRaises(ListenBrainzError) as ctx:
            get_top_artists("test", 5, "7day")
        self.assertNotIsInstance(ctx.exception, NetworkError)

    @patch(CLIENT)
    def test_username_is_url_encoded(self, mock_client):
        mock_client.return_value.get_user_artists.return_value = PAYLOAD
        get_top_artists("a/b?c", 5, "7day")
        args, _ = mock_client.return_value.get_user_artists.call_args
        self.assertEqual(args[0], "a%2Fb%3Fc")

    @patch(CLIENT)
    def test_retries_exhausted(self, mock_client):
        mock_client.return_value.get_user_artists.side_effect = RetryError()
        with self.assertRaises(ListenBrainzError) as ctx:
            get_top_artists("test", 5, "7day")
        self.assertNotIsInstance(ctx.exception, NetworkError)

    def test_requests_use_timeout(self):
        """liblistenbrainz's requests go through our adapter and get a timeout"""
        response = Response()
        response.status_code = 200
        response._content = b'{"payload": {"artists": []}}'

        with patch.object(HTTPAdapter, "send", return_value=response) as mock_send:
            ListenBrainz().get_user_artists("test")

        mock_send.assert_called_once()
        self.assertEqual(mock_send.call_args.kwargs["timeout"], REQUEST_TIMEOUT)

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            get_top_artists("", 5, "7day")
        with self.assertRaises(ValueError):
            get_top_artists("test", 101, "7day")
        with self.assertRaises(ValueError):
            get_top_artists("test", 5, "2week")


if __name__ == "__main__":
    main()
