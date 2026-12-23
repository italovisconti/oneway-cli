"""Tests for local logout and optional credential removal."""

import unittest
from unittest.mock import Mock, patch

from keyring.errors import KeyringError, PasswordDeleteError

from oneway_cli.client import OneWayError, logout


class TestLogout(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Mock()
        self.session_patch = patch("oneway_cli.client.requests.Session", return_value=self.session)
        self.restore_patch = patch("oneway_cli.client.restore_session", return_value=False)
        self.clear_patch = patch("oneway_cli.client.clear_session")
        self.delete_patch = patch("oneway_cli.client.keyring.delete_password")
        self.config_path_patch = patch("oneway_cli.client.CONFIG_PATH")
        self.config_email_patch = patch("oneway_cli.client.configured_email", return_value=None)
        self.session_patch.start()
        self.restore_patch.start()
        self.mock_clear = self.clear_patch.start()
        self.mock_delete = self.delete_patch.start()
        self.mock_config_path = self.config_path_patch.start()
        self.mock_unlink = self.mock_config_path.unlink
        self.mock_config_email = self.config_email_patch.start()

    def tearDown(self) -> None:
        patch.stopall()

    @patch.dict("os.environ", {"ONEWAY_EMAIL": "user@example.com"})
    def test_forget_credentials_uses_environment_email(self) -> None:
        logout(forget_credentials=True)
        self.mock_delete.assert_called_once_with("oneway-cli", "user@example.com")
        self.mock_unlink.assert_called_once_with(missing_ok=True)

    def test_forget_credentials_ignores_missing_key(self) -> None:
        self.mock_config_email.return_value = "user@example.com"
        self.mock_delete.side_effect = PasswordDeleteError()
        logout(forget_credentials=True)
        self.mock_unlink.assert_called_once_with(missing_ok=True)

    def test_forget_credentials_reports_keyring_failure_after_local_logout(self) -> None:
        self.mock_config_email.return_value = "user@example.com"
        self.mock_delete.side_effect = KeyringError("unavailable")
        with self.assertRaises(OneWayError):
            logout(forget_credentials=True)
        self.mock_clear.assert_called_once()
        self.mock_unlink.assert_called_once_with(missing_ok=True)

    def test_logout_without_forget_keeps_keyring(self) -> None:
        logout()
        self.mock_delete.assert_not_called()
        self.mock_unlink.assert_not_called()


if __name__ == "__main__":
    unittest.main()
