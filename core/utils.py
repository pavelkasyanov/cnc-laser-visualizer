import math

from PySide6.QtCore import QPointF
from core.models import GCodeCommand

def calculate_arc_points(
        start_x:float| int,
        start_y: float| int,
        cmd: GCodeCommand,
        max_step: float | int = 2.0) -> list[QPointF]:
    if cmd.i is None or cmd.j is None:
        raise ValueError(
            f"{cmd.cmd_type}: отсутствуют параметры I/J "
            f"(строка {cmd.line_idx + 1})"
        )

    center_x = start_x + cmd.i
    center_y = start_y + cmd.j

    radius = math.hypot(cmd.i, cmd.j)

    if radius <= 1e-9:
        raise ValueError("Радиус дуги не может быть равен нулю")

    start_angle = math.atan2(
        start_y - center_y,
        start_x - center_x
    )

    end_angle = math.atan2(
        cmd.y - center_y,
        cmd.x - center_x
    )


    if cmd.cmd_type == "G02":
        sweep = (start_angle - end_angle) % (2 * math.pi)
        sweep = -sweep
    else:
        sweep = (end_angle - start_angle) % (2 * math.pi)

    # Совпадение начальной и конечной точек означает полный круг
    if math.hypot(cmd.x - start_x, cmd.y - start_y) < 1e-7:
        sweep = -2 * math.pi if cmd.cmd_type == "G02" else 2 * math.pi

    max_step = max(max_step, 0.01)

    max_angle = 2 * math.asin(
        min(1.0, max_step / (2 * radius))
    )

    segments = max(
        1,
        math.ceil(abs(sweep) / max_angle)
    )

    points = []

    for n in range(1, segments + 1):
        angle = start_angle + sweep * n / segments

        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)

        points.append(QPointF(x, y))

    # Последнюю точку фиксируем точно по G-code
    points[-1] = QPointF(cmd.x, cmd.y)

    return points



def build_motion_path(commands: list[GCodeCommand]) -> list[tuple[QPointF, str, int]]:
    motion = []

    prev_x = 0.0
    prev_y = 0.0

    for cmd in commands:

        print(
            f"Команда: {cmd.cmd_type} | "
            f"Начало: ({prev_x}, {prev_y}) | "
            f"Конец: ({cmd.x}, {cmd.y}) | "
            f"I={cmd.i}, J={cmd.j}"
        )

        if cmd.cmd_type in ("G02", "G03"):

            points = calculate_arc_points(
                prev_x,
                prev_y,
                cmd
            )

            for point in points:
                motion.append((
                    point,
                    cmd.cmd_type,
                    cmd.line_idx
                ))

        else:
            motion.append((
                QPointF(cmd.x, cmd.y),
                cmd.cmd_type,
                cmd.line_idx
            ))

        prev_x = cmd.x
        prev_y = cmd.y

    return motion

