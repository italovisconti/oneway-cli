"""Tests for the account summary module."""

import unittest
from unittest.mock import Mock, patch

from oneway_cli.client import (
    Alert,
    AlertDetail,
    OneWayError,
    Order,
    OrdersResult,
    TrackingResult,
    summary,
)

TRACKING_A = "TBA123456"
TRACKING_B = "TBA999999"


def _order(tracking: str, status: str, *, is_detail: bool = False) -> Order:
    return Order(
        warehouse="SB-1",
        status=status,
        tracking=tracking,
        dimensions="1x1x1",
        weight="1 lb",
        arrived_usa="d1",
        arrived_venezuela="d2",
        notes="",
        total="$10,00",
        is_detail=is_detail,
        order_uuid="uuid",
        charges=[],
        repacked_packages=[],
    )


class TestSummary(unittest.TestCase):
    def test_active_orders_latest_events_and_pending_alerts(self) -> None:
        orders_result = OrdersResult(
            orders=[
                _order(TRACKING_A, "Por Pagar"),
                _order(TRACKING_A, "En almacén"),
                _order("TBA555555", "Pagado"),
                _order("TBA777777", "En almacén", is_detail=True),
                _order(TRACKING_B, "En almacén"),
            ],
            total="$30,00",
        )
        tracking_a = TrackingResult(
            TRACKING_A, "1 lb", "1x1x1", "d1", "d2",
            [
                {"date": "d1", "title": "Recibido", "description": "a"},
                {"date": "d2", "title": "Liberado", "description": "b"},
            ],
        )
        alerts = [
            AlertDetail(Alert("d", "Compactar", TRACKING_A, "Pendiente", "id1"), None),
            AlertDetail(Alert("d", "Envio Aereo", TRACKING_A, "Atendida", "id2"), None),
            AlertDetail(Alert("d", "Envio Aereo", TRACKING_B, "Pendiente", "id3"), None),
        ]
        session = Mock()
        with patch("oneway_cli.client.orders", return_value=orders_result):
            with patch(
                "oneway_cli.client.lookup_tracking",
                side_effect=[tracking_a, OneWayError("tracking no disponible")],
            ):
                with patch("oneway_cli.client.alert_details", return_value=alerts):
                    result = summary(session)

        self.assertEqual([order.status for order in result.orders], ["Por Pagar", "En almacén", "En almacén"])
        self.assertEqual(result.total, "$30,00")
        self.assertEqual(len(result.trackings), 2)
        self.assertEqual(result.trackings[0].tracking, TRACKING_A)
        self.assertEqual(result.trackings[0].latest_event["title"], "Liberado")
        self.assertEqual(result.trackings[1].tracking, TRACKING_B)
        self.assertIn("no disponible", result.trackings[1].error or "")
        self.assertEqual([alert.alert_id for alert in result.pending_alerts], ["id1", "id3"])


if __name__ == "__main__":
    unittest.main()
