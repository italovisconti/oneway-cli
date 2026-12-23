"""Tests for transient retry on read-only requests."""

import unittest
from unittest.mock import Mock, patch

from curl_cffi.requests import RequestsError
from curl_cffi.requests.exceptions import HTTPError

from oneway_cli.client import (
    ALERTS_URL,
    TRACKING_URL,
    lookup_tracking,
    protected_get,
)


def _response(status: int = 200, url: str = ALERTS_URL, text: str = "ok") -> Mock:
    response = Mock(status_code=status, url=url, text=text, headers={})
    response.raise_for_status.return_value = None
    return response


class TestProtectedGetRetry(unittest.TestCase):
    @patch("oneway_cli.client.time.sleep")
    def test_retries_once_after_network_error(self, sleep: Mock) -> None:
        session = Mock()
        good = _response()
        session.get.side_effect = [RequestsError("timeout"), good]
        result = protected_get(session, ALERTS_URL)
        self.assertIs(result, good)
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_called_once()

    @patch("oneway_cli.client.time.sleep")
    def test_retries_once_after_5xx(self, sleep: Mock) -> None:
        session = Mock()
        good = _response()
        session.get.side_effect = [_response(status=503), good]
        result = protected_get(session, ALERTS_URL)
        self.assertIs(result, good)
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_called_once()

    @patch("oneway_cli.client.time.sleep")
    def test_gives_up_after_two_network_errors(self, sleep: Mock) -> None:
        session = Mock()
        session.get.side_effect = [RequestsError("timeout"), RequestsError("timeout")]
        with self.assertRaises(RequestsError):
            protected_get(session, ALERTS_URL)
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_called_once()

    @patch("oneway_cli.client.time.sleep")
    def test_does_not_retry_4xx(self, sleep: Mock) -> None:
        session = Mock()
        bad = _response(status=404)
        bad.raise_for_status.side_effect = HTTPError("404")
        session.get.return_value = bad
        with self.assertRaises(HTTPError):
            protected_get(session, ALERTS_URL)
        self.assertEqual(session.get.call_count, 1)
        sleep.assert_not_called()


class TestReadOnlyPostRetry(unittest.TestCase):
    @patch("oneway_cli.client.time.sleep")
    def test_tracking_lookup_post_retries_once(self, sleep: Mock) -> None:
        session = Mock()
        page = _response(text='<meta name="csrf-token" content="tok">', url=TRACKING_URL)
        session.get.return_value = page
        post_response = _response(status=200, url=TRACKING_URL)
        post_response.json.return_value = {"uuid": "x", "peso": "1 lb"}
        session.post.side_effect = [RequestsError("timeout"), post_response]
        with patch("oneway_cli.client.save_session"):
            result = lookup_tracking(session, "TBA123456")
        self.assertEqual(result.weight, "1 lb")
        self.assertEqual(session.post.call_count, 2)
        sleep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
