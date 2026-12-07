# skin_dialog.py
import os

from PyQt5.QtCore import Qt, QSize, QUrl, QTimer, QPointF
from PyQt5.QtGui import QIcon, QPainter, QPalette, QDesktopServices, QColor, QCursor, QPixmap
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QListView, QSplitter, QWidget,
    QFileDialog, QColorDialog, QApplication, QComboBox, QSlider, QGridLayout,
)


import skin_loader

import math
import random
import tee_render
class SkinPreview(QWidget):
    """Tee 预览：跟随转向 + 表情选择 + 眨眼 + 染色 + 滚轮缩放 + 点击平滑移动 + 右键复位。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 300)
        self.setMouseTracking(True)

        self._cache = None
        self._missing_text = "未找到皮肤"
        self._dir = -math.pi / 2.0
        self._target = -math.pi / 2.0
        self._blink = False
        self._eye_key = "eye_normal"
        self._body_color = None
        self._feet_color = None
        self._bg_mode = "checker"

        # 缩放 / 平移
        self._zoom = 1.0
        self._offset = QPointF(0.0, 0.0)
        self._target_offset = QPointF(0.0, 0.0)

        # 拖拽
        self._dragging = False
        self._drag_last = QPointF(0.0, 0.0)


        # 底部条：表情标签 + 下拉框，包在布局里，整体给背景色
        self.bottom_bar = QWidget(self)
        self.bottom_bar.setObjectName("bottomBar")
        bl = QHBoxLayout(self.bottom_bar)
        bl.setContentsMargins(8, 4, 8, 4)
        bl.setSpacing(6)

        self.eye_label = QLabel("表情:")
        self.eye_combo = QComboBox()
        for key in tee_render.EYE_ORDER:
            self.eye_combo.addItem(tee_render.EYE_LABELS.get(key, key), key)
        self.eye_combo.setFixedWidth(92)
        self.eye_combo.setToolTip("选择表情")
        self.eye_combo.currentIndexChanged.connect(self._on_eye_changed)

        bl.addWidget(self.eye_label)
        bl.addWidget(self.eye_combo)

        self.bg_label = QLabel("背景:")
        self.bg_combo = QComboBox()
        for label, key in (
            ("棋盘", "checker"),
            ("黑", "black"),
            ("白", "white"),
            ("灰", "gray"),
        ):
            self.bg_combo.addItem(label, key)
        self.bg_combo.setFixedWidth(100)
        self.bg_combo.setToolTip("预览背景")
        self.bg_combo.currentIndexChanged.connect(self._on_bg_changed)

        bl.addWidget(self.bg_label)
        bl.addWidget(self.bg_combo)
        bl.addStretch(1)

        _base = self.palette().color(QPalette.Base).name()
        # 纯白就写 #ffffff；这里用主题输入框底色，浅色主题下就是白色
        self.bottom_bar.setStyleSheet(
            f"#bottomBar {{ background-color: {_base}; }}"
        )


        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        self._blink_timer = QTimer(self)
        self._blink_timer.setSingleShot(True)
        self._blink_timer.timeout.connect(self._do_blink)
        self._schedule_blink()

    # ---------- 外部接口 ----------
    def set_skin(self, path, body_color=None, feet_color=None):
        self._cache = tee_render.load_skin(path) if path else None
        self._missing_text = "未找到皮肤"
        if body_color is not None:
            self._body_color = body_color
        if feet_color is not None:
            self._feet_color = feet_color
        self.update()
    def set_missing(self, text="未找到皮肤"):
        self._cache = None
        self._missing_text = text or "未找到皮肤"
        self.update()

    def set_colors(self, body_color=None, feet_color=None):
        self._body_color = body_color
        self._feet_color = feet_color
        self.update()

    def set_preview(self, path, *args, **kwargs):
        self.set_skin(path)

    def set_pixmap(self, pm=None):
        if pm is None:
            self._cache = None
            self.update()

    # ---------- 表情 / 眨眼 ----------
    def _on_eye_changed(self, idx):
        self._eye_key = self.eye_combo.itemData(idx) or "eye_normal"
        self.update()

    def _on_bg_changed(self, idx):
        self._bg_mode = self.bg_combo.itemData(idx) or "checker"
        self.update()

    def _schedule_blink(self):
        self._blink_timer.start(random.randint(2500, 6000))

    def _do_blink(self):
        self._blink = True
        self.update()
        QTimer.singleShot(130, self._end_blink)
        self._schedule_blink()

    def _end_blink(self):
        self._blink = False
        self.update()

    # ---------- 交互 ----------
    def _center(self):
        return self.width() / 2.0, (self.height() - 44) / 2.0

    def _update_target(self, pos):
        cx, cy = self._center()
        cx += self._offset.x()
        cy += self._offset.y()
        self._target = math.atan2(pos.y() - cy, pos.x() - cx)

    def enterEvent(self, e):
        self._update_target(self.mapFromGlobal(QCursor.pos()))
        super().enterEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_last = QPointF(e.pos())
        elif e.button() == Qt.RightButton:
            self._reset_view()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._dragging:
            pos = QPointF(e.pos())
            delta = pos - self._drag_last
            self._drag_last = pos
            # 相对移动：按住拖到哪就走到哪
            self._offset = QPointF(self._offset.x() + delta.x(),
                                   self._offset.y() + delta.y())
            self._target_offset = QPointF(self._offset)
        self._update_target(e.pos())
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._dragging = False
        super().mouseReleaseEvent(e)


    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120.0
        if steps:
            self._zoom = max(0.4, min(4.0, self._zoom * (1.15 ** steps)))
            self.update()
        e.accept()

    def _reset_view(self):
        self._dragging = False
        self._zoom = 1.0
        self._offset = QPointF(0.0, 0.0)
        self._target_offset = QPointF(0.0, 0.0)
        self._dir = -math.pi / 2.0
        self._target = -math.pi / 2.0
        self.update()

    def _tick(self):
        d = (self._target - self._dir + math.pi) % (2 * math.pi) - math.pi
        if abs(d) < 0.005:
            self._dir = self._target
        else:
            self._dir += d * 0.22

        dx = self._target_offset.x() - self._offset.x()
        dy = self._target_offset.y() - self._offset.y()
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            self._offset = QPointF(self._target_offset)
        else:
            self._offset = QPointF(self._offset.x() + dx * 0.2,
                                   self._offset.y() + dy * 0.2)
        self.update()

    # ---------- 布局 / 绘制 ----------
    def resizeEvent(self, e):
        bar_h = 40
        self.bottom_bar.setGeometry(0, self.height() - bar_h, self.width(), bar_h)
        self.bottom_bar.raise_()
        super().resizeEvent(e)
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w, h = self.width(), self.height()
        if self._bg_mode == "black":
            p.fillRect(self.rect(), QColor(0, 0, 0))
        elif self._bg_mode == "white":
            p.fillRect(self.rect(), QColor(255, 255, 255))
        elif self._bg_mode == "gray":
            p.fillRect(self.rect(), QColor(128, 128, 128))
        else:
            cell = 12
            c1, c2 = QColor(42, 45, 54), QColor(52, 56, 66)
            for y in range(0, h, cell):
                for x in range(0, w, cell):
                    p.fillRect(x, y, cell, cell,
                               c1 if ((x // cell + y // cell) % 2 == 0) else c2)

        if not self._cache:
            p.setPen(QColor(200, 130, 130))
            p.drawText(self.rect(), Qt.AlignCenter,
                       self._missing_text or "未找到皮肤")
            return


        # 实际包围盒，按它等比缩放，保证整个 Tee 都在可视区
        l, t, r, b = tee_render.get_bounds(self._cache, show_hands=False)

        bw = max(1.0, r - l)
        bh = max(1.0, b - t)

        margin = 12
        bottom_bar = 44          # 底部「表情:」栏高度
        avail_w = max(1, w - 2 * margin)
        avail_h = max(1, h - bottom_bar - 2 * margin)

        k = min(avail_w / bw, avail_h / bh) * self._zoom
        k = max(0.05, min(k, 8.0))

        area_cx = w / 2.0
        area_cy = margin + avail_h / 2.0

        # 让包围盒中心落到可视区中心（+ 拖拽偏移）
        ox = area_cx - (l + r) / 2.0 * k + self._offset.x()
        oy = area_cy - (t + b) / 2.0 * k + self._offset.y()

        p.save()
        p.translate(ox, oy)
        p.scale(k, k)

        tee_render.draw_tee(
            p, self._cache, 0.0, 0.0, self._dir, self._eye_key,
            mirror=False, blink=self._blink, show_hands=False,
            body_color=self._body_color, feet_color=self._feet_color,
        )

        p.restore()


class SkinBrowserDialog(QDialog):
    BATCH = 12
    ICON = 64

    def __init__(self, settings=None, parent=None, initial_name="",
                 body_color=None, feet_color=None, on_dir_changed=None,
                 icon_size=64):
        super().__init__(parent)
        self.setWindowTitle("DDnetGI 皮肤浏览")
        self.resize(940, 620)
        self.ICON = max(32, int(icon_size or 64))
        self.on_dir_changed = on_dir_changed

        self.body_color = body_color if body_color else None
        self.feet_color = feet_color if feet_color else None
        self._pending = []
        self._dir = ""

        # 目录行
        self.dir_edit = QLineEdit(
            skin_loader.resolve_skin_dir((settings or {}).get("skin_dir"))
        )
        browse = QPushButton("浏览…")
        refresh = QPushButton("刷新")
        browse.clicked.connect(self._browse)
        refresh.clicked.connect(self._commit_dir)
        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("皮肤目录:"))
        dir_row.addWidget(self.dir_edit, 1)
        dir_row.addWidget(browse)
        dir_row.addWidget(refresh)

        # 搜索
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索皮肤名…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_filter)

        self.list = QListWidget()
        self.list.setViewMode(QListView.IconMode)
        self.list.setIconSize(QSize(self.ICON, self.ICON))
        self.list.setGridSize(QSize(self.ICON + 30, self.ICON + 36))
        self.list.setResizeMode(QListView.Adjust)
        self.list.setMovement(QListView.Static)
        self.list.setUniformItemSizes(False)

        self.list.setWordWrap(True)
        self.list.setSpacing(4)
        self.list.itemSelectionChanged.connect(self._refresh_preview)
        self.list.itemDoubleClicked.connect(lambda it: self._copy_path())

        # 右侧
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        self.preview = SkinPreview()
        rl.addWidget(self.preview, 1)
        self.name_label = QLabel("—")
        self.name_label.setAlignment(Qt.AlignCenter)
        rl.addWidget(self.name_label)

        self.body_btn = QPushButton("身体色: 默认")
        self.feet_btn = QPushButton("脚色: 默认")
        self.body_btn.clicked.connect(lambda: self._pick_color("body"))
        self.feet_btn.clicked.connect(lambda: self._pick_color("feet"))
        clear_btn = QPushButton("恢复默认配色")
        clear_btn.clicked.connect(self._clear_colors)
        rl.addWidget(self.body_btn)
        rl.addWidget(self.feet_btn)
        rl.addWidget(clear_btn)

        # ---- H/S/L 三滑块（DDNet 数值映射，0-255）----
        self._updating = False

        self.color_target = QComboBox()
        self.color_target.addItem("身体", "body")
        self.color_target.addItem("脚", "feet")
        self.color_target.currentIndexChanged.connect(self._on_color_target_changed)

        self.h_slider = QSlider(Qt.Horizontal)
        self.s_slider = QSlider(Qt.Horizontal)
        self.l_slider = QSlider(Qt.Horizontal)
        for sl in (self.h_slider, self.s_slider, self.l_slider):
            sl.setRange(0, 255)
            sl.valueChanged.connect(self._on_hsl_changed)

        self.h_val = QLabel("0")
        self.s_val = QLabel("0")
        self.l_val = QLabel("255")
        self.hex_label = QLabel("#FFFFFF")

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(QLabel("调节:"), 0, 0)
        grid.addWidget(self.color_target, 0, 1, 1, 2)
        grid.addWidget(QLabel("H"), 1, 0)
        grid.addWidget(self.h_slider, 1, 1)
        grid.addWidget(self.h_val, 1, 2)
        grid.addWidget(QLabel("S"), 2, 0)
        grid.addWidget(self.s_slider, 2, 1)
        grid.addWidget(self.s_val, 2, 2)
        grid.addWidget(QLabel("L"), 3, 0)
        grid.addWidget(self.l_slider, 3, 1)
        grid.addWidget(self.l_val, 3, 2)
        grid.addWidget(self.hex_label, 4, 1, 1, 2)
        rl.addLayout(grid)

        self._sync_hsl_from_color()


        self.count_label = QLabel("")
        self.count_label.setObjectName("hint")
        rl.addWidget(self.count_label)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.list)
        split.addWidget(right)
        split.setSizes([520, 380])

        bottom = QHBoxLayout()
        open_btn = QPushButton("📂 打开文件夹")
        copy_btn = QPushButton("📋 复制皮肤路径")
        close_btn = QPushButton("关闭")
        open_btn.clicked.connect(self._open_folder)
        copy_btn.clicked.connect(self._copy_path)
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(open_btn)
        bottom.addWidget(copy_btn)
        bottom.addStretch(1)
        bottom.addWidget(close_btn)

        lay = QVBoxLayout(self)
        lay.addLayout(dir_row)
        lay.addWidget(self.search)
        lay.addWidget(split, 1)
        lay.addLayout(bottom)

        self._initial_name = initial_name or ""
        self._icon_timer = QTimer(self)
        self._icon_timer.setSingleShot(True)
        self._icon_timer.setInterval(30)
        self._icon_timer.timeout.connect(self._render_visible_icons)
        self.list.verticalScrollBar().valueChanged.connect(self._schedule_icon_render)
        self.list.verticalScrollBar().rangeChanged.connect(self._schedule_icon_render)
        self._reload()


        # 设置目录后自动持久化
        self.dir_edit.editingFinished.connect(self._commit_dir)


    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "_icon_timer"):
            self._schedule_icon_render()


    # ---------- 目录 / 列表 ----------
    def _browse(self):
        start = self.dir_edit.text().strip() or skin_loader.default_skin_dir()
        d = QFileDialog.getExistingDirectory(self, "选择皮肤目录", start)
        if d:
            self.dir_edit.setText(os.path.normpath(d))
            self._commit_dir()

    def _commit_dir(self):
        d = self.dir_edit.text().strip()
        if d and os.path.isdir(d):
            if self.on_dir_changed:
                self.on_dir_changed(d)
        self._reload()
    def _reload(self):
        self._dir = skin_loader.resolve_skin_dir(self.dir_edit.text())
        self.dir_edit.setText(self._dir)
        self.list.clear()
        self._pending = []
        skins = skin_loader.list_skins(self._dir)
        self.count_label.setText(f"共 {len(skins)} 个皮肤")

        blank = QPixmap(self.ICON, self.ICON)
        blank.fill(Qt.transparent)
        blank_icon = QIcon(blank)
        item_size = QSize(self.ICON + 24, self.ICON + 44)

        for name, path in skins:
            it = QListWidgetItem(blank_icon, name)   # 透明占位图标，先占住 64×64
            it.setSizeHint(item_size)                # 固定行高，图标不会被裁
            it.setData(Qt.UserRole, path)
            it.setData(Qt.UserRole + 1, False)
            it.setToolTip(path)
            self.list.addItem(it)

        self.preview.set_skin(None)
        self.name_label.setText("—")
        self._schedule_icon_render()
        QTimer.singleShot(0, self._select_initial)


    def _schedule_icon_render(self, *args):
        self._icon_timer.start()

    def _render_visible_icons(self):
        n = self.list.count()
        if n == 0:
            return
        vp = self.list.viewport().rect()
        pad = self.ICON
        area = vp.adjusted(0, -pad, 0, pad)   # 视口上下各多渲染一屏
        for i in range(n):
            it = self.list.item(i)
            if it.data(Qt.UserRole + 1):
                continue
            rect = self.list.visualItemRect(it)
            if not rect.intersects(area):
                continue
            path = it.data(Qt.UserRole)
            pm = tee_render.render_static_pixmap(path, self.ICON)
            it.setIcon(QIcon(pm))
            it.setData(Qt.UserRole + 1, True)
    def _select_initial(self):
        if not self._initial_name:
            return
        target = self._initial_name.strip()
        base = os.path.splitext(os.path.basename(target))[0]
        hit_path = skin_loader.find_skin(self._dir, base)
        want = {target.casefold(), base.casefold()}
        for i in range(self.list.count()):
            it = self.list.item(i)
            path = it.data(Qt.UserRole)
            if (hit_path and path == hit_path) or it.text().casefold() in want:
                self.list.setCurrentItem(it)
                self.list.scrollToItem(it)
                return
        # 没找到
        self.preview.set_missing(f"未找到皮肤：{base}")
        self.name_label.setText(f"未找到皮肤：{base}")



    def _apply_filter(self, text):
        q = (text or "").strip().casefold()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(q) and q not in it.text().casefold())
        self._schedule_icon_render()


    # ---------- 预览 / 颜色 ----------
    def _current_path(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None
    def _refresh_preview(self):
        path = self._current_path()
        if not path:
            self.preview.set_missing("未找到皮肤")
            self.name_label.setText("未找到皮肤")
            return
        self.preview.set_skin(path)
        self.preview.set_colors(self.body_color, self.feet_color)
        self._sync_hsl_from_color()
        self.name_label.setText(os.path.splitext(os.path.basename(path))[0])


    def _pick_color(self, which):
        cur = (self.body_color if which == "body" else self.feet_color) or QColor("#7ec8e3")

        c = QColorDialog.getColor(cur, self, "选择身体颜色" if which == "body" else "选择脚部颜色")
        if not c.isValid():
            return
        if which == "body":
            self.body_color = c
        else:
            self.feet_color = c
        self._sync_color_buttons()
        self._refresh_preview()
        self._sync_hsl_from_color()


    def _clear_colors(self):
        self.body_color = None
        self.feet_color = None
        self._sync_color_buttons()
        self.preview.set_colors(None, None)
        self._refresh_preview()
        self._sync_hsl_from_color()



    def _sync_color_buttons(self):
        self.body_btn.setText(
            f"身体色: {self.body_color.name().upper()}" if self.body_color else "身体色: 默认"
        )
        self.feet_btn.setText(
            f"脚色: {self.feet_color.name().upper()}" if self.feet_color else "脚色: 默认"
        )


    # ---------- H/S/L 滑块 ----------
    def _target_color(self):
        return self.body_color if self.color_target.currentData() == "body" else self.feet_color

    def _set_target_color(self, c):
        if self.color_target.currentData() == "body":
            self.body_color = c
        else:
            self.feet_color = c

    def _sync_hsl_from_color(self):
        hb, sb, lb = skin_loader.color_to_hsl_bytes(self._target_color())
        self._updating = True
        self.h_slider.setValue(hb)
        self.s_slider.setValue(sb)
        self.l_slider.setValue(lb)
        self._updating = False
        self._update_hsl_labels()

    def _update_hsl_labels(self):
        hb = self.h_slider.value()
        sb = self.s_slider.value()
        lb = self.l_slider.value()
        self.h_val.setText(str(hb))
        self.s_val.setText(str(sb))
        self.l_val.setText(str(lb))
        self.hex_label.setText(
            skin_loader.color_from_hsl(hb, sb, lb).name().upper()
        )

    def _on_hsl_changed(self, *_):
        if getattr(self, "_updating", False):
            return
        c = skin_loader.color_from_hsl(
            self.h_slider.value(), self.s_slider.value(), self.l_slider.value()
        )
        self._set_target_color(c)
        self._sync_color_buttons()
        self._update_hsl_labels()
        self.preview.set_colors(self.body_color, self.feet_color)

    def _on_color_target_changed(self, *_):
        self._sync_hsl_from_color()



    # ---------- 杂项 ----------
    def _open_folder(self):
        if self._dir and os.path.isdir(self._dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._dir))

    def _copy_path(self):
        path = self._current_path()
        if path:
            QApplication.clipboard().setText(path)
