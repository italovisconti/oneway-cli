"""Tests for tracking change detection and local snapshots."""

import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from oneway_cli.client import (
    TRACKING_SNAPSHOTS_PATH,
    TrackingResult,
    compare_tracking,
    tracking_changes,
)

TRK = "TBA123456"
EVENT_1 = {"date": "d1", "title": "Recibido", "description": "en Miami"}
EVENT_2 = {"date": "d2", "title": "Liberado", "description": "de aduana"}
EVENT_3 = {"date": "d3", "title": "En retiro", "description": "listo"}


class TestCompareTracking(unittest.TestCase):
    def test_first_check_has_no_diff(self) -> None:
        current = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1])
        report = compare_tracking(None, current)
        self.assertTrue(report.first_check)
        self.assertEqual(report.new_events, [])
        self.assertEqual(report.changed_fields, [])

    def test_detects_new_events_and_changed_fields(self) -> None:
        previous = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1, EVENT_2])
        current = TrackingResult(TRK, "2 lb", "1x1x1", "d1", "d2", [EVENT_1, EVENT_2, EVENT_3])
        report = compare_tracking(previous, current, previous_checked_at=123.0)
        self.assertFalse(report.first_check)
        self.assertEqual(report.new_events, [EVENT_3])
        self.assertEqual(report.changed_fields[0].field, "weight")
        self.assertEqual(report.changed_fields[0].previous, "1 lb")
        self.assertEqual(report.changed_fields[0].current, "2 lb")
        self.assertEqual(report.previous_checked_at, 123.0)

    def test_no_changes(self) -> None:
        result = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1])
        report = compare_tracking(result, result)
        self.assertFalse(report.first_check)
        self.assertEqual(report.new_events, [])
        self.assertEqual(report.changed_fields, [])

    def test_unchanged_history_is_not_reported_as_new(self) -> None:
        previous = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1, EVENT_1])
        current = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1, EVENT_1])
        self.assertEqual(compare_tracking(previous, current).new_events, [])


class TestTrackingChanges(unittest.TestCase):
    def test_saves_snapshot_privately_and_reports_changes_on_next_check(self) -> None:
        first = TrackingResult(TRK, "1 lb", "1x1x1", "d1", "d2", [EVENT_1])
        second = TrackingResult(TRK, "2 lb", "1x1x1", "d1", "d2", [EVENT_1, EVENT_2])
        with tempfile.TemporaryDirectory() as temporary:
            config_dir = Path(temporary)
            snapshot_path = config_dir / TRACKING_SNAPSHOTS_PATH.name
            with patch("oneway_cli.client.CONFIG_DIR", config_dir):
                with patch("oneway_cli.client.TRACKING_SNAPSHOTS_PATH", snapshot_path):
                    with patch("oneway_cli.client.lookup_tracking", side_effect=[first, second]):
                        with patch("oneway_cli.client.time.time", return_value=500.0):
                            session = Mock()
                            report_1 = tracking_changes(session, TRK)
                            self.assertTrue(report_1.first_check)
                            self.assertTrue(snapshot_path.exists())
                            self.assertEqual(stat.S_IMODE(snapshot_path.stat().st_mode), 0o600)
                            report_2 = tracking_changes(session, TRK)

        self.assertFalse(report_2.first_check)
        self.assertEqual(report_2.new_events, [EVENT_2])
        self.assertEqual([change.field for change in report_2.changed_fields], ["weight"])
        self.assertIsNotNone(report_2.previous_checked_at)


if __name__ == "__main__":
    unittest.main()
