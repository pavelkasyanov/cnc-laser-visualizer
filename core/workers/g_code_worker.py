import re
import time

from PySide6.QtCore import QObject, Signal, Slot

from core.models import GCodeCommand

class GCodeWorker(QObject):

    progress = Signal(int)
    finished = Signal(list)
    error = Signal(str)

    # Распознавание параметров G-code:
    # G02 X10 Y20 I5 J0
    PARAM_PATTERN = re.compile(
        r'([A-Z])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))',
        re.IGNORECASE
    )

    def __init__(self, raw_text: str):
        super().__init__()
        self.raw_text = raw_text

    @Slot()
    def process(self):
        try:
            lines = self.raw_text.splitlines()
            total_lines = len(lines)
            if total_lines == 0:
                self.finished.emit([])
                return

            commands = []
            current_x, current_y = 0.0, 0.0

            report_step = max(1, total_lines // 50)

            for line_idx, line in enumerate(lines):
                # Удаляем комментарии
                clean_line = re.sub(r'\([^)]*\)', '', line)
                clean_line = clean_line.split(';')[0].strip().upper()

                if clean_line:

                    params = {}

                    for match in self.PARAM_PATTERN.finditer(clean_line):
                        key = match.group(1).upper()
                        value = float(match.group(2))
                        params[key] = value

                    g_code = params.get('G')

                    if g_code is not None:

                        cmd = f"G{int(g_code):02d}"
                        if cmd in ('G00', 'G01', 'G02', 'G03'):
                            current_x = params.get('X', current_x)
                            current_y = params.get('Y', current_y)

                            i = params.get('I')
                            j = params.get('J')

                            if cmd in ('G00', 'G01'):
                                i = None
                                j = None

                            commands.append(
                                GCodeCommand(cmd_type=cmd, x=current_x, y=current_y, line_idx=line_idx, i=i, j=j)
                            )

                    if line_idx % report_step == 0:
                        percent = int((line_idx / total_lines) * 100)
                        self.progress.emit(percent)

                    time.sleep(0.05)

            self.progress.emit(100)
            self.finished.emit(commands)

        except Exception as e:
            self.error.emit(str(e))