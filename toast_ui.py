# toast_ui.py
from PyQt5.QtCore import Qt, QTimer, QPoint, QObject, pyqtSignal
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication

DEFAULT_CARD = {
    "bg": "#2b2b2b",
    "border": "#444444",
    "title": "#ffffff",
    "msg": "#cccccc",
    "accent": "#4c9aff",
}


class ToastCard(QWidget):
    def __init__(self, title, message, seconds, scale=100, on_close=None, colors=None):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_StyledBackground, True)

        f = max(0.3, min(5.0, int(scale) / 100.0))

        try:
            max_w = int(QApplication.primaryScreen().availableGeometry().width() * 0.9)
        except Exception:
            max_w = 1600
        width = min(int(330 * f), max_w)
        self.setFixedWidth(width)

        fs = max(0.3, min(3.0, width / 330.0))

        cols = dict(DEFAULT_CARD)
        if colors:
            cols.update(
                bg=colors.get("panel2") or colors.get("panel") or cols["bg"],
                border=colors.get("border") or cols["border"],
                title=colors.get("text") or cols["title"],
                msg=colors.get("subtext") or cols["msg"],
                accent=colors.get("accent") or cols["accent"],
            )

        self.setStyleSheet(
            f"background:{cols['bg']};"
            f" border:1px solid {cols['border']};"
            f" border-left:4px solid {cols['accent']};"
            " border-radius:8px;"
        )

        lay = QVBoxLayout(self)
        pad_x, pad_y = int(14 * fs), int(10 * fs)
        lay.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        lay.setSpacing(max(2, int(4 * fs)))

        t = QLabel(title)
        t.setWordWrap(True)
        t.setStyleSheet(
            f"color:{cols['title']}; background:transparent;"
            f" font-weight:bold; font-size:{max(8, int(12 * fs))}px;"
        )
        m = QLabel(message)
        m.setWordWrap(True)
        m.setStyleSheet(
            f"color:{cols['msg']}; background:transparent;"
            f" font-size:{max(7, int(11 * fs))}px;"
        )
        lay.addWidget(t)
        lay.addWidget(m)

        self.adjustSize()
        self._on_close = on_close
        if seconds and int(seconds) > 0:
            QTimer.singleShot(int(seconds) * 1000, self.close)

    def closeEvent(self, event):
        if self._on_close:
            self._on_close(self)
        super().closeEvent(event)

    def mousePressEvent(self, event):
        self.close()


class ToastManager(QObject):
    """屏幕右上角堆叠弹窗。线程安全；scale=0 时不显示应用内弹窗。"""

    _request = pyqtSignal(str, str, int)

    def __init__(self, max_toasts=5, scale=100, parent=None):
        super().__init__(parent)
        self.max_toasts = max(1, int(max_toasts))
        self.scale = 100
        self.colors = {}
        self.cards = []
        self.set_scale(scale)
        self._request.connect(self._on_request)

    def set_colors(self, colors=None):
        """跟随主题：传 theme.colors(tid) 即可"""
        self.colors = dict(colors or {})

    def set_scale(self, pct):
        try:
            self.scale = max(0, min(500, int(pct)))
        except (TypeError, ValueError):
            self.scale = 100

    def show(self, title, message, seconds=10):
        """任意线程都可调用"""
        self._request.emit(str(title), str(message), int(seconds or 0))

    def show_now(self, title, message, seconds=10):
        """仅限主线程调用：立即创建卡片并返回（用于拖动预览）"""
        if self.scale <= 0:
            return None
        self._on_request(str(title), str(message), int(seconds or 0))
        return self.cards[-1] if self.cards else None

    def _on_request(self, title, message, seconds):
        if self.scale <= 0:
            return
        card = ToastCard(
            title, message, seconds, self.scale, self._remove, colors=self.colors
        )
        self.cards.append(card)
        while len(self.cards) > self.max_toasts:
            old = self.cards.pop(0)
            try:
                old.close()
            except Exception:
                pass
        self._reposition()
        card.show()

    def _remove(self, card):
        if card in self.cards:
            self.cards.remove(card)
        self._reposition()

    def _reposition(self):
        try:
            geo = QApplication.primaryScreen().availableGeometry()
        except Exception:
            return
        w = max((c.width() for c in self.cards), default=330)
        x = max(geo.left() + 10, geo.right() - w - 20)
        y = geo.top() + 20
        for card in reversed(self.cards):
            card.adjustSize()
            card.move(QPoint(x, y))
            y += card.height() + 8
