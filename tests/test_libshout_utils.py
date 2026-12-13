"""Test for the project utilities"""

from unittest import TestCase, main

from last_shout.libshout.artist import TopArtist
from last_shout.libshout.utils import create_atproto_txt, create_mastodon_txt, periods_to_string


class TestUtilities(TestCase):
    """Some basic tests"""

    def test_periods_to_string(self):
        result = periods_to_string("7day")
        self.assertEqual(result, "Weekly")

    def test_periods_to_string_year(self):
        self.assertEqual(periods_to_string("12month"), "Yearly")
        self.assertEqual(periods_to_string("12month", 2026), "2026")
        self.assertEqual(periods_to_string("7day", 2026), "Weekly")

    def test_create_mastodon_txt(self):
        artists = [TopArtist("Low", 42), TopArtist("Slint", 7)]
        result = create_mastodon_txt(artists, "7day")
        self.assertEqual(result, "\u266a My Weekly Top 2 #lastfm artists: Low (42), & Slint (7)")

    def test_create_mastodon_txt_listenbrainz(self):
        result = create_mastodon_txt([TopArtist("Low", 42)], "1month", "listenbrainz")
        self.assertEqual(result, "\u266a My Monthly Top 1 #listenbrainz artists: Low (42)")

    def test_create_atproto_txt_listenbrainz(self):
        result = create_atproto_txt([TopArtist("Low", 42)], "7day", "listenbrainz")
        self.assertEqual(
            result.build_text(), "\u266a My Weekly Top 1 #listenbrainz artists: Low (42)"
        )


if __name__ == "__main__":
    main()
