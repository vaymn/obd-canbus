from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.text import Text
from threading import Event
from obd.pids import PIDS_BY_NAME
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

# (libellé, nom de la valeur, décimales ; None = durée hh:mm:ss).
# Les unités viennent de la table des PIDs (obd/pids.py).
DETAIL_ROWS = (
    ("Température liquide refroidissement", "coolant_temp", 1),
    ("Température air admission", "intake_temp", 1),
    ("Température huile", "oil_temp", 1),
    ("Température extérieure", "ambient_temp", 1),
    ("Charge moteur", "engine_load", 1),
    ("Position accélérateur", "throttle_position", 1),
    ("Niveau carburant", "fuel_level", 1),
    ("Tension calculateur", "control_voltage", 2),
    ("Débit d'air MAF", "maf", 2),
    ("Avance allumage", "ignition_timing", 1),
    ("Temps moteur", "engine_runtime", None),
    ("Débit carburant", "fuel_rate", 2),
)


def format_reading(name, value, decimals):
    if decimals is None:
        return format_duration(value)
    return format_value(value, decimals, PIDS_BY_NAME[name].unit)


def render_dashboard(snapshot):
    table = Table(title="Combiné d'instruments", expand=True)
    table.add_column("Information", style="cyan", no_wrap=True)
    table.add_column("Valeur", style="white")

    table.add_row("Vitesse", gauge(snapshot.speed, 200, 40, PIDS_BY_NAME["speed"].unit, "speed" in snapshot.stale))
    table.add_row("Régime moteur", gauge(snapshot.rpm, 10000, 40, PIDS_BY_NAME["rpm"].unit, "rpm" in snapshot.stale))
    table.add_section()

    for label, name, decimals in DETAIL_ROWS:
        text = Text(format_reading(name, getattr(snapshot, name), decimals))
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
