"""Test for the main"""

import io
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import MagicMock, patch

from mastodon import MastodonError, MastodonIllegalArgumentError

from last_shout.libshout.artist import TopArtist
from last_shout.libshout.listenbrainz import TopArtistStats
from last_shout.libshout.settings import LastShoutSettings
from last_shout.main import (
    MASTODON_REDIRECT_URI,
    LastShoutError,
    create_mastodon_credentials,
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

    def _seed_existing_mastodon_credentials(self):
        self.config.mastodon_client_id = "old_id"
        self.config.mastodon_client_secret = "old_secret"
        self.config.mastodon_api_base_url = "https://old.example"
        self.config.mastodon_user_token = "old_token"
        self.config.save()

    def _assert_existing_mastodon_credentials_unchanged(self):
        self.assertEqual(self.config.mastodon_client_id, "old_id")
        self.assertEqual(self.config.mastodon_client_secret, "old_secret")
        self.assertEqual(self.config.mastodon_api_base_url, "https://old.example")
        self.assertEqual(self.config.mastodon_user_token, "old_token")
        self.assertEqual(
            self.config.config.get(LastShoutSettings.SECTION_MASTODON, "client_id"), "old_id"
        )
        self.assertEqual(
            self.config.config.get(LastShoutSettings.SECTION_MASTODON, "client_secret"),
            "old_secret",
        )
        self.assertEqual(
            self.config.config.get(LastShoutSettings.SECTION_MASTODON, "api_base_url"),
            "https://old.example",
        )
        self.assertEqual(
            self.config.config.get(LastShoutSettings.SECTION_MASTODON, "user_token"), "old_token"
        )
        saved = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(saved.mastodon_client_id, "old_id")
        self.assertEqual(saved.mastodon_client_secret, "old_secret")
        self.assertEqual(saved.mastodon_api_base_url, "https://old.example")
        self.assertEqual(saved.mastodon_user_token, "old_token")

    def test_create_mastodon_credentials_interactive(self):
        """Interactive setup normalizes instance URL and saves all credentials atomically."""
        mock_client = MagicMock()
        mock_client.auth_request_url.return_value = "https://mastodon.social/oauth/authorize?x=1"
        mock_client.log_in.return_value = "user_token_123"

        with (
            patch("builtins.input", side_effect=["  mastodon.social/  ", "  auth_code_123  "]),
            patch("builtins.print") as mock_print,
            patch(
                "last_shout.main.Mastodon.create_app",
                return_value=("client_id_123", "client_secret_123"),
            ) as mock_create_app,
            patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
        ):
            mock_mastodon.create_app = mock_create_app
            result = create_mastodon_credentials(self.config)

        self.assertTrue(result)
        mock_create_app.assert_called_once_with(
            "Last-Shout",
            website="https://github.com/bpepple/last-shout",
            api_base_url="https://mastodon.social",
            redirect_uris=MASTODON_REDIRECT_URI,
        )
        mock_mastodon.assert_called_once_with(
            client_id="client_id_123",
            client_secret="client_secret_123",
            api_base_url="https://mastodon.social",
        )
        mock_client.auth_request_url.assert_called_once_with(
            client_id="client_id_123",
            redirect_uris=MASTODON_REDIRECT_URI,
        )
        mock_client.log_in.assert_called_once_with(
            code="auth_code_123",
            scopes=["write"],
            redirect_uri=MASTODON_REDIRECT_URI,
        )
        printed = "\n".join(str(c.args[0]) for c in mock_print.call_args_list)
        self.assertIn("https://mastodon.social/oauth/authorize?x=1", printed)

        saved = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(saved.mastodon_client_id, "client_id_123")
        self.assertEqual(saved.mastodon_client_secret, "client_secret_123")
        self.assertEqual(saved.mastodon_api_base_url, "https://mastodon.social")
        self.assertEqual(saved.mastodon_user_token, "user_token_123")

    def test_create_mastodon_credentials_with_instance_arg(self):
        """Passing instance skips the instance prompt and preserves http:// without trailing /."""
        mock_client = MagicMock()
        mock_client.auth_request_url.return_value = "http://localhost:3000/oauth/authorize"
        mock_client.log_in.return_value = "local_token"

        with (
            patch("builtins.input", return_value="local_code") as mock_input,
            patch("builtins.print"),
            patch(
                "last_shout.main.Mastodon.create_app",
                return_value=("local_id", "local_secret"),
            ) as mock_create_app,
            patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
        ):
            mock_mastodon.create_app = mock_create_app
            result = create_mastodon_credentials(self.config, instance="  http://localhost:3000/  ")

        self.assertTrue(result)
        self.assertEqual(mock_input.call_count, 1)
        mock_create_app.assert_called_once_with(
            "Last-Shout",
            website="https://github.com/bpepple/last-shout",
            api_base_url="http://localhost:3000",
            redirect_uris=MASTODON_REDIRECT_URI,
        )
        saved = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(saved.mastodon_api_base_url, "http://localhost:3000")
        self.assertEqual(saved.mastodon_user_token, "local_token")

    def test_create_mastodon_credentials_empty_or_invalid_instance(self):
        """Blank, unsupported-scheme, or malformed instances fail before calling Mastodon."""
        self._seed_existing_mastodon_credentials()

        bad_instances = (
            "   ",
            "https://",
            "ftp://example.org",
            "https://:8443",
            "https://example.org:xx",
            "http://example.org:65536",
            "http://example.org:0",
            "https://bad host",
            "https://example.org?a=1",
            "https://example.org#frag",
            "https://example.org/path",
            "mailto:user@example.org",
            "https://example.org:",
        )

        with (
            patch("builtins.input", return_value="   "),
            patch("last_shout.main.Mastodon.create_app") as mock_create_app,
        ):
            self.assertFalse(create_mastodon_credentials(self.config))
            for bad_instance in bad_instances:
                with self.subTest(bad_instance=bad_instance):
                    self.assertFalse(
                        create_mastodon_credentials(self.config, instance=bad_instance)
                    )
            mock_create_app.assert_not_called()

        self._assert_existing_mastodon_credentials_unchanged()

    def test_create_mastodon_credentials_uppercase_scheme_normalized(self):
        """Uppercase URL scheme and host are normalized before calling Mastodon and saving."""
        mock_client = MagicMock()
        mock_client.auth_request_url.return_value = "https://example.org/oauth/authorize"
        mock_client.log_in.return_value = "  token_456  "

        with (
            patch("builtins.input", return_value="auth_code"),
            patch("builtins.print"),
            patch(
                "last_shout.main.Mastodon.create_app",
                return_value=("  id_456  ", "  secret_456  "),
            ) as mock_create_app,
            patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
        ):
            mock_mastodon.create_app = mock_create_app
            result = create_mastodon_credentials(self.config, instance="HTTPS://Example.ORG:8443/")

        self.assertTrue(result)
        mock_create_app.assert_called_once_with(
            "Last-Shout",
            website="https://github.com/bpepple/last-shout",
            api_base_url="https://example.org:8443",
            redirect_uris=MASTODON_REDIRECT_URI,
        )
        mock_mastodon.assert_called_once_with(
            client_id="id_456",
            client_secret="secret_456",
            api_base_url="https://example.org:8443",
        )
        saved = LastShoutSettings(config_dir=self.tmp_dir.name)
        self.assertEqual(saved.mastodon_client_id, "id_456")
        self.assertEqual(saved.mastodon_client_secret, "secret_456")
        self.assertEqual(saved.mastodon_api_base_url, "https://example.org:8443")
        self.assertEqual(saved.mastodon_user_token, "token_456")

    def test_create_mastodon_credentials_whitespace_only_credentials_rejected(self):
        """Whitespace-only client_id, client_secret, or user_token are rejected without saving."""
        app_cases = [
            ("blank_client_id", ("   ", "valid_secret")),
            ("blank_client_secret", ("valid_id", "  \t  ")),
            ("non_string_client_id", (None, "valid_secret")),
        ]
        for label, app_result in app_cases:
            with self.subTest(label=label):
                self._seed_existing_mastodon_credentials()
                with (
                    patch(
                        "last_shout.main.Mastodon.create_app", return_value=app_result
                    ) as mock_create_app,
                    patch("last_shout.main.Mastodon") as mock_mastodon,
                ):
                    mock_mastodon.create_app = mock_create_app
                    result = create_mastodon_credentials(
                        self.config, instance="https://mastodon.social"
                    )
                self.assertFalse(result)
                mock_mastodon.assert_not_called()
                self._assert_existing_mastodon_credentials_unchanged()

        for label, bad_token in [
            ("spaces_token", "   "),
            ("tabs_newlines_token", "\t\n "),
            ("none_token", None),
        ]:
            with self.subTest(label=label):
                self._seed_existing_mastodon_credentials()
                mock_client = MagicMock()
                mock_client.auth_request_url.return_value = (
                    "https://mastodon.social/oauth/authorize"
                )
                mock_client.log_in.return_value = bad_token

                with (
                    patch("builtins.input", return_value="auth_code"),
                    patch("builtins.print"),
                    patch(
                        "last_shout.main.Mastodon.create_app",
                        return_value=("new_id", "new_secret"),
                    ) as mock_create_app,
                    patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
                ):
                    mock_mastodon.create_app = mock_create_app
                    result = create_mastodon_credentials(
                        self.config, instance="https://mastodon.social"
                    )

                self.assertFalse(result)
                self._assert_existing_mastodon_credentials_unchanged()

    def test_create_mastodon_credentials_save_failures_preserve_state_and_file(self):
        """Open, write, chmod, replace errors, and mid-write KeyboardInterrupt keep old state."""

        def partial_write_error(self_cfg, fileobj, *args, **kwargs):
            fileobj.write("[mastodon]\nclient_id = partial")
            fileobj.flush()
            raise OSError("disk full")

        def partial_write_interrupt(self_cfg, fileobj, *args, **kwargs):
            fileobj.write("[mastodon]\nclient_id = partial")
            fileobj.flush()
            raise KeyboardInterrupt()

        cases = [
            (
                "open_failure",
                "last_shout.libshout.settings.tempfile.NamedTemporaryFile",
                {"side_effect": PermissionError("cannot create temp file")},
                False,
            ),
            (
                "write_failure",
                "configparser.RawConfigParser.write",
                {"side_effect": partial_write_error, "autospec": True},
                False,
            ),
            (
                "chmod_failure",
                "last_shout.libshout.settings.os.chmod",
                {"side_effect": PermissionError("chmod denied")},
                False,
            ),
            (
                "replace_failure",
                "last_shout.libshout.settings.os.replace",
                {"side_effect": OSError("replace failed")},
                False,
            ),
            (
                "write_keyboard_interrupt",
                "configparser.RawConfigParser.write",
                {"side_effect": partial_write_interrupt, "autospec": True},
                True,
            ),
        ]

        for label, target, patch_kwargs, expect_interrupt in cases:
            with self.subTest(label=label):
                self._seed_existing_mastodon_credentials()
                original_bytes = self.config.settings_file.read_bytes()

                mock_client = MagicMock()
                mock_client.auth_request_url.return_value = (
                    "https://mastodon.social/oauth/authorize"
                )
                mock_client.log_in.return_value = "new_token"

                with (
                    patch("builtins.input", return_value="auth_code"),
                    patch("builtins.print"),
                    patch(
                        "last_shout.main.Mastodon.create_app",
                        return_value=("new_id", "new_secret"),
                    ) as mock_create_app,
                    patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
                    patch(target, **patch_kwargs),
                ):
                    mock_mastodon.create_app = mock_create_app
                    if expect_interrupt:
                        with self.assertRaises(KeyboardInterrupt):
                            create_mastodon_credentials(
                                self.config, instance="https://mastodon.social"
                            )
                    else:
                        result = create_mastodon_credentials(
                            self.config, instance="https://mastodon.social"
                        )
                        self.assertFalse(result)

                self._assert_existing_mastodon_credentials_unchanged()
                self.assertEqual(self.config.settings_file.read_bytes(), original_bytes)
                self.assertEqual(
                    list(Path(self.tmp_dir.name).iterdir()),
                    [self.config.settings_file],
                )

    def test_create_mastodon_credentials_app_failure(self):
        """Empty app credentials or MastodonError during app creation abort without saving."""
        self._seed_existing_mastodon_credentials()

        with (
            patch(
                "last_shout.main.Mastodon.create_app", return_value=("", "secret")
            ) as mock_create_app,
            patch("last_shout.main.Mastodon") as mock_mastodon,
        ):
            mock_mastodon.create_app = mock_create_app
            self.assertFalse(
                create_mastodon_credentials(self.config, instance="https://mastodon.social")
            )
            mock_create_app.assert_called_once()
            mock_mastodon.assert_not_called()

        with patch(
            "last_shout.main.Mastodon.create_app",
            side_effect=MastodonError("app registration failed"),
        ) as mock_create_app:
            self.assertFalse(
                create_mastodon_credentials(self.config, instance="https://mastodon.social")
            )
            mock_create_app.assert_called_once()

        self._assert_existing_mastodon_credentials_unchanged()

    def test_create_mastodon_credentials_step_two_empty_auth_code_not_saved(self):
        """Blank authorization code does not persist partial app credentials."""
        self._seed_existing_mastodon_credentials()
        mock_client = MagicMock()
        mock_client.auth_request_url.return_value = "https://mastodon.social/oauth/authorize"

        with (
            patch("builtins.input", return_value="   "),
            patch("builtins.print"),
            patch(
                "last_shout.main.Mastodon.create_app",
                return_value=("new_id", "new_secret"),
            ) as mock_create_app,
            patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
        ):
            mock_mastodon.create_app = mock_create_app
            result = create_mastodon_credentials(self.config, instance="https://mastodon.social")

        self.assertFalse(result)
        mock_client.log_in.assert_not_called()
        self._assert_existing_mastodon_credentials_unchanged()

    def test_create_mastodon_credentials_step_two_errors_not_saved(self):
        """Errors or empty token during log_in leave existing credentials untouched."""
        cases = [
            ("illegal_arg", {"side_effect": MastodonIllegalArgumentError("bad code")}),
            ("mastodon_error", {"side_effect": MastodonError("server error")}),
            ("unexpected_error", {"side_effect": RuntimeError("network error")}),
            ("empty_token", {"return_value": ""}),
        ]

        for label, log_in_kwargs in cases:
            with self.subTest(label=label):
                self._seed_existing_mastodon_credentials()
                mock_client = MagicMock()
                mock_client.auth_request_url.return_value = (
                    "https://mastodon.social/oauth/authorize"
                )
                mock_client.log_in.configure_mock(**log_in_kwargs)

                with (
                    patch("builtins.input", return_value="auth_code"),
                    patch("builtins.print"),
                    patch(
                        "last_shout.main.Mastodon.create_app",
                        return_value=("new_id", "new_secret"),
                    ) as mock_create_app,
                    patch("last_shout.main.Mastodon", return_value=mock_client) as mock_mastodon,
                ):
                    mock_mastodon.create_app = mock_create_app
                    result = create_mastodon_credentials(
                        self.config, instance="https://mastodon.social"
                    )

                self.assertFalse(result)
                mock_client.log_in.assert_called_once()
                self._assert_existing_mastodon_credentials_unchanged()

    def test_main_set_mastodon_exit_codes(self):
        """main() passes --mastodon-instance to create_mastodon_credentials and maps status."""
        argv = [
            "last-shout",
            "--config-dir",
            self.tmp_dir.name,
            "--mastodon-instance",
            "mastodon.social/",
            "--set-mastodon",
        ]
        with (
            patch("sys.argv", argv),
            patch("last_shout.main.create_mastodon_credentials", return_value=True) as mock_fn,
            patch("builtins.print"),
        ):
            self.assertEqual(last_shout_main(), 0)
            self.assertEqual(mock_fn.call_args.kwargs["instance"], "https://mastodon.social")

        with (
            patch("sys.argv", argv),
            patch("last_shout.main.create_mastodon_credentials", return_value=False),
            patch("builtins.print"),
        ):
            self.assertEqual(last_shout_main(), 1)

    def test_main_deprecated_mastodon_options_route_to_unified_flow(self):
        """Deprecated Mastodon flags warn on stderr and invoke create_mastodon_credentials."""
        for flag in ("--create-mastodon-app", "--create-mastodon-user"):
            with self.subTest(flag=flag):
                argv = ["last-shout", "--config-dir", self.tmp_dir.name, flag]
                stdout = io.StringIO()
                stderr = io.StringIO()
                with (
                    patch("sys.argv", argv),
                    patch("sys.stdout", stdout),
                    patch("sys.stderr", stderr),
                    patch(
                        "last_shout.main.create_mastodon_credentials", return_value=True
                    ) as mock_fn,
                ):
                    self.assertEqual(last_shout_main(), 0)
                    mock_fn.assert_called_once()
                    self.assertIsNone(mock_fn.call_args.kwargs["instance"])
                self.assertIn("--set-mastodon", stderr.getvalue())
                self.assertIn("Saved Mastodon credentials", stdout.getvalue())


if __name__ == "__main__":
    main()
