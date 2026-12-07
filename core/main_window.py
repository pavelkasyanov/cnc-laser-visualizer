import math
from typing import List

from PySide6.QtCore import QPointF, QTimer, QThread, Slot
from PySide6.QtGui import QPen, QColor, Qt, QBrush, QTextCursor, QTextFormat
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QTextEdit, QLabel, QPushButton, QProgressBar, \
    QHBoxLayout, QGroupBox, QGraphicsScene, QGraphicsEllipseItem

from core.models import GCodeCommand
from core.utils import build_motion_path
from core.views import CNCGraphicsView
from core.workers import GCodeWorker


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Симулятор ЧПУ (Лазерный раскрой)")
        self.resize(1000, 650)

        self.commands: List[GCodeCommand] = []
        self.current_step_idx = 0
        self.head_pos = QPointF(0.0, 0.0)
        self.speed = 3.0

        self._init_ui()
        self._init_timer()
        self._draw_commands_on_scene()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        left_panel = QVBoxLayout()

        self.gcode_editor = QTextEdit()
        self.gcode_editor.setPlainText(
            "; Пример раскроя квадрата с внутренним вырезом\n"
            "G00 X20 Y20   ; Выход в точку врезки\n"
            "G01 X180 Y20  ; Рез нижней грани\n"
            "G01 X180 Y180 ; Рез правой грани\n"
            "G01 X20 Y180  ; Рез верхней грани\n"
            "G01 X20 Y20   ; Замыкание контура\n"
            "G00 X70 Y70   ; Холостой переход к внутреннему контуру\n"
            "G01 X130 Y70\n"
            "G01 X130 Y130\n"
            "G01 X70 Y130\n"
            "G01 X70 Y70\n"
            "G00 X0 Y0     ; Возврат в нулевую точку\n"
        )

        left_panel.addWidget(QLabel("<b>Управляющая программа (G-код):</b>"))
        left_panel.addWidget(self.gcode_editor)

        self.btn_load = QPushButton("Загрузить код на сцену")
        self.btn_load.clicked.connect(self.start_parsing_in_thread)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        control_layout = QHBoxLayout()
        self.btn_start = QPushButton("▶ Старт")
        self.btn_start.clicked.connect(self.start_simulation)

        self.btn_pause = QPushButton("⏸ Пауза")
        self.btn_pause.clicked.connect(self.pause_simulation)

        btn_reset = QPushButton("⏹ Сброс")
        btn_reset.clicked.connect(self.reset_simulation)

        control_layout.addWidget(self.btn_start)
        control_layout.addWidget(self.btn_pause)
        control_layout.addWidget(btn_reset)

        left_panel.addWidget(self.btn_load)
        left_panel.addWidget(self.progress_bar)
        left_panel.addLayout(control_layout)

        telemetry_group = QGroupBox("Телеметрия стойки ЧПУ")
        telemetry_layout = QVBoxLayout(telemetry_group)
        self.lbl_coords = QLabel("Координаты: X = 0.00 | Y = 0.00")
        self.lbl_laser = QLabel("Статус лазера: ВЫКЛ (Холостой ход)")
        self.lbl_progress = QLabel("Кадр: 0 / 0")

        telemetry_layout.addWidget(self.lbl_coords)
        telemetry_layout.addWidget(self.lbl_laser)
        telemetry_layout.addWidget(self.lbl_progress)
        left_panel.addWidget(telemetry_group)

        self.scene = QGraphicsScene(-50, -50, 350, 350)
        self.view = CNCGraphicsView(self.scene)

        main_layout.addLayout(left_panel, 1)
        main_layout.addWidget(self.view, 2)

    def _init_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self._update_simulation_step)

    def _draw_commands_on_scene(self):

        self.scene.clear()

        self.scene.addLine(0, 0, 250, 0, QPen(QColor("#CCCCCC"), 1))
        self.scene.addLine(0, 0, 0, 250, QPen(QColor("#CCCCCC"), 1))

        pen_g00 = QPen(QColor("#2E8B57"), 1.5, Qt.DashLine)
        pen_g01 = QPen(QColor("#1E90FF"), 2.5, Qt.SolidLine)
        pen_arc = QPen(QColor("#FF8C00"), 2.5, Qt.SolidLine)

        self.motion_path = build_motion_path(self.commands)

        prev_x, prev_y = 0.0, 0.0

        for point, cmd_type, line_idx in self.motion_path:

            if cmd_type == "G00":
                pen = pen_g00
            elif cmd_type == "G01":
                pen = pen_g01
            else:
                pen = pen_arc

            self.scene.addLine(prev_x, prev_y, point.x(), point.y(), pen)
            prev_x = point.x()
            prev_y = point.y()

        self.laser_head = QGraphicsEllipseItem(-4, -4, 8, 8)
        self.laser_head.setBrush(QBrush(QColor("#FF3333")))
        self.laser_head.setPen(QPen(Qt.NoPen))
        self.laser_head.setZValue(10)
        self.scene.addItem(self.laser_head)

        self.reset_simulation()

    def start_simulation(self):
        if self.motion_path and self.current_step_idx < len(self.motion_path):
            self.timer.start()
            self.gcode_editor.setReadOnly(True)

    def pause_simulation(self):
        self.timer.stop()
        self.gcode_editor.setReadOnly(False)

    def reset_simulation(self):
        self.pause_simulation()
        self.current_step_idx = 0
        self.head_pos = QPointF(0.0, 0.0)
        self.laser_head.setPos(self.head_pos)
        self._update_telemetry(is_cutting=False)

        self._highlight_line(None)

        self.gcode_editor.setReadOnly(False)

    def _update_simulation_step(self):
        """Вызывается по таймеру: двигает голову к целевой точке текущего кадра."""
        if self.current_step_idx >= len(self.motion_path):
            self.pause_simulation()
            self._update_telemetry(is_cutting=False, finished=True)
            self._highlight_line(None)
            return

        target_pos, cmd_type, line_idx = self.motion_path[
            self.current_step_idx
        ]

        self._highlight_line(line_idx)

        dx = target_pos.x() - self.head_pos.x()
        dy = target_pos.y() - self.head_pos.y()
        distance = math.hypot(dx, dy)

        if distance <= self.speed:
            self.head_pos = target_pos
            self.current_step_idx += 1

        else:
            ratio = self.speed / distance

            new_x = self.head_pos.x() + dx * ratio
            new_y = self.head_pos.y() + dy * ratio

            self.head_pos = QPointF(new_x, new_y)

        self.laser_head.setPos(self.head_pos)

        is_cutting = cmd_type in ("G01", "G02", "G03")
        self._update_telemetry(is_cutting=is_cutting)




    def _update_telemetry(self, is_cutting: bool, finished: bool = False):
        self.lbl_coords.setText(f"Координаты: X = {self.head_pos.x():.2f} | Y = {self.head_pos.y():.2f}")
        self.lbl_progress.setText(f"Кадр: {self.current_step_idx} / {len(self.motion_path)}")

        if finished:
            self.lbl_laser.setText("Статус лазера: ВЫКЛ (Программа завершена)")
            self.lbl_laser.setStyleSheet("color: black;")
        elif is_cutting:
            self.lbl_laser.setText("Статус лазера: ВКЛ (Резка металла)")
            self.lbl_laser.setStyleSheet("color: red; font-weight: bold;")
        else:
            self.lbl_laser.setText("Статус лазера: ВЫКЛ (Холостой ход)")
            self.lbl_laser.setStyleSheet("color: green;")

    def _highlight_line(self, line_number: int | None):
        if line_number is None:
            self.gcode_editor.setExtraSelections([])
            return

        block = self.gcode_editor.document().findBlockByLineNumber(line_number)
        if not block.isValid():
            return

        cursor = QTextCursor(block)
        self.gcode_editor.setTextCursor(cursor)
        self.gcode_editor.ensureCursorVisible()

        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor("#FFF3CD"))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection.cursor = cursor
        selection.cursor.clearSelection()

        self.gcode_editor.setExtraSelections([selection])

    def start_parsing_in_thread(self):
        self.pause_simulation()

        self.btn_load.setEnabled(False)
        self.progress_bar.setValue(0)

        raw_text = self.gcode_editor.toPlainText()

        self.parse_thread = QThread()
        self.worker = GCodeWorker(raw_text)

        # 2. Перемещаем воркер в новый поток
        self.worker.moveToThread(self.parse_thread)

        self.parse_thread.started.connect(self.worker.process)
        self.worker.progress.connect(self.progress_bar.setValue)
        self.worker.finished.connect(self._on_parsing_finished)
        self.worker.error.connect(self._on_parsing_error)

        self.worker.finished.connect(self.parse_thread.quit)
        self.worker.error.connect(self.parse_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.parse_thread.finished.connect(self.parse_thread.deleteLater)

        self.parse_thread.start()

    @Slot(list)
    def _on_parsing_finished(self, commands: List[GCodeCommand]):
        self.commands = commands

        self.btn_load.setEnabled(True)

        self._draw_commands_on_scene()

    @Slot(str)
    def _on_parsing_error(self, error_msg: str):
        self.btn_load.setEnabled(True)
        self.lbl_laser.setText(f"Ошибка парсинга: {error_msg}")