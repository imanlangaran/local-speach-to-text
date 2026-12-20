import math
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QBrush, QPen, QFont
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)


class MinimalIconButton(QPushButton):
    """Frameless circular button with crisp, minimal QPainter-drawn vector icons."""

    def __init__(
        self,
        icon_kind: str,
        fg_color: str,
        bg_color: str = "transparent",
        hover_bg: str = "#334155",
        size: int = 26,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._icon_kind = icon_kind
        self._fg = QColor(fg_color)
        self._bg = QColor(bg_color)
        self._hover_bg = QColor(hover_bg)
        self._hovered = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        bg = self._hover_bg if self._hovered else self._bg
        if bg.alpha() > 0:
            painter.setBrush(QBrush(bg))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0))

        pen = QPen(self._fg, max(1.5, 1.7 * (self.width() / 26.0)), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        s = w / 26.0

        if self._icon_kind == "check":
            path = QPainterPath()
            path.moveTo(cx - 4.5 * s, cy + 0.3 * s)
            path.lineTo(cx - 1.2 * s, cy + 3.6 * s)
            path.lineTo(cx + 4.8 * s, cy - 3.4 * s)
            painter.drawPath(path)
        elif self._icon_kind == "copy":
            painter.drawRoundedRect(QRectF(cx - 4.5 * s, cy - 2.0 * s, 6.5 * s, 7.2 * s), 1.4 * s, 1.4 * s)
            back = QPainterPath()
            back.moveTo(cx - 2.0 * s, cy - 4.4 * s)
            back.lineTo(cx + 3.6 * s, cy - 4.4 * s)
            back.arcTo(QRectF(cx + 2.4 * s, cy - 4.4 * s, 2.4 * s, 2.4 * s), 90, -90)
            back.lineTo(cx + 4.8 * s, cy + 2.6 * s)
            painter.drawPath(back)
        elif self._icon_kind == "close":
            painter.drawLine(QPointF(cx - 3.6 * s, cy - 3.6 * s), QPointF(cx + 3.6 * s, cy + 3.6 * s))
            painter.drawLine(QPointF(cx + 3.6 * s, cy - 3.6 * s), QPointF(cx - 3.6 * s, cy + 3.6 * s))
        elif self._icon_kind == "settings":
            # Minimal horizontal sliders icon
            painter.drawLine(QPointF(cx - 5.0 * s, cy - 2.8 * s), QPointF(cx + 5.0 * s, cy - 2.8 * s))
            painter.drawLine(QPointF(cx - 5.0 * s, cy + 2.8 * s), QPointF(cx + 5.0 * s, cy + 2.8 * s))
            painter.setBrush(QBrush(self._fg))
            painter.drawEllipse(QPointF(cx - 1.8 * s, cy - 2.8 * s), 1.6 * s, 1.6 * s)
            painter.drawEllipse(QPointF(cx + 1.8 * s, cy + 2.8 * s), 1.6 * s, 1.6 * s)


class VoiceWaveformWidget(QWidget):
    """Animated bouncing vertical bars reacting to live microphone level."""

    def __init__(self, bar_count: int = 9, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.bar_count = bar_count
        self._target_level = 0.0
        self._smooth_level = 0.0
        self._phase = 0.0
        self._active = False
        self.setFixedSize(78, 28)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 FPS

    def set_level(self, level: float) -> None:
        self._target_level = max(0.0, min(1.0, level))

    def set_active(self, active: bool) -> None:
        self._active = active
        if not active:
            self._target_level = 0.0
        self.update()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        # Fast attack, lively decay
        if self._target_level > self._smooth_level:
            self._smooth_level += (self._target_level - self._smooth_level) * 0.72
        else:
            self._smooth_level += (self._target_level - self._smooth_level) * 0.28
        self._phase += 0.34 if self._active else 0.08
        self.update()

    def set_dimensions(self, width_px: int, height_px: int) -> None:
        self.setFixedSize(max(56, width_px), max(22, height_px))
        self.bar_count = max(7, min(21, int(width_px // 9)))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        bar_w = max(3.0, min(5.0, h * 0.14))
        gap = (w - self.bar_count * bar_w) / max(1, self.bar_count - 1)
        mid_y = h / 2.0

        for i in range(self.bar_count):
            # Center bars slightly taller, with organic wave bounce
            center_weight = 1.0 - abs(i - (self.bar_count - 1) / 2.0) / (self.bar_count / 2.0) * 0.30
            wave = 0.5 + 0.5 * math.sin(self._phase + i * 0.85)
            idle = 0.09 + 0.04 * wave if self._active else 0.08
            amp = max(idle, self._smooth_level * center_weight * (0.50 + 0.50 * wave))
            bar_h = max(3.5, min(h - 3.0, amp * (h - 3.0)))

            x = i * (bar_w + gap)
            y = mid_y - bar_h / 2.0

            color = QColor("#38BDF8") if self._active else QColor("#64748B")
            if self._active and amp > 0.65:
                color = QColor("#60A5FA")
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 2.0, 2.0)


class DynamicIslandWindow(QWidget):
    """Top-center Dynamic Island pill that never steals focus from the active app."""

    insert_clicked = pyqtSignal()
    copy_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    settings_clicked = pyqtSignal()
    position_changed = pyqtSignal(int, int)
    level_received = pyqtSignal(float)

    def __init__(
        self,
        width_px: int = 340,
        height_px: int = 46,
        pos_x: Optional[int] = None,
        pos_y: Optional[int] = None,
    ):
        super().__init__()
        self._width_px = max(260, min(640, width_px))
        self._height_px = max(38, min(90, height_px))
        self._pos_x = pos_x
        self._pos_y = pos_y
        self._drag_offset = None

        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(self._width_px, self._height_px)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 10, 6)
        layout.setSpacing(8)

        self._dot = QLabel("●")
        self._dot.setStyleSheet("color: #EF4444; font-size: 11px; background: transparent;")
        layout.addWidget(self._dot)

        self._status = QLabel("Listening")
        self._status.setFont(QFont("Sans Serif", 10, QFont.DemiBold))
        self._status.setStyleSheet("color: #F8FAFC; background: transparent;")
        self._status.setMinimumWidth(78)
        layout.addWidget(self._status)

        self._waveform = VoiceWaveformWidget(bar_count=9, parent=self)
        layout.addWidget(self._waveform)
        layout.addStretch(1)

        self._btn_insert = MinimalIconButton(
            "check", fg_color="#052E16", bg_color="#22C55E", hover_bg="#4ADE80", size=26, parent=self
        )
        self._btn_insert.setToolTip("Stop & insert at cursor (Enter)")
        self._btn_insert.clicked.connect(self.insert_clicked.emit)
        layout.addWidget(self._btn_insert)

        self._btn_copy = MinimalIconButton(
            "copy", fg_color="#E2E8F0", bg_color="#1E293B", hover_bg="#334155", size=26, parent=self
        )
        self._btn_copy.setToolTip("Stop & copy to clipboard")
        self._btn_copy.clicked.connect(self.copy_clicked.emit)
        layout.addWidget(self._btn_copy)

        self._btn_cancel = MinimalIconButton(
            "close", fg_color="#94A3B8", bg_color="transparent", hover_bg="#334155", size=24, parent=self
        )
        self._btn_cancel.setToolTip("Cancel (Esc)")
        self._btn_cancel.clicked.connect(self.cancel_clicked.emit)
        layout.addWidget(self._btn_cancel)

        self._btn_settings = MinimalIconButton(
            "settings", fg_color="#64748B", bg_color="transparent", hover_bg="#334155", size=24, parent=self
        )
        self._btn_settings.setToolTip("Settings")
        self._btn_settings.clicked.connect(self.settings_clicked.emit)
        layout.addWidget(self._btn_settings)

        self._layout = layout
        self.level_received.connect(self._waveform.set_level)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        self._apply_scale()

    def _apply_scale(self) -> None:
        scale_h = max(0.82, min(1.8, self._height_px / 46.0))
        pad_h = max(8, int(round(14 * scale_h)))
        pad_r = max(6, int(round(10 * scale_h)))
        pad_v = max(4, int(round(6 * scale_h)))
        spacing = max(5, int(round(8 * scale_h)))
        self._layout.setContentsMargins(pad_h, pad_v, pad_r, pad_v)
        self._layout.setSpacing(spacing)

        dot_px = max(9, int(round(11 * scale_h)))
        self._dot.setStyleSheet(f"color: #EF4444; font-size: {dot_px}px; background: transparent;")
        font_pt = max(9, int(round(10 * scale_h)))
        self._status.setFont(QFont("Sans Serif", font_pt, QFont.DemiBold))
        status_w = max(64, int(round(78 * scale_h)))
        self._status.setMinimumWidth(status_w)

        btn_big = max(22, min(42, int(round(26 * scale_h))))
        btn_small = max(20, min(38, int(round(24 * scale_h))))
        self._btn_insert.setFixedSize(btn_big, btn_big)
        self._btn_copy.setFixedSize(btn_big, btn_big)
        self._btn_cancel.setFixedSize(btn_small, btn_small)
        self._btn_settings.setFixedSize(btn_small, btn_small)

        used_w = pad_h + pad_r + dot_px + status_w + (btn_big * 2) + (btn_small * 2) + (spacing * 7) + 12
        wave_w = max(56, self._width_px - used_w)
        wave_h = max(22, self._height_px - (pad_v * 2) - 4)
        self._waveform.set_dimensions(wave_w, wave_h)

    def position_top_center(self) -> None:
        if self._pos_x is not None and self._pos_y is not None:
            self.move(self._pos_x, self._pos_y)
            return
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.geometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + 14
            self.move(x, y)

    def set_saved_layout(
        self,
        pos_x: Optional[int],
        pos_y: Optional[int],
        width_px: int,
        height_px: int,
    ) -> None:
        self._pos_x = pos_x
        self._pos_y = pos_y
        self._width_px = max(260, min(640, width_px))
        self._height_px = max(38, min(90, height_px))
        self.setFixedSize(self._width_px, self._height_px)
        self._apply_scale()
        self.position_top_center()
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            new_pos = event.globalPos() - self._drag_offset
            self.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None and event.button() == Qt.LeftButton:
            self._drag_offset = None
            self._pos_x = self.x()
            self._pos_y = self.y()
            self.position_changed.emit(self._pos_x, self._pos_y)
            event.accept()

    def show_listening(self) -> None:
        self._hide_timer.stop()
        self.position_top_center()
        self._dot.setStyleSheet("color: #EF4444; font-size: 11px; background: transparent;")
        self._status.setText("Listening")
        self._waveform.set_active(True)
        self._btn_insert.setEnabled(True)
        self._btn_copy.setEnabled(True)
        self.show()
        self.raise_()

    def show_transcribing(self) -> None:
        self._hide_timer.stop()
        self._dot.setStyleSheet("color: #F59E0B; font-size: 11px; background: transparent;")
        self._status.setText("Transcribing")
        self._waveform.set_active(False)
        self._btn_insert.setEnabled(False)
        self._btn_copy.setEnabled(False)

    def show_toast(self, text: str, color: str = "#22C55E", duration_ms: int = 1100) -> None:
        self.position_top_center()
        self._dot.setStyleSheet(f"color: {color}; font-size: 11px; background: transparent;")
        self._status.setText(text)
        self._waveform.set_active(False)
        self.show()
        self.raise_()
        self._hide_timer.start(duration_ms)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        radius = self.height() / 2.0
        path.addRoundedRect(rect, radius, radius)

        painter.fillPath(path, QColor(17, 19, 24, 238))
        painter.setPen(QPen(QColor(56, 70, 92, 190), 1.2))
        painter.drawPath(path)
