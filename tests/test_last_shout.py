"""Test for the main"""

import tempfile
from unittest import TestCase, main
from unittest.mock import patch

from last_shout.libshout.artist import TopArtist
from last_shout.libshout.listenbrainz import TopArtistStats
from last_shout.libshout.settings import LastShoutSettings
from last_shout.main import (
    LastShoutError,
    has_lastfm_credentials,
    has_mastodon_app_credentials,
    has_mastodon_user_credentials,
    main as last_shout_main,
    resolve_source,
)


class TestMain(TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.config = LastShoutSettings(config_dir=self.tmp_dir.name)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_lastfm_with_credentials(self):
        """Test lastfm credentials settings"""
        user = "test"
        access_key = "123456789041d6db1442edf362e17a83"
        # Save the test config file
        self.config.last_user = user
        self.config.last_access_key = access_key
        self.config.save()

        # Now load that file and verify the contents
        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_lastfm_credentials(tmp_settings)
        self.assertTrue(result)

    def test_lastfm_without_credentials(self):
        access_key = "123456789041d6db1442edf362e17a83"
        # Save the test config file without adding the user
        self.config.last_access_key = access_key
        self.config.save()

        # Now load that file and verify the contents
        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_lastfm_credentials(tmp_settings)
        self.assertFalse(result)

    def test_mastodon_with_credentials(self):
        """Test mastodon credentials settings"""
        client_id = "H4to3LMKNmZ6a6pRGNKgvgej1TGKI66y6PEckNkfU5U"
        client_secret = "KDkEHbCD8kMi36BspWErfOxopoS9UQNVrjL4o6lwxqc"
        user_token = "123abc456789"
        api_base_url = "https://mastodon.social"

        self.config.mastodon_client_id = client_id
        self.config.mastodon_client_secret = client_secret
        self.config.mastodon_user_token = user_token
        self.config.mastodon_api_base_url = api_base_url
        self.config.save()

        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_mastodon_app_credentials(tmp_settings)
        self.assertTrue(result)

    def test_mastodon_without_credentials(self):
        """Test mastodon credentials settings"""
        client_id = "H4to3LMKNmZ6a6pRGNKgvgej1TGKI66y6PEckNkfU5U"
        client_secret = "KDkEHbCD8kMi36BspWErfOxopoS9UQNVrjL4o6lwxqc"

        # Don't add the base url instance
        self.config.mastodon_client_id = client_id
        self.config.mastodon_client_secret = client_secret
        self.config.save()

        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_mastodon_app_credentials(tmp_settings)
        self.assertFalse(result)

    def test_mastodon_user_with_credentials(self):
        """Test mastodon credentials settings"""
        user_token = "123abc456789"

        self.config.mastodon_user_token = user_token
        self.config.save()

        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_mastodon_user_credentials(tmp_settings)
        self.assertTrue(result)

    def test_mastodon_user_without_credentials(self):
        """Test mastodon credentials settings"""
        client_id = "H4to3LMKNmZ6a6pRGNKgvgej1TGKI66y6PEckNkfU5U"

        # Don't save the user token
        self.config.mastodon_client_id = client_id
        self.config.save()

        tmp_settings = LastShoutSettings(config_dir=self.tmp_dir.name)
        result = has_mastodon_user_credentials(tmp_settings)
        self.assertFalse(result)

    def test_resolve_source(self):
        """Explicit source wins, otherwise ListenBrainz is preferred when configured"""
        self.assertEqual(resolve_source(self.config, None), "lastfm")
        self.config.listenbrainz_user = "lb_user"
        self.assertEqual(resolve_source(self.config, None), "listenbrainz")
        self.assertEqual(resolve_source(self.config, "lastfm"), "lastfm")

    def test_resolve_source_lastfm_options(self):
        """Last.fm options on the command line select Last.fm unless a source is given"""
        self.config.listenbrainz_user = "lb_user"
        self.assertEqual(resolve_source(self.config, None, lastfm_options_given=True), "lastfm")
        self.assertEqual(
            resolve_source(self.config, "listenbrainz", lastfm_options_given=True), "listenbrainz"
        )

    def test_resolve_source_both_options(self):
        """Options for both sources without --source is an error"""
        with self.assertRaises(LastShoutError):
            resolve_source(
                self.config, None, lastfm_options_given=True, listenbrainz_options_given=True
            )
        self.assertEqual(
            resolve_source(
                self.config,
                "listenbrainz",
                lastfm_options_given=True,
                listenbrainz_options_given=True,
            ),
            "listenbrainz",
        )
        self.assertEqual(
            resolve_source(self.config, None, listenbrainz_options_given=True), "listenbrainz"
        )

    def test_set_listenbrainz_blank_username(self):
        """A whitespace-only username isn't saved"""
        argv = [
            "last-shout",
            "--config-dir",
            self.tmp_dir.name,
            "--listenbrainz-user",
            "  ",
            "--set-listenbrainz",
        ]
        with patch("sys.argv", argv):
            self.assertEqual(last_shout_main(), 2)

    def test_set_listenbrainz_only_saves_listenbrainz(self):
        """--set-listenbrainz doesn't persist Last.fm values given on the same command"""
        self.config.last_user = "saved_user"
        self.config.save()

        argv = [
            "last-shout",
            "--config-dir",
            self.tmp_dir.name,
            "-u",
            "temp_user",
            "--listenbrainz-user",
            "lb",
            "--set-listenbrainz",
        ]
        with patch("sys.argv", argv):
            self.assertEqual(last_shout_main(), 0)

        saved = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(saved.listenbrainz_user, "lb")
        self.assertEqual(saved.last_user, "saved_user")

    def test_no_artists_does_not_post(self):
        """An empty artist list is an error and nothing is posted"""
        self.config.listenbrainz_user = "lb"
        self.config.save()

        with (
            patch(
                "sys.argv", ["last-shout", "--config-dir", self.tmp_dir.name, "--toot", "--skeet"]
            ),
            patch(
                "last_shout.main.get_listenbrainz_top_artists",
                return_value=TopArtistStats(artists=[]),
            ),
            patch("last_shout.main.post_toot") as mock_toot,
            patch("last_shout.main.post_skeet") as mock_skeet,
        ):
            self.assertEqual(last_shout_main(), 1)

        mock_toot.assert_not_called()
        mock_skeet.assert_not_called()

    def test_dry_run_does_not_post(self):
        """--dry-run prints what would be posted instead of posting"""
        self.config.listenbrainz_user = "lb"
        self.config.save()

        argv = ["last-shout", "--config-dir", self.tmp_dir.name, "--dry-run", "--toot", "--skeet"]
        with (
            patch("sys.argv", argv),
            patch(
                "last_shout.main.get_listenbrainz_top_artists",
                return_value=TopArtistStats(artists=[TopArtist("Low", 42)]),
            ),
            patch("last_shout.main.post_toot") as mock_toot,
            patch("last_shout.main.post_skeet") as mock_skeet,
            patch("builtins.print") as mock_print,
        ):
            self.assertEqual(last_shout_main(), 0)

        mock_toot.assert_not_called()
        mock_skeet.assert_not_called()
        printed = "\n".join(str(c.args[0]) for c in mock_print.call_args_list)
        self.assertIn("Would post to Mastodon", printed)
        self.assertIn("Would post to Bluesky", printed)
        self.assertIn("#listenbrainz artists: Low (42)", printed)


if __name__ == "__main__":
    main()
