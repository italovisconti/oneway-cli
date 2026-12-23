"""Tests for the local session status report."""

import unittest
from unittest.mock import patch

from oneway_cli.client import session_status


def cookie(name, expires=None):
    return {
        "name": name, "value": "value", "domain": "onewaycargo.net",
        "path": "/", "secure": True, "expires": expires,
    }


class TestSessionStatus(unittest.TestCase):
    @patch("oneway_cli.client.time.time", return_value=5000)
    @patch("oneway_cli.client.session_payload")
    def test_local_expiry_takes_precedence_over_later_cookie_expiry(self, payload, _time):
        payload.return_value = {
            "saved_at": 1000,
            "cookies": [cookie("XSRF-TOKEN", 9000), cookie("one_way_cargo_session", 9000)],
        }
        self.assertEqual(session_status(), (False, 4600))

    @patch("oneway_cli.client.time.time", return_value=2000)
    @patch("oneway_cli.client.session_payload")
    def test_cookie_expiry_takes_precedence_when_earlier(self, payload, _time):
        payload.return_value = {
            "saved_at": 1000,
            "cookies": [cookie("XSRF-TOKEN", 3000), cookie("one_way_cargo_session", 9000)],
        }
        self.assertEqual(session_status(), (True, 3000))

    @patch("oneway_cli.client.session_payload")
    def test_incomplete_session_is_not_reported_as_valid(self, payload):
        payload.return_value = {"saved_at": 1000, "cookies": [cookie("XSRF-TOKEN", 9000)]}
        self.assertEqual(session_status(), (False, None))
