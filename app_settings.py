# app_settings.py
import json
import os
import re

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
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
    QComboBox,
    QPushButton,
    QFileDialog,
    QColorDialog,
    QScrollArea,
    QWidget,
)

import theme

# 预设字体（纯 family 名，避免中文备注导致无效）
PRESET_FONTS = [
    "Consolas",
    "Cascadia Mono",
    "JetBrains Mono",
    "Fira Code",
    "Source Code Pro",
    "Microsoft YaHei",
    "Microsoft YaHei UI",
    "Segoe UI",
    "Arial",
    "Tahoma",
    "Verdana",
    "Courier New",
    "SimSun",
    "SimHei",
    "KaiTi",
]

CUSTOM_THEME_DEFAULT = {
    "enabled": False,
    "bg": "#1e1e1e",
    "panel": "#252526",
    "text": "#d4d4d4",
    "accent": "#0a84ff",
}

DEFAULTS = {
    "player": "",
    "refresh_sec": 15,
    "thumb_workers": 3,
    "thumb_gap": 0.30,
    "visible_only": True,
    "show_detail": True,
    "tree_animated": True,
    # ---- 上线推送 ----
    "notify_enabled": True,
    "notify_players": [],
    "toast_seconds": 10,
    "toast_scale": 255,
    # ---- 界面 / 外观 ----
    "theme": "",
    "ui_scale": 80,
    "font_family": "Consolas",
    "font_path": "",
    "font_size": 12,
    "font_style": "加粗",
    "thumb_size": 100,
    "skin_thumb_size": 100,
    "skin_grid_size": 100,
    "custom_theme": dict(CUSTOM_THEME_DEFAULT),
}

MAX_TOASTS = 5


def load_settings(path):
    data = dict(DEFAULTS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data.update(json.load(f) or {})
    except Exception:
        pass
    if isinstance(data.get("notify_players"), str):
        data["notify_players"] = _split_names(data["notify_players"])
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
    def __init__(self, settings, parent=None, preview_func=None,
                 on_test_notify=None, on_test_ping=None):
        super().__init__(parent)
        self.preview_func = preview_func
        self.on_test_notify = on_test_notify
        self.on_test_ping = on_test_ping
        self.setWindowTitle("DDnetGI 设置")
        self.resize(1000, 800)
        self.setMinimumWidth(520)
        self.setSizeGripEnabled(True)   # 右下角显示缩放抓手

        self._sliders = {}

        def slider_row(key, minv, maxv, value, suffix):
            s = QSlider(Qt.Horizontal)
            s.setRange(minv, maxv)
            s.setValue(value)
            s.setTickPosition(QSlider.TicksBelow)
            s.setTickInterval(max(1, (maxv - minv) // 5))
            lb = QLabel(f"{value}{suffix}")
            lb.setMinimumWidth(66)
            lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            s.valueChanged.connect(lambda v, l=lb, sf=suffix: l.setText(f"{v}{sf}"))
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(s, 1)
            row.addWidget(lb)
            self._sliders[key] = (s, lb, suffix)
            return row, s

        # ---------- 基础 ----------
        self.player_edit = QLineEdit(settings.get("player", ""))
        self.player_edit.setPlaceholderText("必填，例如：namelesstee")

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

        self.visible_check = QCheckBox("只在可见区域加载缩略图")
        self.visible_check.setChecked(bool(settings.get("visible_only", True)))

        self.show_detail_check = QCheckBox("显示中间详情区域")
        self.show_detail_check.setChecked(
            bool(settings.get("show_detail", True))
        )

        self.anim_check = QCheckBox("展开/折叠动画")
        self.anim_check.setChecked(
            bool(settings.get("tree_animated", True))
        )

        # ---------- 通知 ----------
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
        self.notify_info.setStyleSheet("color: #888;")

        self.toast_spin = QSpinBox()
        self.toast_spin.setRange(0, 120)
        self.toast_spin.setSuffix(" 秒后自动消失")
        self.toast_spin.setValue(int(settings.get("toast_seconds", 10)))
        self.scale_slider = QSlider(Qt.Horizontal)
        self.scale_slider.setRange(0, 500)
        self.scale_slider.setSingleStep(5)
        self.scale_slider.setTickInterval(100)
        self.scale_slider.setTickPosition(QSlider.TicksBelow)
        self.scale_slider.setValue(int(settings.get("toast_scale", 100)))
        self.scale_label = QLabel(f"{self.scale_slider.value()}%")
        self.scale_label.setMinimumWidth(52)
        self.scale_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.addWidget(self.scale_slider, 1)
        scale_row.addWidget(self.scale_label)

        # ---------- 界面 / 外观 ----------
        ui_scale_row, _ = slider_row(
            "ui_scale", 50, 200, int(settings.get("ui_scale", 100)), "%"
        )
        font_size_row, _ = slider_row(
            "font_size", 6, 24, int(settings.get("font_size", 10)), " pt"
        )
        thumb_row, _ = slider_row(
            "thumb_size", 24, 160, int(settings.get("thumb_size", 60)), " px"
        )
        skin_thumb_row, _ = slider_row(
            "skin_thumb_size", 20, 120, int(settings.get("skin_thumb_size", 48)), " px"
        )
        skin_grid_row, _ = slider_row(
            "skin_grid_size", 32, 160, int(settings.get("skin_grid_size", 64)), " px"
        )

        self.font_combo = QComboBox()
        self.font_combo.addItems(PRESET_FONTS)
        fam = settings.get("font_family") or "Consolas"
        idx = self.font_combo.findText(fam)
        if idx < 0:
            self.font_combo.addItem(fam)
            idx = self.font_combo.count() - 1
        self.font_combo.setCurrentIndex(idx)

        self.font_path_edit = QLineEdit(settings.get("font_path", ""))
        self.font_path_edit.setPlaceholderText("可选：选择 .ttf/.otf/.ttc，优先生效")
        browse_font = QPushButton("选择…")
        browse_font.clicked.connect(self._browse_font)
        font_path_row = QHBoxLayout()
        font_path_row.setContentsMargins(0, 0, 0, 0)
        font_path_row.addWidget(self.font_path_edit, 1)
        font_path_row.addWidget(browse_font)

        self.font_style_combo = QComboBox()
        self.font_style_combo.addItems(["常规", "加粗", "斜体", "加粗斜体"])
        si = self.font_style_combo.findText(settings.get("font_style", "常规"))
        self.font_style_combo.setCurrentIndex(max(0, si))

        # ---------- 主题 ----------
        self.theme_combo = QComboBox()
        try:
            theme_names = theme.theme_names()
        except Exception:
            theme_names = []
        for tid, label in theme_names:
            self.theme_combo.addItem(label, tid)
        ti = self.theme_combo.findData(settings.get("theme"))
        if ti < 0:
            ti = self.theme_combo.findData(getattr(theme, "DEFAULT_THEME", ""))
        if ti >= 0:
            self.theme_combo.setCurrentIndex(ti)

        ct = dict(CUSTOM_THEME_DEFAULT)
        ct.update(settings.get("custom_theme") or {})
        self._ct = ct
        self._ct_enabled = QCheckBox("启用自定义主题（覆盖当前主题配色）")
        self._ct_enabled.setChecked(bool(ct.get("enabled")))
        self._ct_btns = {}
        ct_row = QHBoxLayout()
        ct_row.setContentsMargins(0, 0, 0, 0)
        for key, label in (
            ("bg", "背景"),
            ("panel", "面板"),
            ("text", "文字"),
            ("accent", "强调"),
        ):
            btn = QPushButton(label)
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda checked=False, k=key: self._pick_ct_color(k))
            self._ct_btns[key] = btn
            ct_row.addWidget(btn)
        self._update_ct_buttons()

        # ---------- 测试 ----------
        self.test_notify_btn = QPushButton("🔔 测试通知")
        self.test_notify_btn.setEnabled(bool(on_test_notify))
        if on_test_notify:
            self.test_notify_btn.clicked.connect(lambda: on_test_notify())
        self.test_ping_btn = QPushButton("📶 测试延迟")
        self.test_ping_btn.setEnabled(bool(on_test_ping))
        if on_test_ping:
            self.test_ping_btn.clicked.connect(lambda: on_test_ping())
        test_row = QHBoxLayout()
        test_row.setContentsMargins(0, 0, 0, 0)
        test_row.addWidget(self.test_notify_btn)
        test_row.addWidget(self.test_ping_btn)
        test_row.addStretch(1)

        # ---------- 表单 ----------
        form = QFormLayout()
        form.addRow("主玩家名称:", self.player_edit)
        form.addRow("服务器刷新间隔:", self.refresh_spin)
        form.addRow("缩略图并发数:", self.workers_spin)
        form.addRow("缩略图请求间隔:", self.gap_spin)
        form.addRow("", self.visible_check)
        form.addRow("", self.show_detail_check)
        form.addRow("", self.anim_check)
        form.addRow(QLabel("—— 上线推送 ——"))
        form.addRow("", self.notify_check)
        form.addRow("推送好友:", self.notify_info)
        form.addRow("通知停留:", self.toast_spin)
        form.addRow("通知大小:", scale_row)
        form.addRow(QLabel("—— 界面 / 外观 ——"))
        form.addRow("界面缩放:", ui_scale_row)
        form.addRow("界面字体:", self.font_combo)
        form.addRow("自定义字体:", font_path_row)
        form.addRow("字体大小:", font_size_row)
        form.addRow("字体样式:", self.font_style_combo)
        form.addRow("地图缩略图:", thumb_row)
        form.addRow("皮肤缩略图:", skin_thumb_row)
        form.addRow("皮肤浏览格子:", skin_grid_row)
        form.addRow(QLabel("—— 主题 ——"))
        form.addRow("界面主题:", self.theme_combo)
        form.addRow("", self._ct_enabled)
        form.addRow("自定义配色:", ct_row)
        form.addRow(QLabel("—— 测试 ——"))
        form.addRow("", test_row)

        inner = QWidget()
        inner.setLayout(form)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(inner)
        scroll = self.scroll


        reset_btn = QPushButton("↩ 全部恢复默认")
        reset_btn.clicked.connect(self._reset_defaults)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText("保存")
        box.button(QDialogButtonBox.Cancel).setText("取消")
        box.accepted.connect(self._on_accept)
        box.rejected.connect(self.reject)

        bottom = QHBoxLayout()
        bottom.addWidget(reset_btn)
        bottom.addStretch(1)
        bottom.addWidget(box)

        layout = QVBoxLayout(self)
        layout.addWidget(scroll, 1)
        layout.addLayout(bottom)

    # ---------- 内部 ----------
    def _browse_font(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择字体文件",
            "",
            "字体文件 (*.ttf *.otf *.ttc);;所有文件 (*.*)",
        )
        if path:
            self.font_path_edit.setText(path.replace("\\", "/"))

    def _update_ct_buttons(self):
        names = {"bg": "背景", "panel": "面板", "text": "文字", "accent": "强调"}
        for key, btn in self._ct_btns.items():
            c = self._ct.get(key) or CUSTOM_THEME_DEFAULT[key]
            qc = QColor(c)
            bright = (0.299 * qc.red() + 0.587 * qc.green() + 0.114 * qc.blue()) > 140
            fg = "#000000" if bright else "#FFFFFF"
            btn.setText(f"{names[key]} {c.upper()}")
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {c}; color: {fg}; }}"
            )

    def _pick_ct_color(self, key):
        cur = QColor(self._ct.get(key) or CUSTOM_THEME_DEFAULT[key])
        c = QColorDialog.getColor(cur, self, "选择主题颜色")
        if c.isValid():
            self._ct[key] = c.name()
            self._update_ct_buttons()

    def _on_scale_changed(self, value):
        self.scale_label.setText(f"{value}%")
        if self.preview_func is not None:
            self.preview_func(value)

    def _on_accept(self):
        if not self.player_edit.text().strip():
            self.scroll.verticalScrollBar().setValue(0)
            self.player_edit.setFocus()
            self.player_edit.setToolTip("主玩家名不能为空，否则无法保存")
            return
        self.accept()


    def _reset_defaults(self):
        d = DEFAULTS
        # 主玩家名属于身份信息，不参与“全部恢复默认”，否则空值会导致保存被拦截
        cur_player = self.player_edit.text().strip()
        self.player_edit.setText(cur_player or d["player"])
        self.refresh_spin.setValue(d["refresh_sec"])
        self.workers_spin.setValue(d["thumb_workers"])
        self.gap_spin.setValue(d["thumb_gap"])
        self.visible_check.setChecked(d["visible_only"])
        self.notify_check.setChecked(d["notify_enabled"])
        self.toast_spin.setValue(d["toast_seconds"])
        self.scale_slider.setValue(d["toast_scale"])

        for key, (s, lb, sf) in self._sliders.items():
            v = int(d.get(key, s.minimum()))
            s.setValue(v)
            lb.setText(f"{v}{sf}")

        idx = self.font_combo.findText(d["font_family"])
        if idx < 0:
            idx = 0
        self.font_combo.setCurrentIndex(idx)
        self.font_path_edit.setText(d["font_path"])
        sidx = self.font_style_combo.findText(d["font_style"])
        self.font_style_combo.setCurrentIndex(max(0, sidx))

        tidx = self.theme_combo.findData(getattr(theme, "DEFAULT_THEME", ""))
        if tidx >= 0:
            self.theme_combo.setCurrentIndex(tidx)

        self._ct = dict(CUSTOM_THEME_DEFAULT)
        self._ct_enabled.setChecked(False)
        self._update_ct_buttons()

    def values(self):
        return {
            "player": self.player_edit.text().strip(),
            "refresh_sec": self.refresh_spin.value(),
            "thumb_workers": self.workers_spin.value(),
            "thumb_gap": round(self.gap_spin.value(), 2),
            "visible_only": self.visible_check.isChecked(),
            "show_detail": self.show_detail_check.isChecked(),
            "tree_animated": self.anim_check.isChecked(),
            "notify_enabled": self.notify_check.isChecked(),
            "notify_players": list(self._notify_players),
            "toast_seconds": self.toast_spin.value(),
            "toast_scale": self.scale_slider.value(),
            "ui_scale": self._sliders["ui_scale"][0].value(),
            "font_family": self.font_combo.currentText(),
            "font_path": self.font_path_edit.text().strip(),
            "font_size": self._sliders["font_size"][0].value(),
            "font_style": self.font_style_combo.currentText(),
            "thumb_size": self._sliders["thumb_size"][0].value(),
            "skin_thumb_size": self._sliders["skin_thumb_size"][0].value(),
            "skin_grid_size": self._sliders["skin_grid_size"][0].value(),
            "theme": self.theme_combo.currentData() or "",
            "custom_theme": dict(self._ct, enabled=self._ct_enabled.isChecked()),
        }
