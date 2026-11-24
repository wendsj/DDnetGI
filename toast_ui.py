# toast_ui.py
from PyQt5.QtCore import Qt, QTimer, QPoint, QObject, pyqtSignal
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication


class ToastCard(QWidget):
    def __init__(self, title, message, seconds, scale=100, on_close=None):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        f = max(0.3, min(5.0, int(scale) / 100.0))  # 0.3 ~ 5.0 倍

        # 宽度不超过屏幕的 90%，防止 500% 时跑到屏幕外
        try:
            max_w = int(QApplication.primaryScreen().availableGeometry().width() * 0.9)
        except Exception:
            max_w = 1600
        width = min(int(330 * f), max_w)
        self.setFixedWidth(width)

        # 字号单独限制，避免 500% 时文字大得离谱
        fs = max(0.3, min(3.0, width / 330.0))

        self.setStyleSheet(
            "background:#2b2b2b; border:1px solid #444; border-radius:6px;"
        )

        lay = QVBoxLayout(self)
        pad_x, pad_y = int(14 * fs), int(10 * fs)
        lay.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        lay.setSpacing(max(2, int(4 * fs)))

        t = QLabel(title)
        t.setWordWrap(True)
        t.setStyleSheet(
            f"color:#ffffff; font-weight:bold; font-size:{max(8, int(12 * fs))}px;"
        )
        m = QLabel(message)
        m.setWordWrap(True)
        m.setStyleSheet(f"color:#cccccc; font-size:{max(7, int(11 * fs))}px;")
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
        self.cards = []
        self.set_scale(scale)
        self._request.connect(self._on_request)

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
            return  # 0% = 关闭应用内弹窗
        card = ToastCard(title, message, seconds, self.scale, self._remove)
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
