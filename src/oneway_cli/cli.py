from __future__ import annotations

import contextlib
import json
import sys
from datetime import datetime
from importlib.metadata import version
from typing import Annotated, Any

import typer
from curl_cffi.requests import RequestsError
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from typer.core import TyperCommand, TyperGroup, TyperOption

from . import client


class SpanishTyperGroup(TyperGroup):
    def get_help_option(self, ctx: Any) -> TyperOption | None:
        option = super().get_help_option(ctx)
        if option is not None:
            option.help = "Mostrar esta ayuda y salir."
        return option


class SpanishTyperCommand(TyperCommand):
    def get_help_option(self, ctx: Any) -> TyperOption | None:
        option = super().get_help_option(ctx)
        if option is not None:
            option.help = "Mostrar esta ayuda y salir."
        return option


app = typer.Typer(no_args_is_help=True, add_completion=True, cls=SpanishTyperGroup)
console = Console()
error_console = Console(stderr=True)
VERSION = version("oneway-cli")


def fail(message: str) -> None:
    error_console.print(f"[red]Error:[/] {message}")
    raise typer.Exit(code=1)


def version_callback(value: bool) -> None:
    if value:
        console.print(VERSION)
        raise typer.Exit()


@app.callback()
def main(
    version_flag: Annotated[
        bool,
        typer.Option("--version", callback=version_callback, is_eager=True, help="Mostrar versión"),
    ] = False,
) -> None:
    """CLI no oficial de One Way Cargo."""


def _session_spinner() -> Any:
    if sys.stderr.isatty():
        return error_console.status("Estableciendo sesión...", spinner="dots")
    return contextlib.nullcontext()


def _login_spinner() -> Any:
    if sys.stderr.isatty():
        return error_console.status("Iniciando sesión...", spinner="dots")
    return contextlib.nullcontext()


def session_or_fail(interactive: bool = True) -> tuple[client.requests.Session, str]:
    try:
        with _session_spinner():
            return client.authenticated_session(interactive=interactive)
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
        raise AssertionError("unreachable")


def _serialize(obj: Any) -> Any:
    if hasattr(obj, "__dict__"):
        return {
            key: _serialize(value)
            for key, value in obj.__dict__.items()
            if not key.startswith("_")
        }
    if isinstance(obj, dict):
        return {key: _serialize(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [_serialize(value) for value in obj]
    return obj


def _format_cargos_cell(order: Any) -> str:
    charges = getattr(order, "charges", [])
    if not charges:
        return "-"
    lines: list[str] = []
    for charge in charges:
        label = escape(getattr(charge, "label", "") or "-")
        total = escape(getattr(charge, "total", "") or "-")
        status = escape(getattr(charge, "status", "") or "-")
        lines.append(f"{label}: {total} ({status})")
    return "\n".join(lines)


def _format_reempaques_cell(order: Any) -> str:
    packages = getattr(order, "repacked_packages", [])
    if not packages:
        return "-"
    lines: list[str] = []
    for package in packages:
        tracking = escape(getattr(package, "tracking", "") or "-")
        total = escape(getattr(package, "total", "") or "-")
        lines.append(f"{tracking} [strike]{total}[/]")
    return "\n".join(lines)


ORDERS_TABLE_MIN_WIDTH = 140


def _order_value(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    return text if text not in {"", "—", "–", "-"} else "-"


def _print_orders_compact(console: Console, orders_list: list[Any], total: str) -> None:
    for index, order in enumerate(orders_list, 1):
        heading = _order_value(order.tracking or order.warehouse)
        lines = [
            f"[bold cyan]{escape(_order_value(order.status))}[/]  "
            f"[dim]Warehouse:[/] {escape(_order_value(order.warehouse))}  "
            f"[dim]Total:[/] {escape(_order_value(order.total))}",
            f"[dim]Peso/Vol:[/] {escape(_order_value(order.weight))} / "
            f"{escape(_order_value(order.dimensions))}",
            f"[dim]Llegada USA:[/] {escape(_order_value(order.arrived_usa))}  "
            f"[dim]Llegada VEN:[/] {escape(_order_value(order.arrived_venezuela))}",
        ]
        notes = _order_value(order.notes)
        if notes != "-":
            lines.append(f"[dim]Notas:[/] {escape(notes)}")
        charges = getattr(order, "charges", [])
        if charges:
            lines.append(
                "[dim]Cargos:[/] "
                + "\n".join(
                    f"{escape(_order_value(charge.label))}: "
                    f"{escape(_order_value(charge.total))} "
                    f"({escape(_order_value(charge.status))})"
                    for charge in charges
                )
            )
        packages = getattr(order, "repacked_packages", [])
        if packages:
            lines.append(
                "[dim]Reempaques:[/] "
                + "\n".join(
                    f"{escape(_order_value(package.tracking))}: "
                    f"{escape(_order_value(package.total))}"
                    for package in packages
                )
            )
        console.print(
            Panel(
                "\n".join(lines),
                title=f"#{index} {escape(heading)}",
                title_align="left",
                padding=(0, 1),
            )
        )
    console.print(f"Total general: {escape(total)}")


def _print_orders(console: Console, orders_list: list[Any], total: str) -> None:
    if console.width < ORDERS_TABLE_MIN_WIDTH:
        _print_orders_compact(console, orders_list, total)
        return
    table = Table(
        title="Órdenes",
        caption=f"Total general: {escape(total)}",
        show_lines=True,
        pad_edge=False,
        collapse_padding=True,
    )
    table.add_column("Warehouse", style="cyan", no_wrap=True)
    table.add_column("Tracking", no_wrap=True)
    table.add_column("Estado", no_wrap=True)
    table.add_column("Peso/Vol", no_wrap=True)
    table.add_column("Llegada USA", no_wrap=True)
    table.add_column("Llegada VEN", no_wrap=True)
    table.add_column("Cargos", min_width=13, max_width=15, overflow="fold")
    table.add_column("Reempaques", min_width=13, max_width=15, overflow="fold")
    table.add_column("Total", no_wrap=True)

    for order in orders_list:
        table.add_row(
            order.warehouse,
            order.tracking,
            order.status,
            f"{order.weight}\n{order.dimensions}",
            order.arrived_usa,
            order.arrived_venezuela,
            _format_cargos_cell(order),
            _format_reempaques_cell(order),
            order.total,
        )

    console.print(table)


def _print_alerts(
    console: Console,
    alerts: list[Any],
    tracking: str | None = None,
    title: str | None = None,
) -> None:
    table = Table(title=title or (f"Alertas: {tracking}" if tracking else "Alertas"))
    table.add_column("Fecha", style="cyan")
    table.add_column("Tipo")
    if tracking is None:
        table.add_column("Tracking")
    table.add_column("Estado")
    table.add_column("ID")
    for alert in alerts:
        row = [alert.date, alert.type]
        if tracking is None:
            row.append(alert.tracking)
        alert_id = getattr(alert, "alert_id", "")
        row.extend([alert.status, alert_id[:8] if alert_id else "-"])
        table.add_row(*row)
    console.print(table)


def _format_timestamp(timestamp: float | int) -> str:
    return datetime.fromtimestamp(timestamp).astimezone().strftime("%Y-%m-%d %H:%M %Z")


TRACKING_FIELD_LABELS = {
    "weight": "Peso",
    "dimensions": "Dimensiones",
    "arrived_miami": "Llegada a Miami",
    "arrived_venezuela": "Llegada a Venezuela",
}


def _print_tracking_summary(console: Console, result: client.TrackingResult) -> None:
    summary = Table(title=f"Tracking {result.tracking}", show_header=False)
    summary.add_row("Llegada a Miami", result.arrived_miami)
    summary.add_row("Llegada a Venezuela", result.arrived_venezuela)
    summary.add_row("Peso", result.weight)
    summary.add_row("Dimensiones", result.dimensions)
    console.print(summary)


def _print_tracking_history(
    console: Console,
    history: list[dict[str, str]],
    title: str = "Historial",
) -> None:
    if not history:
        return
    table = Table(title=title)
    table.add_column("Fecha", style="cyan", no_wrap=True)
    table.add_column("Evento", style="bold")
    table.add_column("Detalle")
    for event in history:
        table.add_row(event["date"], event["title"], event["description"])
    console.print(table)


@app.command(cls=SpanishTyperCommand)
def login(
    email: Annotated[str | None, typer.Option("--email", help="Correo OneWayID")] = None,
) -> None:
    """Iniciar sesión y guardar credenciales en el llavero del sistema."""
    try:
        email, password = client.login_credentials(email)
        with _login_spinner():
            client.login(email, password)
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
    console.print("[green]Sesión iniciada y credenciales guardadas en el llavero del sistema.[/]")


@app.command(cls=SpanishTyperCommand)
def logout(
    forget_credentials: Annotated[
        bool, typer.Option("--forget-credentials", help="Eliminar correo y clave guardados")
    ] = False,
) -> None:
    """Cerrar sesión local y, opcionalmente, borrar credenciales guardadas."""
    try:
        client.logout(forget_credentials)
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
    console.print("[green]Sesión local eliminada.[/]")


@app.command("session-status", cls=SpanishTyperCommand)
def session_status() -> None:
    """Mostrar si la sesión guardada sigue activa y cuándo expira."""
    active, expires = client.session_status()
    if not active or expires is None:
        console.print("No hay una sesión activa.")
        return
    console.print(f"Sesión activa hasta {_format_timestamp(expires)}.")


@app.command("create-alert", cls=SpanishTyperCommand)
def create_alert(
    tracking: Annotated[str, typer.Argument(help="Número de tracking a registrar")],
    alert_types: Annotated[
        list[str],
        typer.Option(
            "--type",
            help="Repetible: aereo, maritimo, compactar, verification, quotation o hold",
        ),
    ],
    notes: Annotated[str, typer.Option("--notes", help="Notas para la alerta")] = "",
    accept_storage_fee: Annotated[
        bool, typer.Option("--accept-storage-fee", help="Aceptar cargos de almacenamiento cuando aplique")
    ] = False,
    yes: Annotated[bool, typer.Option("--yes", help="No pedir confirmación")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="No crear la alerta")] = False,
) -> None:
    """Crear una o más alertas para un tracking."""
    try:
        tracking = client.validate_tracking(tracking)
        requested: list[str] = []
        for raw_type in alert_types:
            alert_type = raw_type.lower()
            if alert_type in client.UNSUPPORTED_ALERT_TYPES:
                raise client.OneWayError("repack se habilitará cuando soporte varios trackings.")
            if alert_type not in client.ALERT_TYPES:
                raise client.OneWayError(f"Tipo inválido: {alert_type}.")
            if alert_type not in requested:
                if alert_type in client.FEE_CONSENT_TYPES and not accept_storage_fee:
                    raise client.OneWayError(
                        f"{client.ALERT_TYPES[alert_type]} requiere --accept-storage-fee."
                    )
                requested.append(alert_type)
        if not requested:
            raise client.OneWayError("Indica al menos un --type.")
        session, origin = session_or_fail()
        try:
            existing = client.alerts_for_tracking(session, tracking)
            missing = [
                alert_type
                for alert_type in requested
                if not client.alert_type_exists(existing, alert_type)
            ]
            if dry_run:
                action = ", ".join(client.ALERT_TYPES[alert_type] for alert_type in missing)
                console.print(f"Sesión: {origin}. Se crearían: {action or 'ninguna; ya existen'}.")
                return
            if not missing:
                console.print(f"Las alertas solicitadas ya existen para {tracking}.")
                return
            labels = ", ".join(client.ALERT_TYPES[alert_type] for alert_type in missing)
            if not yes and not typer.confirm(f"Crear alertas {labels} para {tracking}"):
                console.print("Cancelado.")
                return
            for alert_type in missing:
                try:
                    client.create_alert(session, tracking, alert_type, notes, accept_storage_fee)
                except client.AuthenticationExpired:
                    session.close()
                    session, _ = session_or_fail()
                    client.create_alert(session, tracking, alert_type, notes, accept_storage_fee)
                console.print(f"[green]Alerta {client.ALERT_TYPES[alert_type].lower()} creada:[/] {tracking}")
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))


@app.command("delete-alert", cls=SpanishTyperCommand)
def delete_alert(
    tracking: Annotated[
        str | None, typer.Argument(help="Número de tracking de la alerta")
    ] = None,
    alert_type: Annotated[
        str | None,
        typer.Option(
            "--type",
            help="Tipo de alerta: aereo, maritimo, compactar, verification, quotation o hold",
        ),
    ] = None,
    alert_id: Annotated[
        str | None,
        typer.Option("--id", help="ID de la alerta (completo o prefijo único)"),
    ] = None,
    yes: Annotated[bool, typer.Option("--yes", help="No pedir confirmación")] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Mostrar la alerta que se eliminaría sin eliminarla")
    ] = False,
) -> None:
    """Eliminar una alerta existente por tracking + tipo o por ID."""
    try:
        if alert_id is not None:
            if tracking is not None or alert_type is not None:
                raise client.OneWayError("Usa --id solo, o indica el tracking y --type.")
            alert_id = alert_id.strip()
            if not alert_id:
                raise client.OneWayError("Indica un ID de alerta válido.")
        else:
            if tracking is None:
                raise client.OneWayError("Indica el tracking y --type, o usa --id.")
            tracking = client.validate_tracking(tracking)
            if alert_type is None:
                raise client.OneWayError("Indica --type o usa --id.")
            alert_type = alert_type.lower()
            if alert_type in client.UNSUPPORTED_ALERT_TYPES or alert_type not in client.ALERT_TYPES:
                raise client.OneWayError(f"Tipo inválido: {alert_type}.")
        session, _ = session_or_fail()
        try:
            detail = client.select_alert(
                session,
                tracking=tracking,
                alert_type=alert_type,
                alert_id=alert_id,
            )
            alert = detail.alert
            short_id = alert.alert_id[:8] if alert.alert_id else "-"
            description = (
                f"{alert.type or 'Alerta'} ({alert.status}) para {alert.tracking}, "
                f"fecha {alert.date}, ID {short_id}"
            )
            if dry_run:
                console.print(f"Se eliminaría: {escape(description)}.")
                return
            if not yes and not typer.confirm(f"Eliminar la alerta {description}"):
                console.print("Cancelado.")
                return
            client.delete_alert_detail(session, detail)
            console.print(
                f"[green]Alerta eliminada:[/] {escape(description)}."
            )
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))


@app.command(cls=SpanishTyperCommand)
def alerts(
    tracking: Annotated[
        str | None, typer.Argument(help="Número de tracking a consultar (opcional)")
    ] = None,
    all_alerts: Annotated[
        bool, typer.Option("--all", help="Listar las alertas de todos los trackings")
    ] = False,
    status_filter: Annotated[
        str | None, typer.Option("--status", help="Filtrar por estado (ej. Pendiente, Atendida)")
    ] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Emitir JSON")] = False,
) -> None:
    """Listar las alertas de un tracking o de toda la cuenta."""
    try:
        if tracking is not None and all_alerts:
            raise client.OneWayError("Indica un tracking o --all, no ambos.")
        if tracking is not None:
            tracking = client.validate_tracking(tracking)
        session, _ = session_or_fail()
        try:
            details = client.alert_details(session, tracking)
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
        return
    result = [detail.alert for detail in details]
    if status_filter:
        needle = client.normalize_search_text(status_filter)
        result = [
            alert for alert in result
            if needle in client.normalize_search_text(alert.status)
        ]
    if as_json:
        console.print_json(data=_serialize(result))
        return
    if not result:
        if tracking is not None:
            console.print(f"No hay alertas para {tracking}.")
        elif status_filter:
            console.print(f"No hay alertas con estado {status_filter}.")
        else:
            console.print("No hay alertas.")
        return
    title = (
        f"Alertas: {tracking}"
        if tracking is not None
        else f"Alertas: todos los trackings ({len(result)})"
    )
    _print_alerts(console, result, tracking, title=title)


@app.command(cls=SpanishTyperCommand)
def track(
    tracking: Annotated[str, typer.Argument(help="Número de tracking a consultar")],
    as_json: Annotated[bool, typer.Option("--json", help="Emitir JSON")] = False,
    changes: Annotated[
        bool,
        typer.Option(
            "--changes",
            help="Comparar con la última consulta guardada y actualizar el estado local",
        ),
    ] = False,
) -> None:
    """Consultar el estado, peso, dimensiones e historial de un tracking."""
    try:
        tracking = client.validate_tracking(tracking)
        session, _ = session_or_fail()
        try:
            if changes:
                report = client.tracking_changes(session, tracking)
            else:
                result = client.lookup_tracking(session, tracking)
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
        return
    if changes:
        if as_json:
            console.print_json(data=_serialize(report))
            return
        _print_tracking_summary(console, report.result)
        if report.first_check:
            console.print("Primera consulta guardada; no hay una consulta anterior para comparar.")
            _print_tracking_history(console, report.result.history)
            return
        if report.previous_checked_at is not None:
            console.print(
                f"Cambios desde la consulta del {_format_timestamp(report.previous_checked_at)}:"
            )
        if report.changed_fields:
            changes_table = Table(title="Datos actualizados")
            changes_table.add_column("Campo")
            changes_table.add_column("Antes")
            changes_table.add_column("Ahora")
            for change in report.changed_fields:
                changes_table.add_row(
                    TRACKING_FIELD_LABELS.get(change.field, change.field),
                    change.previous,
                    change.current,
                )
            console.print(changes_table)
        if report.new_events:
            _print_tracking_history(console, report.new_events, title="Movimientos nuevos")
        else:
            console.print("Sin movimientos nuevos.")
        return
    if as_json:
        console.print_json(data=_serialize(result))
        return
    _print_tracking_summary(console, result)
    _print_tracking_history(console, result.history)


@app.command(cls=SpanishTyperCommand)
def summary(
    as_json: Annotated[bool, typer.Option("--json", help="Emitir JSON")] = False,
) -> None:
    """Mostrar un resumen de órdenes activas, trackings y alertas pendientes."""
    try:
        session, _ = session_or_fail()
        try:
            result = client.summary(session)
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
        return
    if as_json:
        console.print_json(data=_serialize(result))
        return
    if result.orders:
        _print_orders(console, result.orders, result.total)
    else:
        console.print("No hay órdenes activas.")
    console.print()
    console.print("[bold]Trackings[/]")
    if not result.trackings:
        console.print("No hay trackings para mostrar.")
    for brief in result.trackings:
        tracking = escape(brief.tracking)
        if brief.error:
            console.print(f"• [cyan]{tracking}[/]: no disponible ({escape(brief.error)})")
        elif brief.latest_event:
            event = brief.latest_event
            console.print(
                f"• [cyan]{tracking}[/]: {escape(event.get('title', ''))} — "
                f"{escape(event.get('date', ''))}"
            )
            if event.get("description"):
                console.print(f"  {escape(event['description'])}")
        else:
            console.print(f"• [cyan]{tracking}[/]: sin movimientos")
    console.print()
    if result.pending_alerts:
        _print_alerts(
            console,
            result.pending_alerts,
            None,
            title=f"Alertas pendientes ({len(result.pending_alerts)})",
        )
    else:
        console.print("No hay alertas pendientes.")


@app.command(cls=SpanishTyperCommand)
def orders(
    as_json: Annotated[bool, typer.Option("--json", help="Emitir JSON")] = False,
    status_filter: Annotated[
        str | None, typer.Option("--status", help="Filtrar por estado exacto o parcial")
    ] = None,
    all_rows: Annotated[
        bool,
        typer.Option(
            "--all",
            help="Incluir órdenes principales pagadas (cargos y reempaques permanecen anidados)",
        ),
    ] = False,
) -> None:
    """Listar las órdenes principales del panel de cuentas."""
    try:
        session, _ = session_or_fail()
        try:
            result: Any = client.orders(session)
        finally:
            session.close()
    except (client.OneWayError, RequestsError) as error:
        fail(str(error))
        return

    if not hasattr(result, "orders"):
        fail("La respuesta del panel de órdenes no tiene el formato esperado.")
        return

    orders_list = list(result.orders)
    global_total = getattr(result, "total", "-")

    if status_filter:
        needle = status_filter.lower()
        orders_list = [order for order in orders_list if needle in order.status.lower()]
    elif not all_rows:
        orders_list = [order for order in orders_list if order.status.lower() != "pagado"]

    if as_json:
        console.print_json(data=_serialize({"orders": orders_list, "total": global_total}))
        return

    if not orders_list:
        console.print("No se encontraron órdenes con los filtros indicados.")
        return

    _print_orders(console, orders_list, global_total)


if __name__ == "__main__":
    app()
