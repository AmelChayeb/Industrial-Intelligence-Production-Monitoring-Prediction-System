from __future__ import annotations

from datetime import date

from extensions import socketio
from dashboard_kpis import build_daily_kpis

HEARTBEAT_SECONDS = 60

_connected_clients = 0


def emit_kpi_update(reference_date: date | None = None) -> None:
    """Push the latest daily KPIs to every connected dashboard client.

    Reuses build_daily_kpis() as-is — same payload shape as GET
    /api/warda/daily — so the frontend needs no new parsing logic.
    """
    if _connected_clients <= 0:
        return
    payload = build_daily_kpis(reference_date or date.today())
    socketio.emit("kpi_update", payload)


def _heartbeat_loop() -> None:
    while True:
        socketio.sleep(HEARTBEAT_SECONDS)
        emit_kpi_update()


def start_heartbeat() -> None:
    socketio.start_background_task(_heartbeat_loop)


@socketio.on("connect")
def _on_connect() -> None:
    global _connected_clients
    _connected_clients += 1


@socketio.on("disconnect")
def _on_disconnect() -> None:
    global _connected_clients
    _connected_clients = max(0, _connected_clients - 1)
