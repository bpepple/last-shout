"""Test for the project utilities"""

from unittest import TestCase, main

from last_shout.libshout.artist import TopArtist
from last_shout.libshout.utils import create_mastodon_txt, periods_to_string


class TestUtilities(TestCase):
    """Some basic tests"""

    def test_periods_to_string(self):
        result = periods_to_string("7day")
        self.assertEqual(result, "Weekly")

    def test_create_mastodon_txt(self):
        artists = [TopArtist("Low", 42), TopArtist("Slint", 7)]
        result = create_mastodon_txt(artists, "7day")
        self.assertEqual(result, "\u266a My Weekly Top 2 #lastfm artists: Low (42), & Slint (7)")


if __name__ == "__main__":
    main()
