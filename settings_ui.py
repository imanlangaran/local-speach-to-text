import json
from pathlib import Path
from typing import Callable, Optional

from PyQt5.QtCore import Qt, QPoint, QRectF
from version import __version__
from PyQt5.QtGui import QColor, QFont, QKeyEvent, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGraphicsBlurEffect,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

SPECIAL_KEYS = {
    Qt.Key_Space: "<space>",
    Qt.Key_Return: "<enter>",
    Qt.Key_Enter: "<enter>",
    Qt.Key_Tab: "<tab>",
    Qt.Key_Backspace: "<backspace>",
    Qt.Key_Delete: "<delete>",
    Qt.Key_Escape: "<esc>",
    Qt.Key_Up: "<up>",
    Qt.Key_Down: "<down>",
    Qt.Key_Left: "<left>",
    Qt.Key_Right: "<right>",
    Qt.Key_Home: "<home>",
    Qt.Key_End: "<end>",
    Qt.Key_PageUp: "<page_up>",
    Qt.Key_PageDown: "<page_down>",
    Qt.Key_Insert: "<insert>",
}
for _fn in range(1, 13):
    SPECIAL_KEYS[getattr(Qt, f"Key_F{_fn}")] = f"<f{_fn}>"

MODIFIER_ONLY_KEYS = {
    Qt.Key_Control,
    Qt.Key_Shift,
    Qt.Key_Alt,
    Qt.Key_AltGr,
    Qt.Key_Meta,
    Qt.Key_Super_L,
    Qt.Key_Super_R,
}


def format_key_event(event: QKeyEvent) -> Optional[str]:
    """Convert a Qt QKeyEvent into a pynput GlobalHotKeys string, or None if modifier-only."""
    key = event.key()
    if key in MODIFIER_ONLY_KEYS or key == Qt.Key_unknown:
        return None

    parts: list[str] = []
    mods = event.modifiers()
    if mods & Qt.ControlModifier:
        parts.append("<ctrl>")
    if mods & Qt.AltModifier:
        parts.append("<alt>")
    if mods & Qt.ShiftModifier:
        parts.append("<shift>")
    if mods & Qt.MetaModifier:
        parts.append("<cmd>")

    if key in SPECIAL_KEYS:
        parts.append(SPECIAL_KEYS[key])
    else:
        text = event.text().strip()
        if text and len(text) == 1 and ord(text) >= 32:
            parts.append(text.lower())
        elif Qt.Key_A <= key <= Qt.Key_Z:
            parts.append(chr(ord("a") + (key - Qt.Key_A)))
        elif Qt.Key_0 <= key <= Qt.Key_9:
            parts.append(chr(ord("0") + (key - Qt.Key_0)))
        else:
            return None

    return "+".join(parts)


class ShortcutCaptureDialog(QDialog):
    """Modal dialog that listens for a key combination and asks for confirmation."""

    def __init__(self, label: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.captured_shortcut: Optional[str] = None
        self._listening = True
        self.setWindowTitle(f"Record Shortcut — {label}")
        self.setFixedWidth(380)
        self.setStyleSheet(
            "QDialog { background-color: #0F172A; color: #F8FAFC; }"
            "QLabel { color: #E2E8F0; font-size: 13px; }"
            "QPushButton {"
            "  background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155;"
            "  border-radius: 6px; padding: 6px 14px; font-size: 12px; font-weight: 600;"
            "}"
            "QPushButton:hover { background-color: #334155; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        self._prompt = QLabel("Press your new key combination now…")
        self._prompt.setWordWrap(True)
        self._prompt.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._prompt)

        self._preview = QLabel("Waiting for keys…")
        self._preview.setAlignment(Qt.AlignCenter)
        self._preview.setFont(QFont("Monospace", 13, QFont.Bold))
        self._preview.setStyleSheet(
            "background-color: #1E293B; color: #38BDF8; border: 1px solid #334155;"
            "border-radius: 8px; padding: 10px;"
        )
        layout.addWidget(self._preview)

        btn_row = QHBoxLayout()
        self._retry_btn = QPushButton("Retry")
        self._retry_btn.setEnabled(False)
        self._retry_btn.clicked.connect(self._reset)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        self._confirm_btn = QPushButton("Confirm & Save")
        self._confirm_btn.setEnabled(False)
        self._confirm_btn.setStyleSheet(
            "QPushButton { background-color: #22C55E; color: #052E16; border: none; }"
            "QPushButton:disabled { background-color: #1E293B; color: #64748B; }"
            "QPushButton:hover:!disabled { background-color: #4ADE80; }"
        )
        self._confirm_btn.clicked.connect(self.accept)

        btn_row.addWidget(self._retry_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self._confirm_btn)
        layout.addLayout(btn_row)

    def _reset(self) -> None:
        self.captured_shortcut = None
        self._listening = True
        self._prompt.setText("Press your new key combination now…")
        self._preview.setText("Waiting for keys…")
        self._retry_btn.setEnabled(False)
        self._confirm_btn.setEnabled(False)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._listening:
            return
        combo = format_key_event(event)
        if combo is None:
            return
        self.captured_shortcut = combo
        self._listening = False
        self._prompt.setText("Detected shortcut. Confirm to save it:")
        self._preview.setText(combo)
        self._retry_btn.setEnabled(True)
        self._confirm_btn.setEnabled(True)
        event.accept()


class _DraggableIslandPreview(QWidget):
    """Draggable preview of the Dynamic Island pill inside the screen-blur overlay."""

    def __init__(self, width_px: int, height_px: int, on_moved: Callable[[int, int], None], parent: QWidget):
        super().__init__(parent)
        self.setFixedSize(width_px, height_px)
        self.setCursor(Qt.OpenHandCursor)
        self._on_moved = on_moved
        self._drag_offset: Optional[QPoint] = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 12, 6)
        layout.setSpacing(8)
        dot = QLabel("●")
        dot.setStyleSheet("color: #EF4444; font-size: 11px; background: transparent;")
        lbl = QLabel("Drag me anywhere")
        lbl.setFont(QFont("Sans Serif", 10, QFont.DemiBold))
        lbl.setStyleSheet("color: #F8FAFC; background: transparent;")
        layout.addWidget(dot)
        layout.addWidget(lbl)
        layout.addStretch(1)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        radius = self.height() / 2.0
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QColor(17, 19, 24, 242))
        painter.setPen(QPen(QColor("#38BDF8"), 1.6))
        painter.drawPath(path)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setCursor(Qt.ClosedHandCursor)
            self._drag_offset = event.pos()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            parent = self.parentWidget()
            new_pos = self.mapToParent(event.pos() - self._drag_offset)
            max_x = max(0, parent.width() - self.width())
            max_y = max(0, parent.height() - self.height())
            x = max(0, min(max_x, new_pos.x()))
            y = max(0, min(max_y, new_pos.y()))
            self.move(x, y)
            self._on_moved(x + parent.x(), y + parent.y())
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None and event.button() == Qt.LeftButton:
            self.setCursor(Qt.OpenHandCursor)
            self._drag_offset = None
            event.accept()


class PositionPickerOverlay(QDialog):
    """Full-screen blurred overlay that lets the user drag the Dynamic Island and save its X, Y."""

    def __init__(
        self,
        width_px: int,
        height_px: int,
        initial_x: Optional[int],
        initial_y: Optional[int],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        screen = QApplication.primaryScreen()
        geo = screen.geometry() if screen is not None else QApplication.desktop().screenGeometry()
        self.setGeometry(geo)

        self._bg_pixmap = self._capture_blurred_desktop(screen, geo)

        start_x = initial_x if initial_x is not None else geo.x() + (geo.width() - width_px) // 2
        start_y = initial_y if initial_y is not None else geo.y() + 14
        self.selected_x = start_x
        self.selected_y = start_y

        self._preview = _DraggableIslandPreview(width_px, height_px, self._on_preview_moved, self)
        self._preview.move(start_x - geo.x(), start_y - geo.y())

        # Centered control bar
        bar = QWidget(self)
        bar.setStyleSheet(
            "QWidget { background-color: rgba(15, 23, 42, 225); border: 1px solid #334155; border-radius: 12px; }"
            "QLabel { border: none; color: #F8FAFC; font-size: 13px; background: transparent; }"
            "QPushButton { border-radius: 6px; padding: 7px 14px; font-size: 12px; font-weight: 600; }"
        )
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(16, 10, 16, 10)
        bar_layout.setSpacing(12)

        self._coord_label = QLabel(f"Drag the Dynamic Island to place it  •  X: {start_x}, Y: {start_y}")
        bar_layout.addWidget(self._coord_label)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("QPushButton { background-color: #1E293B; color: #E2E8F0; border: 1px solid #334155; }")
        cancel_btn.clicked.connect(self.reject)
        bar_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save Position")
        save_btn.setStyleSheet("QPushButton { background-color: #22C55E; color: #052E16; border: none; }")
        save_btn.clicked.connect(self.accept)
        bar_layout.addWidget(save_btn)

        bar.adjustSize()
        bar.move((geo.width() - bar.width()) // 2, geo.height() - bar.height() - 60)

    def _capture_blurred_desktop(self, screen, geo) -> QPixmap:
        if screen is None:
            return QPixmap()
        raw = screen.grabWindow(0, geo.x(), geo.y(), geo.width(), geo.height())
        scene = QGraphicsScene()
        item = QGraphicsPixmapItem(raw)
        blur = QGraphicsBlurEffect()
        blur.setBlurRadius(10)
        item.setGraphicsEffect(blur)
        scene.addItem(item)

        blurred = QPixmap(raw.size())
        blurred.fill(Qt.transparent)
        painter = QPainter(blurred)
        scene.render(painter)
        painter.fillRect(blurred.rect(), QColor(15, 23, 42, 55))
        painter.end()
        return blurred

    def _on_preview_moved(self, x: int, y: int) -> None:
        self.selected_x = x
        self.selected_y = y
        self._coord_label.setText(f"Drag the Dynamic Island to place it  •  X: {x}, Y: {y}")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if not self._bg_pixmap.isNull():
            painter.drawPixmap(0, 0, self._bg_pixmap)
        else:
            painter.fillRect(self.rect(), QColor(15, 23, 42, 200))


class SettingsDialog(QDialog):
    """Dark-themed settings window for editing Voice Island keybindings, position, model path, and paste behavior."""

    def __init__(
        self,
        config_path: Path,
        on_saved: Optional[Callable[[dict], None]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.config_path = config_path
        self.on_saved = on_saved
        self.setWindowTitle(f"OpenBot Voice Island v{__version__} — Settings")
        self.setMinimumWidth(520)
        self.setStyleSheet(
            "QDialog { background-color: #0F172A; color: #F8FAFC; }"
            "QLabel { color: #CBD5E1; font-size: 12px; }"
            "QLineEdit, QComboBox, QSpinBox {"
            "  background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155;"
            "  border-radius: 6px; padding: 6px 8px; font-size: 12px;"
            "}"
            "QCheckBox { color: #E2E8F0; font-size: 12px; spacing: 8px; }"
            "QPushButton {"
            "  background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155;"
            "  border-radius: 6px; padding: 6px 12px; font-size: 12px; font-weight: 600;"
            "}"
            "QPushButton:hover { background-color: #334155; }"
        )

        with open(self.config_path, "r", encoding="utf-8") as f:
            self.cfg = json.load(f)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        title = QLabel("Voice Island Settings")
        title.setFont(QFont("Sans Serif", 14, QFont.Bold))
        title.setStyleSheet("color: #F8FAFC;")
        root.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        # Model path + Browse button
        model_row = QHBoxLayout()
        self.model_edit = QLineEdit(self.cfg.get("model_dir", ""))
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_model)
        model_row.addWidget(self.model_edit, 1)
        model_row.addWidget(browse_btn)
        form.addRow("Model folder:", model_row)

        # Hotkeys + Record buttons
        hk = self.cfg.get("hotkeys", {})
        toggle_row = QHBoxLayout()
        self.toggle_hk_edit = QLineEdit(hk.get("toggle_record", "<ctrl>+<alt>+<space>"))
        self.toggle_hk_edit.setPlaceholderText("<ctrl>+<alt>+<space>")
        toggle_rec_btn = QPushButton("Record…")
        toggle_rec_btn.clicked.connect(
            lambda: self._record_shortcut("Start / Stop", self.toggle_hk_edit, "toggle_record")
        )
        toggle_row.addWidget(self.toggle_hk_edit, 1)
        toggle_row.addWidget(toggle_rec_btn)
        form.addRow("Start / Stop shortcut:", toggle_row)

        copy_row = QHBoxLayout()
        self.copy_hk_edit = QLineEdit(hk.get("copy_only", "<ctrl>+<alt>+c"))
        self.copy_hk_edit.setPlaceholderText("<ctrl>+<alt>+c")
        copy_rec_btn = QPushButton("Record…")
        copy_rec_btn.clicked.connect(
            lambda: self._record_shortcut("Copy Only", self.copy_hk_edit, "copy_only")
        )
        copy_row.addWidget(self.copy_hk_edit, 1)
        copy_row.addWidget(copy_rec_btn)
        form.addRow("Copy-only shortcut:", copy_row)

        # Recording keys
        rk = self.cfg.get("recording_keys", {})
        self.enter_cb = QCheckBox("Press Enter while recording to insert at cursor")
        self.enter_cb.setChecked(bool(rk.get("insert_on_enter", True)))
        form.addRow("", self.enter_cb)

        self.esc_cb = QCheckBox("Press Esc while recording to cancel")
        self.esc_cb.setChecked(bool(rk.get("cancel_on_escape", True)))
        form.addRow("", self.esc_cb)

        # Paste mode
        paste_cfg = self.cfg.get("paste", {})
        self.paste_mode_combo = QComboBox()
        self.paste_mode_combo.addItems(["auto", "ctrl_v", "ctrl_shift_v", "type"])
        idx = self.paste_mode_combo.findText(paste_cfg.get("mode", "auto"))
        if idx >= 0:
            self.paste_mode_combo.setCurrentIndex(idx)
        form.addRow("Insert mode:", self.paste_mode_combo)

        # Threads
        self.threads_spin = QSpinBox()
        self.threads_spin.setRange(1, 16)
        self.threads_spin.setValue(int(self.cfg.get("num_threads", 4)))
        form.addRow("CPU threads:", self.threads_spin)

        # Free screen position (or reset to top-center)
        ui_cfg = self.cfg.get("ui", {})
        pos_row = QHBoxLayout()
        self.pos_x_edit = QLineEdit("" if ui_cfg.get("pos_x") is None else str(ui_cfg.get("pos_x")))
        self.pos_x_edit.setPlaceholderText("auto")
        self.pos_y_edit = QLineEdit("" if ui_cfg.get("pos_y") is None else str(ui_cfg.get("pos_y")))
        self.pos_y_edit.setPlaceholderText("auto")
        pick_pos_btn = QPushButton("Pick on Screen…")
        pick_pos_btn.setStyleSheet(
            "QPushButton { background-color: #0284C7; color: #F8FAFC; border: none; }"
            "QPushButton:hover { background-color: #0EA5E9; }"
        )
        pick_pos_btn.clicked.connect(self._pick_position_on_screen)
        reset_pos_btn = QPushButton("Reset")
        reset_pos_btn.clicked.connect(self._reset_position)
        pos_row.addWidget(QLabel("X:"))
        pos_row.addWidget(self.pos_x_edit)
        pos_row.addWidget(QLabel("Y:"))
        pos_row.addWidget(self.pos_y_edit)
        pos_row.addWidget(pick_pos_btn)
        pos_row.addWidget(reset_pos_btn)
        form.addRow("Island position:", pos_row)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(260, 640)
        self.width_spin.setValue(max(260, min(640, int(ui_cfg.get("width_px", 340)))))
        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(260, 640)
        self.width_slider.setValue(self.width_spin.value())
        self.width_slider.valueChanged.connect(self.width_spin.setValue)
        self.width_spin.valueChanged.connect(self.width_slider.setValue)
        w_row = QHBoxLayout()
        w_row.addWidget(self.width_slider, 1)
        w_row.addWidget(self.width_spin)
        form.addRow("Island width (px):", w_row)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(38, 90)
        self.height_spin.setValue(max(38, min(90, int(ui_cfg.get("height_px", 46)))))
        self.height_slider = QSlider(Qt.Horizontal)
        self.height_slider.setRange(38, 90)
        self.height_slider.setValue(self.height_spin.value())
        self.height_slider.valueChanged.connect(self.height_spin.setValue)
        self.height_spin.valueChanged.connect(self.height_slider.setValue)
        h_row = QHBoxLayout()
        h_row.addWidget(self.height_slider, 1)
        h_row.addWidget(self.height_spin)
        form.addRow("Island height (px):", h_row)

        root.addLayout(form)

        # Live Dynamic Island size preview
        preview_box = QWidget()
        preview_box.setMinimumHeight(110)
        preview_box.setStyleSheet(
            "background-color: #0B1220; border: 1px dashed #334155; border-radius: 10px;"
        )
        preview_layout = QVBoxLayout(preview_box)
        preview_layout.setContentsMargins(12, 10, 12, 10)
        preview_title = QLabel("Live Size Preview")
        preview_title.setAlignment(Qt.AlignCenter)
        preview_title.setStyleSheet("color: #64748B; font-size: 11px; border: none;")
        preview_layout.addWidget(preview_title)

        self._size_preview = _DraggableIslandPreview(
            self.width_spin.value(),
            self.height_spin.value(),
            lambda _x, _y: None,
            preview_box,
        )
        self._size_preview.setCursor(Qt.ArrowCursor)
        preview_layout.addWidget(self._size_preview, 0, Qt.AlignCenter)
        root.addWidget(preview_box)

        self.width_spin.valueChanged.connect(self._update_size_preview)
        self.height_spin.valueChanged.connect(self._update_size_preview)

        hint = QLabel(
            f"Tip: You can also drag the Dynamic Island pill directly on screen.\nConfig: {self.config_path}"
        )
        hint.setStyleSheet("color: #64748B; font-size: 11px;")
        hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save & Apply")
        save_btn.setStyleSheet(
            "QPushButton { background-color: #22C55E; color: #052E16; border: none; }"
            "QPushButton:hover { background-color: #4ADE80; }"
        )
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

    def _browse_model(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select OpenBot STT Model Folder", self.model_edit.text()
        )
        if folder:
            self.model_edit.setText(folder)

    def _record_shortcut(self, label: str, target_edit: QLineEdit, cfg_key: str) -> None:
        cap = ShortcutCaptureDialog(label, parent=self)
        if cap.exec_() == QDialog.Accepted and cap.captured_shortcut:
            target_edit.setText(cap.captured_shortcut)
            self.cfg.setdefault("hotkeys", {})[cfg_key] = cap.captured_shortcut
            self._write_and_notify()

    def _update_size_preview(self) -> None:
        self._size_preview.setFixedSize(self.width_spin.value(), self.height_spin.value())

    def _pick_position_on_screen(self) -> None:
        self.hide()
        QApplication.processEvents()
        picker = PositionPickerOverlay(
            width_px=self.width_spin.value(),
            height_px=self.height_spin.value(),
            initial_x=self._parse_optional_int(self.pos_x_edit.text()),
            initial_y=self._parse_optional_int(self.pos_y_edit.text()),
        )
        if picker.exec_() == QDialog.Accepted:
            self.pos_x_edit.setText(str(picker.selected_x))
            self.pos_y_edit.setText(str(picker.selected_y))
            self.cfg.setdefault("ui", {})["pos_x"] = picker.selected_x
            self.cfg["ui"]["pos_y"] = picker.selected_y
            self._write_and_notify()
        self.show()
        self.raise_()
        self.activateWindow()

    def _reset_position(self) -> None:
        self.pos_x_edit.clear()
        self.pos_y_edit.clear()

    def _parse_optional_int(self, text: str) -> Optional[int]:
        val = text.strip()
        if not val:
            return None
        try:
            return int(val)
        except ValueError:
            return None

    def _write_and_notify(self) -> None:
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)
            f.write("\n")
        if self.on_saved is not None:
            self.on_saved(self.cfg)

    def _save(self) -> None:
        self.cfg["model_dir"] = self.model_edit.text().strip()
        self.cfg["num_threads"] = self.threads_spin.value()
        self.cfg.setdefault("hotkeys", {})["toggle_record"] = self.toggle_hk_edit.text().strip()
        self.cfg["hotkeys"]["copy_only"] = self.copy_hk_edit.text().strip()
        self.cfg.setdefault("recording_keys", {})["insert_on_enter"] = self.enter_cb.isChecked()
        self.cfg["recording_keys"]["cancel_on_escape"] = self.esc_cb.isChecked()
        self.cfg.setdefault("paste", {})["mode"] = self.paste_mode_combo.currentText()
        ui_cfg = self.cfg.setdefault("ui", {})
        ui_cfg.pop("top_margin_px", None)
        ui_cfg["width_px"] = self.width_spin.value()
        ui_cfg["height_px"] = self.height_spin.value()
        ui_cfg["pos_x"] = self._parse_optional_int(self.pos_x_edit.text())
        ui_cfg["pos_y"] = self._parse_optional_int(self.pos_y_edit.text())

        self._write_and_notify()
        self.accept()
