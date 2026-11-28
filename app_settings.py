# app_settings.py
import json
import os
import re

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QDialogButtonBox,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    QLabel,
    QSlider,
    QComboBox,
)
from theme import DEFAULT_THEME, normalize_theme, theme_names


DEFAULTS = {
    "player": "",
    "theme": DEFAULT_THEME,  # 界面主题 id
    "refresh_sec": 10,
    "thumb_workers": 3,
    "thumb_gap": 0.30,
    "visible_only": True,
    # ---- 上线推送 ----
    "notify_enabled": True,
    "notify_players": [],  # 监听名单（列表）
    "toast_seconds": 10,  # 多少秒后自动销毁，0 = 不自动删
    "toast_scale": 100,  # 应用内通知大小 0~100%，0 = 不显示应用内弹窗
}

MAX_TOASTS = 5  # 同时最多 5 条


def load_settings(path):
    data = dict(DEFAULTS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data.update(json.load(f) or {})
    except Exception:
        pass
    if isinstance(data.get("notify_players"), str):
        data["notify_players"] = _split_names(data["notify_players"])
    data["theme"] = normalize_theme(data.get("theme"))
    return data


def save_settings(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _split_names(text):
    return [p for p in re.split(r"[,，;；\s]+", text or "") if p]


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None, preview_func=None):
        super().__init__(parent)
        # preview_func(pct)：拖动滑块时实时回调，用来弹测试通知
        self.preview_func = preview_func
        self.setWindowTitle("DDnetGI 设置")
        self.setMinimumWidth(460)

        self.player_edit = QLineEdit(settings.get("player", ""))
        self.player_edit.setPlaceholderText("必填，例如：adyy6")

        self.refresh_spin = QSpinBox()
        self.refresh_spin.setRange(3, 300)
        self.refresh_spin.setSuffix(" 秒")
        self.refresh_spin.setValue(int(settings.get("refresh_sec", 10)))

        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 8)
        self.workers_spin.setValue(int(settings.get("thumb_workers", 3)))

        self.gap_spin = QDoubleSpinBox()
        self.gap_spin.setRange(0.05, 2.0)
        self.gap_spin.setSingleStep(0.05)
        self.gap_spin.setDecimals(2)
        self.gap_spin.setSuffix(" 秒/请求")
        self.gap_spin.setValue(float(settings.get("thumb_gap", 0.30)))
        self.theme_combo = QComboBox()
        for tid, label in theme_names():
            self.theme_combo.addItem(label, tid)
        tidx = self.theme_combo.findData(
            normalize_theme(settings.get("theme", DEFAULT_THEME))
        )
        if tidx >= 0:
            self.theme_combo.setCurrentIndex(tidx)


        self.visible_check = QCheckBox("只在可见区域加载缩略图")
        self.visible_check.setChecked(bool(settings.get("visible_only", True)))

        # ---- 上线推送 ----
        self.notify_check = QCheckBox("启用玩家上线推送（Windows 通知）")
        self.notify_check.setChecked(bool(settings.get("notify_enabled", True)))

        names = settings.get("notify_players") or []
        if isinstance(names, str):
            names = _split_names(names)
        self._notify_players = list(names)

        if names:
            preview = "、".join(names[:12]) + ("…" if len(names) > 12 else "")
            text = f"已开启推送的好友（{len(names)} 人）：\n{preview}"
        else:
            text = "尚未添加。到「⭐ 收藏玩家」里对好友右键 → 🔔 添加上线推送"
        self.notify_info = QLabel(text)
        self.notify_info.setWordWrap(True)
        self.notify_info.setObjectName("hint")

        self.toast_spin = QSpinBox()
        self.toast_spin.setRange(0, 120)
        self.toast_spin.setSuffix(" 秒后自动消失")
        self.toast_spin.setValue(int(settings.get("toast_seconds", 10)))
        self.scale_slider = QSlider(Qt.Horizontal)
        self.scale_slider.setRange(0, 500)
        self.scale_slider.setSingleStep(5)
        self.scale_slider.setPageStep(50)
        self.scale_slider.setTickInterval(100)
        self.scale_slider.setTickPosition(QSlider.TicksBelow)
        self.scale_slider.setValue(int(settings.get("toast_scale", 100)))
        self.scale_slider.setToolTip(
            "应用内通知大小：0% 关闭弹窗，100% 默认，最大 500%"
        )

        self.scale_label = QLabel(f"{self.scale_slider.value()}%")
        self.scale_label.setMinimumWidth(52)
        self.scale_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.addWidget(self.scale_slider, 1)
        scale_row.addWidget(self.scale_label)

        self.scale_slider.valueChanged.connect(self._on_scale_changed)

        form = QFormLayout()
        form.addRow("界面主题:", self.theme_combo)
        form.addRow("主玩家名称:", self.player_edit)
        form.addRow("服务器刷新间隔:", self.refresh_spin)
        form.addRow("缩略图并发数:", self.workers_spin)
        form.addRow("缩略图请求间隔:", self.gap_spin)
        form.addRow("", self.visible_check)
        form.addRow(QLabel("—— 上线推送 ——"))
        form.addRow("", self.notify_check)
        form.addRow("推送好友:", self.notify_info)

        form.addRow("通知停留:", self.toast_spin)
        form.addRow("通知大小:", scale_row)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText("保存")
        box.button(QDialogButtonBox.Cancel).setText("取消")
        box.accepted.connect(self._on_accept)
        box.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(box)

    def _on_scale_changed(self, value):
        self.scale_label.setText(f"{value}%")
        if self.preview_func is not None:
            self.preview_func(value)

    def _on_accept(self):
        if not self.player_edit.text().strip():
            self.player_edit.setFocus()
            return
        self.accept()

    def values(self):
        return {
            "player": self.player_edit.text().strip(),
            "theme": self.theme_combo.currentData() or DEFAULT_THEME,
            "refresh_sec": self.refresh_spin.value(),
            "thumb_workers": self.workers_spin.value(),
            "thumb_gap": round(self.gap_spin.value(), 2),
            "visible_only": self.visible_check.isChecked(),
            "notify_enabled": self.notify_check.isChecked(),
            "notify_players": list(self._notify_players),
            "toast_seconds": self.toast_spin.value(),
            "toast_scale": self.scale_slider.value(),
        }
