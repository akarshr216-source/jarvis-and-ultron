"""Frameless, always-on-top draggable PyQt6 floating status orb overlay.

Semantic color map:
- Active agent's `accent_color` (Blue = Jarvis, Red = Ultron, Violet = Arc Luna, etc.)
- Green  (#16A34A) = Dictation capture / OpenWhispr pipeline
- Amber  (#D97706) = Fallback backend or HTTP 429 cooldown
Low-overhead repaint: only redraws on state transitions or slow cooldown tick.
"""
from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from config import COLOR_COOLDOWN, COLOR_DICTATION


class FloatingOrbOverlay(QWidget):
    """Draggable floating orb with single-line status pill label underneath."""

    clicked = pyqtSignal(bool)  # True when Shift is held (on-demand screenshot)
    double_clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(164, 96)

        self._accent_color = QColor("#2563EB")
        self._label = "JARVIS"
        self._sublabel = "Ready"
        self._mode = "idle"
        self._cooldown_seconds = 0
        self._drag_origin: QPoint | None = None
        self._moved_during_drag = False

        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(1000)
        self._cooldown_timer.timeout.connect(self._tick_cooldown)

    def set_state(
        self,
        *,
        label: str,
        sublabel: str,
        mode: str,
        accent_hex: str,
        cooldown_seconds: int = 0,
    ) -> None:
        self._label = label.strip()[:20] or "VOICE OS"
        self._sublabel = sublabel.strip()[:26]
        self._mode = mode
        self._cooldown_seconds = max(0, cooldown_seconds)

        if mode == "dictation":
            self._accent_color = QColor(COLOR_DICTATION)
        elif mode in ("cooldown", "fallback"):
            self._accent_color = QColor(COLOR_COOLDOWN)
        else:
            parsed = QColor(accent_hex)
            self._accent_color = parsed if parsed.isValid() else QColor("#2563EB")

        if self._cooldown_seconds > 0:
            if not self._cooldown_timer.isActive():
                self._cooldown_timer.start()
        else:
            self._cooldown_timer.stop()

        self.setToolTip(
            f"{self._label} — {self._sublabel}\n"
            "Click: Invoke / Stop · Shift+Click: With Screenshot · Double-click: Dictation"
        )
        self.update()

    def _tick_cooldown(self) -> None:
        if self._cooldown_seconds > 1:
            self._cooldown_seconds -= 1
            self._sublabel = f"Cooldown {self._cooldown_seconds}s"
            self.update()
        else:
            self._cooldown_seconds = 0
            self._cooldown_timer.stop()
            self._sublabel = "Ready"
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        center_x = self.width() // 2
        orb_r = 22
        orb_cy = 28

        # Subtle outer halo ring
        halo = QColor(self._accent_color)
        halo.setAlpha(46 if self._mode in ("listening", "dictation", "thinking") else 24)
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center_x - (orb_r + 7), orb_cy - (orb_r + 7), (orb_r + 7) * 2, (orb_r + 7) * 2)

        # Core orb body
        painter.setBrush(self._accent_color)
        border = QColor("#FFFFFF")
        border.setAlpha(210)
        painter.setPen(QPen(border, 1.5))
        painter.drawEllipse(center_x - orb_r, orb_cy - orb_r, orb_r * 2, orb_r * 2)

        # Initial letter inside orb for color-blind accessibility
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        glyph = "D" if self._mode == "dictation" else ("!" if self._mode in ("cooldown", "fallback") else self._label[:1].upper())
        painter.drawText(center_x - orb_r, orb_cy - orb_r, orb_r * 2, orb_r * 2, Qt.AlignmentFlag.AlignCenter, glyph)

        # Compact status caption plate beneath the orb
        plate_color = QColor("#0F172A")
        plate_color.setAlpha(224)
        painter.setBrush(plate_color)
        painter.setPen(QPen(QColor(255, 255, 255, 45), 1))
        painter.drawRoundedRect(6, 56, self.width() - 12, 34, 8, 8)

        painter.setPen(QColor("#F8FAFC"))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        painter.drawText(10, 58, self.width() - 20, 15, Qt.AlignmentFlag.AlignCenter, self._label)

        painter.setPen(QColor("#CBD5E1"))
        painter.setFont(QFont("Segoe UI", 7))
        painter.drawText(10, 73, self.width() - 20, 14, Qt.AlignmentFlag.AlignCenter, self._sublabel)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved_during_drag = False
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            self._moved_during_drag = True
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            moved = self._moved_during_drag
            self._drag_origin = None
            self._moved_during_drag = False
            if not moved:
                shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self.clicked.emit(shift_held)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()
