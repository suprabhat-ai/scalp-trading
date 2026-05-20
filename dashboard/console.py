"""
Rich terminal dashboard — live signal feed with color coding.
"""
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich import box
from collections import deque
from signals.engine import Signal

MAX_ROWS = 30
_console = Console()
_signals: deque[Signal] = deque(maxlen=MAX_ROWS)


def _build_table() -> Table:
    table = Table(
        title="[bold]Scalp Trading Signals[/bold]",
        box=box.ROUNDED,
        show_lines=True,
        expand=True,
    )
    table.add_column("Time", style="dim", width=10)
    table.add_column("Symbol", width=16)
    table.add_column("TF", width=4)
    table.add_column("Signal", width=6)
    table.add_column("Price", justify="right", width=10)
    table.add_column("Score", justify="right", width=6)
    table.add_column("Reasons")

    for s in reversed(_signals):
        tf_label = f"{s.timeframe // 60}m" if s.timeframe >= 60 else f"{s.timeframe}s"
        color = "green" if s.direction == "BUY" else "red"
        table.add_row(
            s.timestamp.strftime("%H:%M:%S"),
            s.symbol,
            tf_label,
            f"[{color} bold]{s.direction}[/{color} bold]",
            f"{s.price:.2f}",
            f"[{color}]{s.score:+d}[/{color}]",
            ", ".join(s.reasons),
        )
    return table


class ConsoleDashboard:
    def __init__(self):
        self._live = Live(_build_table(), refresh_per_second=2, console=_console)

    def start(self):
        self._live.start()

    def stop(self):
        self._live.stop()

    def add_signal(self, signal: Signal):
        _signals.append(signal)
        self._live.update(_build_table())
