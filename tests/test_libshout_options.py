"""Test for the argparser"""

import argparse
import io
from unittest import TestCase, main
from unittest.mock import patch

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

    def test_set_mastodon_options(self):
        """Test unified Mastodon credentials options"""
        parsed = options.parse_args(["--mastodon-instance", "mastodon.social/", "--set-mastodon"])
        self.assertTrue(parsed.set_mastodon)
        self.assertEqual(parsed.mastodon_instance, "https://mastodon.social")

    def test_validate_url_edge_cases(self):
        """URL validation normalizes valid URLs and rejects malformed or unsupported ones"""
        self.assertEqual(options.validate_url("http://example.com/"), "http://example.com")
        self.assertEqual(options.validate_url("  mastodon.social///  "), "https://mastodon.social")
        self.assertEqual(options.validate_url("HTTPS://example.org"), "https://example.org")
        self.assertEqual(
            options.validate_url("HTTP://Example.ORG:8443/"), "http://example.org:8443"
        )
        self.assertEqual(options.validate_url("localhost:3000"), "https://localhost:3000")
        self.assertEqual(options.validate_url("https://[::1]:8443/"), "https://[::1]:8443")

        bad_urls = (
            "",
            "   ",
            "https://",
            "http://",
            "ftp://example.org",
            "FTP://example.org",
            "mailto:user@example.org",
            "http:example.org",
            "https:/example.org",
            "https://:8443",
            "https://example.org:xx",
            "http://example.org:65536",
            "http://example.org:0",
            "https://example.org:",
            "https://bad host",
            "https://example.org?a=1",
            "https://example.org?",
            "https://example.org#frag",
            "https://example.org#",
            "https://example.org/path",
            "https://mastodon.social/@user",
            "https://user:pass@example.org",
            "https://https://example.org",
        )
        for bad_url in bad_urls:
            with self.subTest(bad_url=bad_url), self.assertRaises(argparse.ArgumentTypeError):
                options.validate_url(bad_url)

    def test_deprecated_mastodon_options_warn(self):
        """Deprecated Mastodon flags remain accepted and emit warnings to stderr"""
        cases = [
            ("--create-mastodon-app", "create_mastodon_app", "create_mastodon_user"),
            ("--create-mastodon-user", "create_mastodon_user", "create_mastodon_app"),
        ]
        for flag, expected_attr, other_attr in cases:
            with self.subTest(flag=flag):
                stderr = io.StringIO()
                with patch("sys.stderr", stderr):
                    parsed = options.parse_args([flag])
                self.assertTrue(getattr(parsed, expected_attr))
                self.assertFalse(getattr(parsed, other_attr))
                self.assertFalse(parsed.set_mastodon)
                self.assertIn("deprecated", stderr.getvalue())
                self.assertIn("--set-mastodon", stderr.getvalue())

    def test_mastodon_setup_conflicts(self):
        """--set-mastodon conflicts with other setup and posting options"""
        conflicts = [
            ["--set-mastodon", "--create-mastodon-app"],
            ["--set-mastodon", "--create-mastodon-user"],
            ["--set-mastodon", "--set-lastfm"],
            ["--set-mastodon", "--toot"],
        ]
        for argv in conflicts:
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                options.parse_args(argv)


if __name__ == "__main__":
    main()
