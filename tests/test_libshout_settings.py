"""Test for the project settings"""

import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

from last_shout.libshout.settings import LastShoutSettings, SettingsError


class TestSettings(TestCase):
    """Some simple tests of the project settings"""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.config = LastShoutSettings(config_dir=self.tmp_dir.name)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_lastfm_credentials(self):
        """Test lastfm credentials settings"""
        user = "test"
        access_key = "123456789041d6db1442edf362e17a83"
        # Save the test config file
        self.config.last_user = user
        self.config.last_access_key = access_key
        self.config.save()

        # Now load that file and verify the contents
        new_config = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(new_config.last_user, user)
        self.assertEqual(new_config.last_access_key, access_key)

    def test_listenbrainz_credentials(self):
        """Test ListenBrainz credentials settings"""
        self.config.listenbrainz_user = "lb_user"
        self.config.save()

        new_config = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(new_config.listenbrainz_user, "lb_user")
        self.assertTrue(new_config.has_listenbrainz_credentials())

    def test_mastodon_credentials(self):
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

        result = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(result.mastodon_client_id, client_id)
        self.assertEqual(result.mastodon_client_secret, client_secret)
        self.assertEqual(result.mastodon_user_token, user_token)
        self.assertEqual(result.mastodon_api_base_url, api_base_url)

    def test_save_atomicity_preserves_existing_file_and_cleans_temp(self):
        """Failed atomic save keeps original file, ConfigParser state, and removes temp files."""
        self.config.last_user = "original_user"
        self.config.save()
        original_bytes = self.config.settings_file.read_bytes()

        with (
            patch("last_shout.libshout.settings.os.chmod", side_effect=PermissionError("denied")),
            self.assertRaises(SettingsError),
        ):
            self.config.save(overrides={"last_user": "updated_user"})

        self.assertEqual(self.config.last_user, "original_user")
        self.assertEqual(
            self.config.config.get(LastShoutSettings.SECTION_LASTFM, "user"), "original_user"
        )
        self.assertEqual(self.config.settings_file.read_bytes(), original_bytes)
        self.assertEqual(list(Path(self.tmp_dir.name).iterdir()), [self.config.settings_file])


if __name__ == "__main__":
    main()
