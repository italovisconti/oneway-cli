"""Tests for listing all alerts, IDs and pagination."""

import io
import unittest
from unittest.mock import Mock, patch

from rich.console import Console

from oneway_cli.cli import _print_alerts
from oneway_cli.client import (
    ALERTS_URL,
    Alert,
    AlertDetail,
    alert_details,
    next_alerts_page_url,
    parse_alert_details_html,
    parse_alerts_html,
)

TRACKING_A = "TBA337653282780"
TRACKING_B = "9334611047400045776940"
EDIT_A = "https://onewaycargo.net/onewayidv2/alert/17133c92-d8cd-47ce-9872-4e3780697729/edit"
VIEW_B = "https://onewaycargo.net/onewayidv2/alert/0352a23e-1951-44c6-a6b9-349a8cdae300"


def _table(*rows: str) -> str:
    return f"<html><body><table><tbody>{''.join(rows)}</tbody></table></body></html>"


def _row(date: str, kind: str, tracking: str, status: str, href: str) -> str:
    return (
        f"<tr><td>{date}</td><td>{kind}</td><td>{tracking}</td>"
        f"<td>{status}</td><td><a href=\"{href}\">ver</a></td></tr>"
    )


class TestParseAllAlerts(unittest.TestCase):
    def setUp(self) -> None:
        self.html = _table(
            _row("23/12/2026", "Compactar", TRACKING_B, "Pendiente", EDIT_A),
            _row("15/12/2026", "Envio Aereo", TRACKING_A, "Atendida", VIEW_B),
        )

    def test_all_rows_and_ids_without_tracking_filter(self) -> None:
        details = parse_alert_details_html(self.html)
        self.assertEqual(len(details), 2)
        self.assertEqual(details[0].alert.alert_id, "17133c92-d8cd-47ce-9872-4e3780697729")
        self.assertIsNotNone(details[0].edit_url)
        self.assertEqual(details[1].alert.alert_id, "0352a23e-1951-44c6-a6b9-349a8cdae300")
        self.assertIsNone(details[1].edit_url)

    def test_parse_alerts_without_tracking_returns_all(self) -> None:
        alerts = parse_alerts_html(self.html)
        self.assertEqual([alert.tracking for alert in alerts], [TRACKING_B, TRACKING_A])

    def test_tracking_filter_still_works(self) -> None:
        alerts = parse_alerts_html(self.html, TRACKING_A)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].alert_id, "0352a23e-1951-44c6-a6b9-349a8cdae300")

    def test_follows_relative_siguiente_link(self) -> None:
        html = '<a href="/onewayidv2/alerts?page=2">Siguiente</a>'
        self.assertEqual(
            next_alerts_page_url(html, ALERTS_URL),
            "https://onewaycargo.net/onewayidv2/alerts?page=2",
        )

    def test_external_next_link_is_ignored(self) -> None:
        html = '<a rel="next" href="https://example.com/alerts?page=2">Siguiente</a>'
        self.assertIsNone(next_alerts_page_url(html, ALERTS_URL))

    def test_alert_details_paginates_and_deduplicates(self) -> None:
        first = Mock(
            url=ALERTS_URL,
            text=_table(
                _row("23/12/2026", "Compactar", TRACKING_B, "Pendiente", EDIT_A),
            ) + '<a href="/onewayidv2/alerts?page=2">Siguiente</a>',
        )
        second = Mock(
            url=f"{ALERTS_URL}?page=2",
            text=_table(
                _row("23/12/2026", "Compactar", TRACKING_B, "Pendiente", EDIT_A),
                _row("15/12/2026", "Envio Aereo", TRACKING_A, "Atendida", VIEW_B),
            ),
        )
        session = Mock()
        with patch("oneway_cli.client.protected_get", side_effect=[first, second]) as get:
            with patch("oneway_cli.client.save_session"):
                alerts = alert_details(session)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0].alert.alert_id, "17133c92-d8cd-47ce-9872-4e3780697729")
        self.assertEqual(alerts[1].alert.alert_id, "0352a23e-1951-44c6-a6b9-349a8cdae300")


class TestPrintAlerts(unittest.TestCase):
    def test_all_alerts_table_includes_tracking_and_short_id(self) -> None:
        output = io.StringIO()
        console = Console(file=output, width=140, color_system=None)
        _print_alerts(
            console,
            [
                Alert(
                    "23/12/2026", "Compactar", TRACKING_B, "Pendiente",
                    "17133c92-d8cd-47ce-9872-4e3780697729",
                )
            ],
            None,
        )
        rendered = output.getvalue()
        self.assertIn(TRACKING_B, rendered)
        self.assertIn("17133c92", rendered)
        self.assertNotIn("17133c92-d8cd-47ce-9872-4e3780697729", rendered)


if __name__ == "__main__":
    unittest.main()
