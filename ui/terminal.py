from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.text import Text
from threading import Event
from vehicle.vehicle_service import VehicleService


class TerminalUi:
    def __init__(self, vehicle_service: VehicleService):
        self._vehicle_service = vehicle_service
        self._console = Console()        

    def display(self, stop_signal: Event):
        with Live(console=self._console, refresh_per_second=10) as live:
            while not stop_signal.is_set():
                snapshot = self._vehicle_service.get_vehicle_snapshot()
                live.update(render_dashboard(snapshot))

                stop_signal.wait(0.1)


STALE_STYLE = "dim strike"

# (libellé, nom de la valeur, fonction de formatage)
DETAIL_ROWS = (
    ("Température liquide refroidissement", "coolant_temp", lambda v: format_value(v, 1, "°C")),
    ("Température air admission", "intake_temp", lambda v: format_value(v, 1, "°C")),
    ("Température huile", "oil_temp", lambda v: format_value(v, 1, "°C")),
    ("Température extérieure", "ambient_temp", lambda v: format_value(v, 1, "°C")),
    ("Charge moteur", "engine_load", lambda v: format_value(v, 1, "%")),
    ("Position accélérateur", "throttle_position", lambda v: format_value(v, 1, "%")),
    ("Niveau carburant", "fuel_level", lambda v: format_value(v, 1, "%")),
    ("Tension calculateur", "control_voltage", lambda v: format_value(v, 2, "V")),
    ("Débit d'air MAF", "maf", lambda v: format_value(v, 2, "g/s")),
    ("Avance allumage", "ignition_timing", lambda v: format_value(v, 1, "°")),
    ("Temps moteur", "engine_runtime", lambda v: format_duration(v)),
    ("Débit carburant", "fuel_rate", lambda v: format_value(v, 2, "L/h")),
)


def render_dashboard(snapshot):
    table = Table(title="Combiné d'instruments", expand=True)
    table.add_column("Information", style="cyan", no_wrap=True)
    table.add_column("Valeur", style="white")

    table.add_row("Vitesse", gauge(snapshot.speed, 200, 40, "km/h", "speed" in snapshot.stale))
    table.add_row("Régime moteur", gauge(snapshot.rpm, 10000, 40, "tr/min", "rpm" in snapshot.stale))
    table.add_section()

    for label, name, formatter in DETAIL_ROWS:
        text = Text(formatter(getattr(snapshot, name)))
        if name in snapshot.stale:
            text.stylize(STALE_STYLE)
        table.add_row(label, text)

    if snapshot.stale:
        table.caption = "Valeurs barrées : non rafraîchies récemment"

    return table


def gauge(value, maximum, width, unit, stale=False):
    if value is None:
        return Text(f"{'░' * width}  -- {unit}", style="dim")

    bounded_value = max(0, min(float(value), maximum))
    filled = round(bounded_value / maximum * width)
    bar = "█" * filled + "░" * (width - filled)

    result = Text()
    result.append(f"{bar}  ", style="dim" if stale else "green")
    result.append(f"{bounded_value:.0f} {unit}", style=STALE_STYLE if stale else "")
    return result


def format_value(value, decimals, unit):
    if value is None:
        return "--"
    return f"{value:.{decimals}f} {unit}"


def format_duration(seconds):
    if seconds is None:
        return "--"

    total_seconds = int(seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
