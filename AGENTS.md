# Project guide

## Overview

This is a small PySide6 desktop application for visualizing and simulating CNC laser-cutting G-code. The UI is in Russian. The application starts with `python main.py` and currently depends only on the pinned `PySide6==6.12.1` package in `requirements.txt`.

## Structure

- `main.py` — creates the `QApplication`, opens `MainWindow`, and runs the Qt event loop.
- `core/main_window.py` — owns the UI, G-code editor, scene drawing, simulation timer, telemetry, and parsing-thread lifecycle.
- `core/workers/g_code_worker.py` — parses editor text in a `QThread`; reports progress, commands, or errors using Qt signals.
- `core/models/g_code_command.py` — slotted dataclass for a parsed command (`cmd_type`, absolute `x`/`y`, source `line_idx`, optional arc offsets `i`/`j`).
- `core/utils.py` — converts parsed commands into a sequence of scene points, including tessellated G02/G03 arcs.
- `core/views/cnc_graphics_view.py` — graphics view with antialiasing, panning, mouse-wheel zoom, and inverted Y axis.

## Application flow

1. The user edits G-code in `MainWindow.gcode_editor` and selects “Загрузить код на сцену”.
2. `start_parsing_in_thread()` passes a text snapshot to `GCodeWorker`; the worker parses lines away from the GUI thread and emits progress/results/errors.
3. Parsed commands are converted by `build_motion_path()` into `(QPointF, command type, source line)` steps and drawn on the `QGraphicsScene`.
4. A 20 ms `QTimer` advances the simulated head toward each step, updates telemetry, and highlights the corresponding editor line.

## G-code behavior and conventions

- Parsing currently recognizes one supported G command per line: G00, G01, G02, or G03, plus numeric X/Y/I/J parameters. X/Y are treated as absolute coordinates; I/J are relative arc-center offsets from the start point.
- Semicolon and parenthesized comments are stripped. The source line index is zero-based internally; display errors should use one-based line numbers.
- G00 is displayed as a dashed rapid move; G01 as a solid straight move; G02/G03 as clockwise/counterclockwise arcs. Motion coordinates use the conventional machine orientation (positive Y upward).
- Preserve the separation between Qt UI code, parsing/model code, and geometry helpers. Keep worker-to-UI communication through signals/slots; do not update widgets directly from the worker thread.

## Development and validation

- Install dependencies with `python -m pip install -r requirements.txt`.
- Run the application with `python main.py`.
- No test suite, formatter, or linter configuration is currently present. For changes to parsing or arc geometry, validate representative straight moves, missing/zero-radius arc parameters, clockwise/counterclockwise arcs, and source-line reporting.
- Avoid adding dependencies unless needed; if one is added, declare it in `requirements.txt`.

## Implementation notes

- `build_motion_path()` currently prints each command to stdout; avoid adding noisy diagnostic output to normal application paths.
- Parsing currently pauses briefly per source line, and the worker emits progress signals. Keep expensive parsing off the GUI thread.
- `MainWindow` owns the timer and graphics items; ensure simulation state and scene objects are initialized before methods that use them.
