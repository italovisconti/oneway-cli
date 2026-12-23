"""Tests for CLI validation and human-readable output."""

import io
import unittest
from unittest.mock import patch

from rich.console import Console
from typer.testing import CliRunner

from oneway_cli.cli import _print_orders, app
from oneway_cli.client import Order, OrderCharge, RepackedPackage


class TestCreateAlertCli(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = CliRunner()

    def test_fee_consent_checked_before_requesting_session(self) -> None:
        with patch("oneway_cli.cli.session_or_fail") as session_or_fail:
            result = self.runner.invoke(
                app, ["create-alert", "ABC123456", "--type", "verification"]
            )
        self.assertEqual(result.exit_code, 1)
        self.assertIn("--accept-storage-fee", result.output)
        session_or_fail.assert_not_called()

    def test_fee_consent_checked_before_creating_any_alert(self) -> None:
        with patch("oneway_cli.cli.session_or_fail") as session_or_fail:
            result = self.runner.invoke(
                app,
                [
                    "create-alert", "ABC123456",
                    "--type", "aereo", "--type", "hold", "--dry-run",
                ],
            )
        self.assertEqual(result.exit_code, 1)
        self.assertIn("--accept-storage-fee", result.output)
        session_or_fail.assert_not_called()


def _sample_order() -> Order:
    return Order(
        warehouse="SB-449961",
        status="Por Pagar",
        tracking="TBA337653282780",
        dimensions="11 x 8 x 2",
        weight="2 lb",
        arrived_usa="16/12/2026",
        arrived_venezuela="23/12/2026 Carga desconsolidada.",
        notes="Declinada",
        total="$11,00",
        is_detail=False,
        order_uuid="uuid",
        charges=[OrderCharge("SB-449961", "Pendiente", "Repack Fee", "$2,00")],
        repacked_packages=[
            RepackedPackage(
                "SB-449961", "TBA337653282780", "11 x 8 x 2", "2 lb",
                "16/12/2026", "23/12/2026", "$10,00",
            )
        ],
    )


class TestOrdersOutput(unittest.TestCase):
    def _render(self, width: int) -> str:
        output = io.StringIO()
        console = Console(file=output, width=width, color_system=None)
        _print_orders(console, [_sample_order()], "$11,00")
        return output.getvalue()

    def test_narrow_output_keeps_all_order_details_visible(self) -> None:
        output = self._render(80)
        for expected in (
            "TBA337653282780", "Por Pagar", "SB-449961", "2 lb", "11 x 8 x 2",
            "Llegada USA", "16/12/2026", "Carga desconsolidada.", "Declinada",
            "Repack Fee", "$2,00", "$10,00", "Total general: $11,00",
        ):
            self.assertIn(expected, output)

    def test_wide_output_uses_table(self) -> None:
        output = self._render(180)
        for expected in ("Warehouse", "Tracking", "Estado", "Cargos", "Reempaques"):
            self.assertIn(expected, output)


if __name__ == "__main__":
    unittest.main()
