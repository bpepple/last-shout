"""Test for the argparser"""

from unittest import TestCase, main

from last_shout.libshout import options


class TestOptions(TestCase):
    """Simple tests for argparser"""

    def setUp(self):
        self.parser = options.create_parser()

    def test_credentials_options(self):
        """Some test for credentials options"""
        parsed = self.parser.parse_args(["--user", "test_user"])
        self.assertEqual(parsed.user, "test_user")

    def test_number_option(self):
        """Test to verify the option returns an integer"""
        parsed = self.parser.parse_args(["-n", "5"])
        self.assertEqual(parsed.number, 5)

    def test_set_lastfm(self):
        """Test setting of last.fm credentials option"""
        parsed = self.parser.parse_args(["--set-lastfm"])
        self.assertTrue(parsed.set_lastfm)

    def test_listenbrainz_options(self):
        """Test ListenBrainz options"""
        parsed = self.parser.parse_args(["--listenbrainz-user", "lb_user", "--set-listenbrainz"])
        self.assertEqual(parsed.listenbrainz_user, "lb_user")
        self.assertTrue(parsed.set_listenbrainz)

    def test_source_option(self):
        """Test the statistics source option"""
        self.assertIsNone(self.parser.parse_args([]).source)
        parsed = self.parser.parse_args(["--source", "listenbrainz"])
        self.assertEqual(parsed.source, "listenbrainz")
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["--source", "spotify"])

    def test_setup_and_posting_conflict(self):
        """Saving credentials can't be combined with posting"""
        with self.assertRaises(SystemExit):
            options.parse_args(["--listenbrainz-user", "lb", "--set-listenbrainz", "--toot"])


if __name__ == "__main__":
    main()
