"""Modern Dynamic Island dark-glass pill HUD & matching frameless prompt popup.

Semantic color map:
- Active agent's `accent_color` (Blue = Jarvis, Red = Ultron, Violet = Arc Luna, etc.)
- Green  (#16A34A) = Dictation capture / OpenWhispr pipeline
- Amber  (#D97706) = Fallback backend or HTTP 429 cooldown
Preserves all public signals/methods expected by app.py (`clicked`, `double_clicked`, `set_state`).
"""
from __future__ import annotations

import math

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import COLOR_COOLDOWN, COLOR_DICTATION

# Horizontal Dynamic Island pill geometry (+6px margin on all sides for outer glow)
_GLOW_PAD = 6
_PILL_WIDTH = 280
_PILL_HEIGHT = 62
_HUD_WIDTH = _PILL_WIDTH + _GLOW_PAD * 2
_HUD_HEIGHT = _PILL_HEIGHT + _GLOW_PAD * 2
_DEFAULT_TOP_MARGIN = 16
_DRAG_CLICK_THRESHOLD_PX = 4


def _get_available_geometry() -> QRect:
    """Return available geometry of the primary screen safely."""
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            screen = app.primaryScreen()
    if screen is not None:
        return screen.availableGeometry()
    return QRect(0, 0, 1280, 720)


def _contrast_text_color(bg_hex: str) -> str:
    """Pick white or dark ink for readable contrast on arbitrary agent accent colors."""
    color = QColor(bg_hex)
    if not color.isValid():
        return "#FFFFFF"
    luminance = (0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()) / 255.0
    return "#0F172A" if luminance > 0.65 else "#FFFFFF"


class FloatingOrbOverlay(QWidget):
    """Frameless, always-on-top draggable horizontal Dynamic Island dark-glass pill HUD."""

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
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(_HUD_WIDTH, _HUD_HEIGHT)

        self._accent_color = QColor("#2563EB")
        self._label = "JARVIS"
        self._sublabel = "Ready"
        self._mode = "idle"
        self._cooldown_seconds = 0

        self._drag_origin: QPoint | None = None
        self._press_global_pos: QPoint | None = None
        self._moved_during_drag = False

        # Subtle pulsing border phase (gentle 20 Hz tick to stay light on older laptops)
        self._pulse_phase = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(50)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start()

        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(1000)
        self._cooldown_timer.timeout.connect(self._tick_cooldown)

        self.move_to_top_center(margin_top=_DEFAULT_TOP_MARGIN)

    def move_to_top_center(self, margin_top: int = _DEFAULT_TOP_MARGIN) -> None:
        """Position the pill HUD centered at the top edge of the primary screen."""
        geom = _get_available_geometry()
        target_x = geom.x() + (geom.width() - self.width()) // 2
        target_y = geom.y() + max(0, margin_top - _GLOW_PAD)
        self.move(target_x, target_y)

    def set_state(
        self,
        *,
        label: str,
        sublabel: str,
        mode: str,
        accent_hex: str,
        cooldown_seconds: int = 0,
    ) -> None:
        self._label = label.strip()[:26] or "VOICE OS"
        self._sublabel = sublabel.strip()[:34] or "Ready"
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
            "Click: Prompt Agent · Shift+Click: With Screenshot · Double-click: Dictation · Drag: Move"
        )
        self.update()

    def _tick_pulse(self) -> None:
        # Slightly faster pulse when actively listening, thinking, speaking, or dictating
        step = 0.22 if self._mode in ("listening", "dictation", "thinking", "speaking") else 0.08
        self._pulse_phase = (self._pulse_phase + step) % (2.0 * math.pi)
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

        pill = QRectF(_GLOW_PAD, _GLOW_PAD, _PILL_WIDTH, _PILL_HEIGHT)
        radius = _PILL_HEIGHT / 2.0
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase)
        is_active = self._mode in ("listening", "dictation", "thinking", "speaking")

        # 1) Soft pulsing outer accent glow
        glow_color = QColor(self._accent_color)
        glow_alpha = int((42 if is_active else 20) + pulse * (46 if is_active else 20))
        glow_color.setAlpha(glow_alpha)
        glow_rect = pill.adjusted(-2.5, -2.5, 2.5, 2.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(glow_color, 4.0))
        painter.drawRoundedRect(glow_rect, radius + 2.5, radius + 2.5)

        # 2) Translucent dark slate gradient pill body
        bg_grad = QLinearGradient(pill.topLeft(), pill.bottomLeft())
        bg_grad.setColorAt(0.0, QColor(30, 41, 59, 234))   # slate-800 translucent
        bg_grad.setColorAt(0.55, QColor(15, 23, 42, 240)) # slate-900 translucent
        bg_grad.setColorAt(1.0, QColor(9, 13, 24, 245))   # deep obsidian bottom
        painter.setBrush(bg_grad)

        border_color = QColor(self._accent_color)
        border_alpha = int((140 if is_active else 88) + pulse * (85 if is_active else 55))
        border_color.setAlpha(border_alpha)
        painter.setPen(QPen(border_color, 1.35))
        painter.drawRoundedRect(pill, radius, radius)

        # 3) Subtle top glass specular hairline inside the capsule
        inner_glass = pill.adjusted(1.5, 1.5, -1.5, -1.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1.0))
        painter.drawRoundedRect(inner_glass, radius - 1.5, radius - 1.5)

        # 4) Left glowing circular initial badge
        badge_d = 40.0
        badge_x = pill.left() + 12.0
        badge_y = pill.center().y() - badge_d / 2.0
        badge_cx = badge_x + badge_d / 2.0
        badge_cy = badge_y + badge_d / 2.0

        halo_grad = QRadialGradient(badge_cx, badge_cy, badge_d * 0.85)
        halo_center = QColor(self._accent_color)
        halo_center.setAlpha(int((115 if is_active else 72) + pulse * 55))
        halo_edge = QColor(self._accent_color)
        halo_edge.setAlpha(0)
        halo_grad.setColorAt(0.0, halo_center)
        halo_grad.setColorAt(1.0, halo_edge)
        painter.setBrush(halo_grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            QRectF(badge_cx - badge_d * 0.85, badge_cy - badge_d * 0.85, badge_d * 1.7, badge_d * 1.7)
        )

        badge_grad = QLinearGradient(badge_x, badge_y, badge_x + badge_d, badge_y + badge_d)
        badge_grad.setColorAt(0.0, self._accent_color.lighter(122))
        badge_grad.setColorAt(1.0, self._accent_color.darker(118))
        painter.setBrush(badge_grad)
        painter.setPen(QPen(QColor(255, 255, 255, 190), 1.2))
        painter.drawEllipse(QRectF(badge_x, badge_y, badge_d, badge_d))

        glyph = (
            "D"
            if self._mode == "dictation"
            else ("!" if self._mode in ("cooldown", "fallback") else self._label[:1].upper())
        )
        painter.setPen(QColor(_contrast_text_color(self._accent_color.name())))
        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.drawText(
            QRectF(badge_x, badge_y, badge_d, badge_d),
            Qt.AlignmentFlag.AlignCenter,
            glyph,
        )

        # 5) Right side text block: bold agent name + crisp status text
        text_left = badge_x + badge_d + 13.0
        text_right = pill.right() - 28.0
        text_width = max(40.0, text_right - text_left)

        name_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(name_font)
        painter.setPen(QColor("#F8FAFC"))
        elided_name = QFontMetrics(name_font).elidedText(
            self._label, Qt.TextElideMode.ElideRight, int(text_width)
        )
        painter.drawText(
            QRectF(text_left, pill.top() + 12.0, text_width, 21.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_name,
        )

        status_font = QFont("Segoe UI", 8, QFont.Weight.Medium)
        painter.setFont(status_font)
        status_color = (
            QColor("#FDE68A")
            if self._mode in ("cooldown", "fallback")
            else (QColor("#86EFAC") if self._mode == "dictation" else QColor("#CBD5E1"))
        )
        painter.setPen(status_color)
        elided_status = QFontMetrics(status_font).elidedText(
            self._sublabel, Qt.TextElideMode.ElideRight, int(text_width)
        )
        painter.drawText(
            QRectF(text_left, pill.top() + 33.0, text_width, 17.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_status,
        )

        # 6) Subtle trailing status pulse dot on the right capsule curve
        dot_cx = pill.right() - 18.0
        dot_cy = pill.center().y()
        dot_r = 3.5 + (pulse * 0.9 if is_active else 0.0)
        dot_color = QColor(self._accent_color)
        dot_color.setAlpha(int((185 if is_active else 135) + pulse * 65))
        painter.setBrush(dot_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(dot_cx - dot_r, dot_cy - dot_r, dot_r * 2.0, dot_r * 2.0))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint()
            self._drag_origin = gp - self.frameGeometry().topLeft()
            self._press_global_pos = gp
            self._moved_during_drag = False
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint()
            if (
                self._press_global_pos is not None
                and (gp - self._press_global_pos).manhattanLength() >= _DRAG_CLICK_THRESHOLD_PX
            ):
                self._moved_during_drag = True
            if self._moved_during_drag:
                self.move(gp - self._drag_origin)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            moved = self._moved_during_drag
            self._drag_origin = None
            self._press_global_pos = None
            self._moved_during_drag = False
            if not moved:
                shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self.clicked.emit(shift_held)
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
            event.accept()


class PromptPopupDialog(QDialog):
    """Frameless dark-glass prompt popup anchored cleanly beneath the top-center pill."""

    def __init__(
        self,
        *,
        agent_name: str,
        agent_domain: str = "",
        accent_hex: str = "#2563EB",
        with_screenshot: bool = False,
        anchor_widget: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)

        accent = QColor(accent_hex)
        if not accent.isValid():
            accent = QColor("#2563EB")
        accent_css = accent.name()
        btn_text_color = _contrast_text_color(accent_css)
        border_rgba = f"rgba({accent.red()}, {accent.green()}, {accent.blue()}, 155)"
        border_focus_rgba = f"rgba({accent.red()}, {accent.green()}, {accent.blue()}, 225)"

        self._result_text = ""
        self._fixed_width = 436
        self.setFixedWidth(self._fixed_width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        card = QWidget(self)
        card.setObjectName("promptCard")
        card.setStyleSheet(
            f"""
            QWidget#promptCard {{
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(30, 41, 59, 240),
                    stop:1 rgba(15, 23, 42, 248)
                );
                border: 1.2px solid {border_rgba};
                border-radius: 16px;
            }}
            QLabel#agentHeader {{
                color: #F8FAFC;
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            }}
            QLabel#metaText {{
                color: #94A3B8;
                font-family: "Segoe UI";
                font-size: 11px;
                background: transparent;
            }}
            QLabel#badge {{
                background: {accent_css};
                color: {btn_text_color};
                border-radius: 11px;
                font-family: "Segoe UI";
                font-size: 11px;
                font-weight: 700;
            }}
            QLineEdit#promptInput {{
                background: rgba(2, 6, 23, 185);
                color: #F8FAFC;
                border: 1px solid rgba(148, 163, 184, 90);
                border-radius: 10px;
                padding: 9px 12px;
                font-family: "Segoe UI";
                font-size: 13px;
                selection-background-color: {accent_css};
            }}
            QLineEdit#promptInput:focus {{
                border: 1.4px solid {border_focus_rgba};
                background: rgba(2, 6, 23, 220);
            }}
            QPushButton#submitBtn {{
                background: {accent_css};
                color: {btn_text_color};
                border: none;
                border-radius: 10px;
                padding: 9px 16px;
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton#submitBtn:hover {{
                background: {accent.lighter(112).name()};
            }}
            QPushButton#cancelBtn {{
                background: transparent;
                color: #94A3B8;
                border: none;
                border-radius: 8px;
                padding: 2px 6px;
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#cancelBtn:hover {{
                color: #F8FAFC;
                background: rgba(148, 163, 184, 40);
            }}
            """
        )

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(10)

        # Top header bar inside popup
        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        badge = QLabel((agent_name.strip()[:1] or "V").upper())
        badge.setObjectName("badge")
        badge.setFixedSize(22, 22)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_row.addWidget(badge)

        header = QLabel(agent_name.strip() or "VOICE OS")
        header.setObjectName("agentHeader")
        header_row.addWidget(header)

        meta_parts: list[str] = []
        if agent_domain.strip():
            meta_parts.append(agent_domain.strip())
        if with_screenshot:
            meta_parts.append("With screenshot")
        if meta_parts:
            meta = QLabel(" · ".join(meta_parts))
            meta.setObjectName("metaText")
            header_row.addWidget(meta)

        header_row.addStretch(1)

        cancel_btn = QPushButton("Esc")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.setToolTip("Cancel (Esc)")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        header_row.addWidget(cancel_btn)
        card_layout.addLayout(header_row)

        # Rounded input row + accent submit button
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_field = QLineEdit()
        self.input_field.setObjectName("promptInput")
        self.input_field.setPlaceholderText(
            f"Ask {agent_name} (+ screenshot)..." if with_screenshot else f"Ask {agent_name}..."
        )
        self.input_field.returnPressed.connect(self._submit)
        input_row.addWidget(self.input_field, 1)

        self.submit_btn = QPushButton("Ask")
        self.submit_btn.setObjectName("submitBtn")
        self.submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit_btn.setDefault(True)
        self.submit_btn.clicked.connect(self._submit)
        input_row.addWidget(self.submit_btn)

        card_layout.addLayout(input_row)
        outer.addWidget(card)

        self.adjustSize()
        self._position_below_anchor(anchor_widget)

    def _position_below_anchor(self, anchor_widget: QWidget | None) -> None:
        geom = _get_available_geometry()
        popup_w = self.width() or self._fixed_width
        popup_h = self.height() or 106

        if anchor_widget is not None:
            anchor_rect = anchor_widget.frameGeometry()
            target_x = anchor_rect.center().x() - popup_w // 2
            target_y = anchor_rect.bottom() + 6
        else:
            target_x = geom.x() + (geom.width() - popup_w) // 2
            target_y = geom.y() + _DEFAULT_TOP_MARGIN + _PILL_HEIGHT + 12

        # Clamp within primary screen available geometry
        min_x = geom.x() + 8
        max_x = max(min_x, geom.right() - popup_w - 8)
        min_y = geom.y() + 8
        max_y = max(min_y, geom.bottom() - popup_h - 8)

        self.move(
            max(min_x, min(target_x, max_x)),
            max(min_y, min(target_y, max_y)),
        )

    def _submit(self) -> None:
        self._result_text = self.input_field.text().strip()
        if self._result_text:
            self.accept()
        else:
            self.input_field.setFocus()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self.input_field.setFocus()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    @property
    def prompt_text(self) -> str:
        return self._result_text

    @classmethod
    def ask(
        cls,
        *,
        agent_name: str,
        agent_domain: str = "",
        accent_hex: str = "#2563EB",
        with_screenshot: bool = False,
        anchor_widget: QWidget | None = None,
    ) -> tuple[str, bool]:
        """Display the dark-glass prompt popup and return (text, accepted)."""
        dialog = cls(
            agent_name=agent_name,
            agent_domain=agent_domain,
            accent_hex=accent_hex,
            with_screenshot=with_screenshot,
            anchor_widget=anchor_widget,
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        return (dialog.prompt_text, accepted)
