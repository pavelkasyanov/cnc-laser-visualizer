from dataclasses import dataclass


@dataclass(slots=True)
class GCodeCommand:
    """Структура для хранения одного кадра (шага) движения."""
    cmd_type: str  # 'G00' (холостой ход) или 'G01' (резка)
    x: float
    y: float
    line_idx: int

    i: float | None = None
    j: float | None = None