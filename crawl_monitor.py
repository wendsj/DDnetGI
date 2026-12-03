# crawl_monitor.py
import time

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QTabWidget,
)

TASK_LABEL = {"meta": "元数据", "thumb": "缩略图"}
PRIO_LABEL = {0: "可见", 1: "近处", 2: "批量"}


class CrawlMonitorDialog(QDialog):
    def __init__(self, crawler, parent=None):
        super().__init__(parent)
        self.crawler = crawler
        self.setWindowTitle("DDnetGI 爬取队列")
        self.resize(780, 560)

        self.count_label = QLabel("队列 0 个任务")
        self.pause_btn = QPushButton("⏸ 暂停爬取")
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.clear_btn = QPushButton("🧹 清空完成记录")
        self.clear_btn.clicked.connect(self._clear_done)

        top = QHBoxLayout()
        top.addWidget(self.count_label, 1)
        top.addWidget(self.pause_btn)
        top.addWidget(self.clear_btn)

        self.queue_tree = QTreeWidget()
        self.queue_tree.setHeaderLabels(["顺序", "类型", "地图", "优先级"])
        self.queue_tree.setColumnWidth(0, 60)
        self.queue_tree.setColumnWidth(1, 80)
        self.queue_tree.setColumnWidth(2, 480)
        self.queue_tree.setRootIsDecorated(False)
        self.queue_tree.setUniformRowHeights(True)

        self.done_tree = QTreeWidget()
        self.done_tree.setHeaderLabels(["#", "类型", "地图", "完成时间"])
        self.done_tree.setColumnWidth(0, 60)
        self.done_tree.setColumnWidth(1, 80)
        self.done_tree.setColumnWidth(2, 480)
        self.done_tree.setRootIsDecorated(False)
        self.done_tree.setUniformRowHeights(True)

        tabs = QTabWidget()
        tabs.addTab(self.queue_tree, "⏳ 等待中")
        tabs.addTab(self.done_tree, "✅ 已爬取")

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(tabs, 1)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()

        self._sync_pause_btn()
        self._refresh()

    def _sync_pause_btn(self):
        try:
            paused = self.crawler.is_paused()
        except Exception:
            paused = False
        self.pause_btn.setText("▶ 继续爬取" if paused else "⏸ 暂停爬取")

    def _toggle_pause(self):
        try:
            if self.crawler.is_paused():
                self.crawler.resume()
            else:
                self.crawler.pause()
        except Exception:
            pass
        self._sync_pause_btn()
        self._refresh()

    def _clear_done(self):
        try:
            with self.crawler._lock:
                self.crawler._done.clear()
        except Exception:
            pass
        self._refresh()

    def _refresh(self):
        if not self.isVisible():
            return
        try:
            rows = self.crawler.snapshot()
            done = self.crawler.snapshot_done()
            paused = self.crawler.is_paused()
        except Exception:
            rows, done, paused = [], [], False

        self.count_label.setText(
            f"队列 {len(rows)} 个任务" + ("（已暂停）" if paused else "")
        )

        self.queue_tree.setUpdatesEnabled(False)
        self.queue_tree.clear()
        for i, (prio, task, name) in enumerate(rows, 1):
            QTreeWidgetItem(
                self.queue_tree,
                [
                    str(i),
                    TASK_LABEL.get(task, task),
                    name,
                    PRIO_LABEL.get(prio, str(prio)),
                ],
            )
        self.queue_tree.setUpdatesEnabled(True)

        self.done_tree.setUpdatesEnabled(False)
        self.done_tree.clear()
        for i, (task, name, ts) in enumerate(reversed(done[-300:]), 1):
            QTreeWidgetItem(
                self.done_tree,
                [
                    str(i),
                    TASK_LABEL.get(task, task),
                    name,
                    time.strftime("%H:%M:%S", time.localtime(ts)),
                ],
            )
        self.done_tree.setUpdatesEnabled(True)

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)
