# main.py
import sys
import os
import json
import re
import socket
import time
import requests
from datetime import datetime
from urllib.parse import urlparse, quote
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QTextEdit,
    QLabel,
    QStatusBar,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QComboBox,
    QMenu,
    QTabWidget,
    QDialog,
    QInputDialog,
    QSystemTrayIcon,
    QCheckBox,
    QGroupBox,
)




import shutil
from PyQt5.QtCore import QThread, pyqtSignal, QTimer, Qt, QUrl, QSize, QEvent, QPoint,QByteArray


from app_settings import load_settings, save_settings, SettingsDialog
from notifier import ToastNotifier
import theme

from PyQt5.QtGui import (
    QColor,
    QBrush,
    QFont,
    QFontDatabase,
    QDesktopServices,
    QPixmap,
    QIcon,
    QMovie,
    QPainter,
    QFontMetrics,
    QPalette,
    QTextCursor,
    QTextCharFormat
)



from thumb_loader import thumb_path, unescape_map_name

from ui_delegates import TwoLineDelegate  # 新增

from toast_ui import ToastManager

import skin_loader
import tee_render

from skin_dialog import SkinBrowserDialog
from crawl_monitor import CrawlMonitorDialog


from map_meta import (
    map_meta_memory,
    load_map_meta_cache,
)

from map_crawler import MapCrawler, PRIO_VISIBLE, PRIO_NEAR, PRIO_BULK

MASTER_URLS = [
    "https://master1.ddnet.org/ddnet/15/servers.json",
    "https://master2.ddnet.org/ddnet/15/servers.json",
    "https://master3.ddnet.org/ddnet/15/servers.json",
]
PLAYER_URL_TEMPLATE = "https://ddnet.org/players/?json2={}"
REFRESH_INTERVAL_MS = 10_000  # 默认值，实际以 res/settings.json 为准
DDNET_DEFAULT_PORT = 8303
MAP_WEB_BASE = "https://teeworlds.cn/ddnet/maps#name="

ONLINE_COLOR = QColor("#2ecc71")
OFFLINE_COLOR = QColor("#e74c3c")
FAV_PLAYER_COLOR = QColor("#f39c12")
# ---------- 类型中文提示 ----------
TYPE_NAMES_ZH = {
    "Novice": "简单",
    "Moderate": "中阶",
    "Brutal": "高阶",
    "Insane": "疯狂",
    "Dummy": "分身",
    "DDmaX.Easy": "古典-简单",
    "DDmaX.Next": "古典-中阶",
    "DDmaX.Pro": "古典-高阶",
    "DDmaX.Nut": "古典-疯狂",
    "Oldschool": "传统",
    "Solo": "单人",
    "Race": "竞速",
    "Fun": "娱乐",
    "Event": "活动",
}


TYPE_DESCRIPTIONS = {
    "Novice": "The simplest maps, suitable for new players.",
    "Moderate": "Medium-difficulty maps for players with some experience.",
    "Brutal": "Challenging maps for advanced players.",
    "Insane": "Extremely difficult maps for expert players.",
    "Dummy": "Your dummy (second tee) is deep-frozen; the goal is to bring it to the finish.",
    "DDmaX.Easy": "Entry-level DDmaX maps; relatively simple old maps for players new to DDmaX.",
    "DDmaX.Next": "Lower-intermediate DDmaX maps; the name follows the original DDracemaX mod. Difficulty between Easy and Pro.",
    "DDmaX.Pro": "Advanced DDmaX maps; drag techniques and skill requirements are notably higher, aimed at experienced veteran players.",
    "DDmaX.Nut": 'The hardest DDmaX tier; "Nut" comes from "nuts". These maps are usually extremely hard and many must be completed solo.',
    "Oldschool": "Maps that existed before DDNet but are not DDmaX; nostalgic for veteran players.",
    "Solo": "Single-player maps; no interaction with other players except chat.",
    "Race": "Race maps made of hookable and unhookable tiles, focused on grenade launcher movement.",
    "Fun": "For-fun maps (no points).",
}


TYPE_DESCRIPTIONS_ZH = {
    "Novice": "适合新手玩家游玩的最简单地图。",
    "Moderate": "适合有一定水平玩家游玩的中等难度地图。",
    "Brutal": "适合进阶玩家游玩的具有挑战性地图。",
    "Insane": "适合专家级玩家游玩的极难地图。",
    "Dummy": "玩家分身会进入深度冻结状态，地图目标是将分身带到终点。",
    "DDmaX.Easy": "DDmaX 系列中的入门级难度。收录的老图相对简单，适合刚接触 DDmaX 玩法的玩家。",
    "DDmaX.Next": "DDmaX 系列中的初级进阶难度，名称沿用 DDracemaX 模组当年的叫法。难度介于 Easy 与 Pro 之间。",
    "DDmaX.Pro": "DDmaX 系列中的高级难度。地图的拖动操作和技巧要求明显提高，面向有扎实基础的老玩家。",
    "DDmaX.Nut": "DDmaX 系列中的最高难度，“Nut”取自“nuts”，意为疯狂、变态。"
    "该等级的图通常极其困难，且不少必须单人完成，无法组队通关。",
    "Oldschool": "在 DDNet 之前便存在但非 DDmaX 类地图，为老玩家带来怀旧情怀。",
    "Solo": "单人游玩的地图，除聊天外不能与其他玩家进行交互。",
    "Race": "竞速模式地图，基本由可钩墙体和禁钩墙体组成并以操作榴弹枪为主。",
    "Fun": "娱乐性质的地图（没有分数）。",
}


def map_tooltip(map_name, meta=None):
    if not meta:
        return map_name
    diff = meta.get("difficulty")
    stars = (
        "★" * diff + "☆" * (5 - diff) if isinstance(diff, int) and diff >= 0 else "?"
    )
    return "\n".join(
        [
            map_name,
            f"类型: {type_label(meta.get('type'))}",
            f"难度: {stars}",
            f"分数: {meta.get('points', '?')}",
            "",
            TYPE_DESCRIPTIONS_ZH.get(meta.get("type"), ""),
        ]
    ).strip()


def type_label(t):
    """显示用：Novice（新手）"""
    if not t:
        return "?"
    zh = TYPE_NAMES_ZH.get(t)
    return f"{t}（{zh}）" if zh else str(t)


def type_tooltip(t):
    """悬停提示：中文说明为主，英文原文附在最后"""
    if not t:
        return ""
    zh_name = TYPE_NAMES_ZH.get(t, "")
    zh_desc = TYPE_DESCRIPTIONS_ZH.get(t, "")
    en_desc = TYPE_DESCRIPTIONS.get(t, "")
    head = f"{t} — {zh_name}" if zh_name else str(t)
    parts = [head]
    if zh_desc:
        parts.append(zh_desc)
    if en_desc:
        parts.append(f"English: {en_desc}")
    return "\n".join(parts)


# ---------- 收藏文件位置 ----------
def _get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


RES_DIR = os.path.join(_get_app_dir(), "res")
try:
    os.makedirs(RES_DIR, exist_ok=True)
except Exception:
    pass

LOADING_GIF = os.path.join(RES_DIR, "loading.gif")


def _get_fav_file():
    """收藏文件：res/favorites.json；旧位置有文件会自动迁移一次"""
    target = os.path.join(RES_DIR, "favorites.json")
    try:
        os.makedirs(RES_DIR, exist_ok=True)
        test = os.path.join(RES_DIR, ".write_test")
        with open(test, "w") as f:
            f.write("ok")
        os.remove(test)

        # 迁移：旧位置 → res/
        if not os.path.exists(target):
            legacy = [
                os.path.join(_get_app_dir(), "favorites.json"),
                os.path.join(
                    os.path.expanduser("~"), ".ddnet_monitor", "favorites.json"
                ),
            ]
            for old in legacy:
                if os.path.exists(old):
                    shutil.copy2(old, target)
                    break
        return target
    except Exception:
        user_dir = os.path.join(os.path.expanduser("~"), ".ddnet_monitor")
        os.makedirs(user_dir, exist_ok=True)
        return os.path.join(user_dir, "favorites.json")


FAV_FILE = _get_fav_file()
SETTINGS_FILE = os.path.join(os.path.dirname(FAV_FILE), "settings.json")


def _load_favorites():
    if os.path.exists(FAV_FILE):
        try:
            with open(FAV_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return (
                set(data.get("players", [])),
                {unescape_map_name(m) for m in data.get("maps", [])},
            )
        except Exception:
            pass
    return set(), set()


def _save_favorites(players, maps):
    try:
        with open(FAV_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {"players": sorted(players), "maps": sorted(maps)},
                f,
                ensure_ascii=False,
                indent=2,
            )
    except Exception:
        pass


# ---------- 后台线程 ----------
class FetchWorker(QThread):
    data_ready = pyqtSignal(dict, dict, float)
    error_occurred = pyqtSignal(str)

    def __init__(self, player_name):
        super().__init__()
        self.player_name = player_name

    def run(self):
        try:
            t0 = time.perf_counter()
            servers = self._fetch_servers()
            player = self._fetch_player(self.player_name)
            elapsed = time.perf_counter() - t0
            self.data_ready.emit(servers, player, elapsed)
        except Exception as e:
            self.error_occurred.emit(f"请求失败: {e}")

    @staticmethod
    def _fetch_servers():
        last_err = None
        for url in MASTER_URLS:
            try:
                resp = requests.get(url, timeout=15)
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                last_err = e
        raise last_err

    @staticmethod
    def _fetch_player(name):
        url = PLAYER_URL_TEMPLATE.format(quote(name, safe=""))
        resp = requests.get(url, timeout=10)
        if resp.status_code == 404:
            return {}
        resp.raise_for_status()
        return resp.json()


class PlayerFetchWorker(QThread):
    data_ready = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, player_name):
        super().__init__()
        self.player_name = player_name

    def run(self):
        try:
            url = PLAYER_URL_TEMPLATE.format(quote(self.player_name, safe=""))
            resp = requests.get(url, timeout=10)
            if resp.status_code == 404:
                self.error_occurred.emit(f"玩家 {self.player_name} 不存在")
                return
            resp.raise_for_status()
            data = resp.json()
            if not data or not data.get("player"):
                self.error_occurred.emit(f"玩家 {self.player_name} 没有数据")
                return
            self.data_ready.emit(data)
        except Exception as e:
            self.error_occurred.emit(f"请求失败: {e}")


class PingWorker(QThread):
    ping_result = pyqtSignal(str, float)
    progress = pyqtSignal(int, int)
    finished_all = pyqtSignal()

    def __init__(self, addresses, timeout=1.2, workers=40):
        super().__init__()
        self.addresses = addresses
        self.timeout = timeout
        self.workers = workers
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        ex = ThreadPoolExecutor(max_workers=self.workers)
        try:
            futures = {ex.submit(self._tcp_ping, a): a for a in self.addresses}
            done = 0
            total = len(self.addresses)
            for fut in as_completed(futures):
                if self._cancel:
                    break
                addr = futures[fut]
                try:
                    ms = fut.result()
                except Exception:
                    ms = -1.0
                self.ping_result.emit(addr, ms)
                done += 1
                if done % 5 == 0 or done == total:
                    self.progress.emit(done, total)
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
            self.finished_all.emit()

    def _tcp_ping(self, address):
        host, port = self._parse_address(address)
        if not host:
            return -1.0
        try:
            info = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
            if not info:
                return -1.0
            family, socktype, proto, _, sockaddr = info[0]
            start = time.perf_counter()
            with socket.socket(family, socktype, proto) as s:
                s.settimeout(self.timeout)
                s.connect(sockaddr)
            return (time.perf_counter() - start) * 1000.0
        except Exception:
            return -1.0

    @staticmethod
    def _parse_address(address):
        addr = address
        if "://" in addr:
            addr = urlparse(addr).netloc or addr.split("://", 1)[-1]
        if ":" in addr:
            host, port_str = addr.rsplit(":", 1)
            try:
                port = int(port_str.split("/")[0])
            except ValueError:
                port = DDNET_DEFAULT_PORT
            return host, port
        return addr, DDNET_DEFAULT_PORT


# ---------- 服务器徽章 / 未用字段 ----------
COMMUNITY_SHORT = {
    "ddnet": "DDNet",
    "kog": "KoG",
    "teefusion": "TF",
    "axiom": "Axiom",
    "ntcn": "NTCN",
    "unique": "Unique",
    "blockworlds": "BW",
    "nobyfng": "FNG",
}


def _region_flag(loc):
    if not loc or ":" not in str(loc):
        return ""
    code = str(loc).split(":")[-1].strip().lower()
    if len(code) != 2 or not code.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(c) - ord("a")) for c in code)


def server_badges(srv):
    info = srv.get("info", srv) or {}
    parts = []
    flag = _region_flag(srv.get("location"))
    if flag:
        parts.append(flag)
    comm = (srv.get("community") or "").strip()
    if comm:
        parts.append(f"[{COMMUNITY_SHORT.get(comm, comm)}]")
    if info.get("passworded"):
        parts.append("🔒")
    if any("tw-0.7" in str(a) for a in (srv.get("addresses") or [])):
        parts.append("0.7")
    if "tutorial" in (info.get("flags") or []):
        parts.append("🎓")
    return " ".join(parts)


# ---------- 主窗口 ----------
class DDNetMonitor(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings or load_settings(SETTINGS_FILE)
        self.main_player = (self.settings.get("player") or "").strip()
        # 主题尽早应用，避免首帧闪白
        theme.apply_theme(QApplication.instance(), self.settings.get("theme"))

        # ---- 上线推送 ----
        self._notified_online = set()
        self._offline_streak = {}  # name -> 连续几次没看到

        self.tray = QSystemTrayIcon(self)
        icon_path = os.path.join(os.path.dirname(SETTINGS_FILE), "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()
        if icon.isNull():
            pm = QPixmap(32, 32)
            pm.fill(QColor("#2ecc71"))
            icon = QIcon(pm)
        self.tray.setIcon(icon)
        self.tray.setToolTip("DDnetGI（右键菜单）")
        self.tray.show()

        # ---- 托盘右键菜单 ----
        tray_menu = QMenu(self)
        act = tray_menu.addAction("显示主窗口")
        act.triggered.connect(self._show_main_window)
        act = tray_menu.addAction("设置")
        act.triggered.connect(self._open_settings_from_tray)
        act = tray_menu.addAction("测试通知")
        act.triggered.connect(self._test_notification)
        tray_menu.addSeparator()
        act = tray_menu.addAction("退出")
        act.triggered.connect(self._quit_app)

        self.tray_menu = tray_menu
        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(self._on_tray_activated)

        self.toast_ui = ToastManager(
            max_toasts=5,
            scale=int(self.settings.get("toast_scale", 100)),
        )
        self.toast_ui.set_colors(theme.colors(self.settings.get("theme")))

        self.notifier = ToastNotifier(
            max_toasts=5,
            tray=self.tray,
            log_path=None,  # 关闭 notify.log 生成
            ui_func=self.toast_ui.show,
            show_in_app=True,
        )
        self.notifier.log("app started")

        self.setWindowTitle("DDnetGI")
        _ico = os.path.join(RES_DIR, "icon_1.ico")
        if os.path.exists(_ico):
            self.setWindowIcon(QIcon(_ico))
        self.resize(2000, 1000)
        self._frame_count = 0
        self._settings_dlg = None
        QApplication.instance().installEventFilter(self)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("准备就绪")
        self.status_bar.addWidget(self.status_label)

        self.total_players_label = QLabel("👥 0 台 / 在线 0 人")
        self.total_players_label.setObjectName("hint")
        self.status_bar.addPermanentWidget(self.total_players_label)

        self.crawler_status_label = QLabel("")
        self.crawler_status_label.setObjectName("hint")
        self.crawler_status_label.setCursor(Qt.PointingHandCursor)
        self.crawler_status_label.setToolTip("点击查看爬取队列 / 已爬取记录")
        self.status_bar.addPermanentWidget(self.crawler_status_label)

        # ---- 数据 / 状态 ----
        self.servers_data = {}
        self.player_data = {}
        self.current_player = self.main_player
        self.server_ping = {}
        self._item_map = {}
        self._expanded_keys = set()
        self._selected_key = None
        self._sort_mode = "players"
        self._sort_desc = True
        self._ping_running = False
        self._last_shown_count = 0

        # 收藏
        self.fav_players, self.fav_maps = _load_favorites()
        self._online_players = {}
        self._map_servers = {}

        # 搜索
        self._search_keyword = ""
        self._search_matches = []
        self._search_index = -1
        self._search_tree_version = -1
        self._tree_version = 0

        # ---- 缩略图可见区懒加载（必须早于 right_tabs / 树创建）----
        self._thumb_requested = set()  # 已入队过的地图名
        self._broken_thumbs = set()  # 下载失败，显示“无图”
        self._visible_pending = []  # 视口内仍缺图的 (tree, item, col)
        self._loading_movie = None
        self._loading_pix = None
        self._loading_icon = QIcon()
        self._broken_icon = QIcon()

        self._pending_scan = QTimer(self)
        self._pending_scan.setSingleShot(True)
        self._pending_scan.setInterval(80)
        self._pending_scan.timeout.connect(self._apply_visible_icons)

        self._loading_timer = QTimer(self)
        self._loading_timer.setInterval(120)
        self._loading_timer.timeout.connect(self._tick_loading)
        self._loading_timer.start()

        self._init_loading_asset()

        # 名称过滤防抖
        self._name_filter_timer = QTimer(self)
        self._name_filter_timer.setSingleShot(True)
        self._name_filter_timer.setInterval(250)
        self._name_filter_timer.timeout.connect(self._apply_name_filter)

        # ---- 工具栏 ----
        toolbar = QWidget()
        toolbar.setObjectName("toolbar")
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(6, 6, 6, 6)

        tl.addWidget(QLabel("搜索:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("玩家/地图/IP 关键词")
        self.search_edit.setMinimumWidth(150)
        self.search_edit.returnPressed.connect(self._on_search)
        tl.addWidget(self.search_edit)

        self.search_btn = QPushButton("搜索")
        self.search_btn.clicked.connect(self._on_search)
        tl.addWidget(self.search_btn)

        self.search_next_btn = QPushButton("下一个 ▶")
        self.search_next_btn.clicked.connect(self._on_search_next)
        tl.addWidget(self.search_next_btn)

        tl.addWidget(QLabel("名称过滤:"))
        self.name_filter_edit = QLineEdit()
        self.name_filter_edit.setPlaceholderText("服务器名（中/英文）")
        self.name_filter_edit.setMinimumWidth(170)
        self.name_filter_edit.setClearButtonEnabled(True)
        self.name_filter_edit.textChanged.connect(self._on_name_filter_text_changed)
        tl.addWidget(self.name_filter_edit)

        tl.addWidget(QLabel("类型:"))
        self.type_filter_combo = QComboBox()
        self.type_filter_combo.addItem("全部类型")
        self.type_filter_combo.setMinimumWidth(170)
        self.type_filter_combo.currentIndexChanged.connect(self._on_type_filter_changed)
        tl.addWidget(self.type_filter_combo)
        tl.addWidget(QLabel("社区:"))
        self.community_combo = QComboBox()
        self.community_combo.addItem("全部社区", "")
        self.community_combo.setMinimumWidth(120)
        self.community_combo.currentIndexChanged.connect(
            self._on_community_filter_changed
        )
        tl.addWidget(self.community_combo)

        tl.addWidget(QLabel("排序:"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(
            [
                "按在线人数",
                "按延迟",
                "按最大容量",
                "按服务器名称",
                "按地图名称",
                "按地图完成",
            ]
        )

        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        tl.addWidget(self.sort_combo)

        self.sort_order_btn = QPushButton("↓ 降序")
        self.sort_order_btn.clicked.connect(self._toggle_sort_order)
        tl.addWidget(self.sort_order_btn)

        self.skin_btn = QPushButton("🎨 皮肤")
        self.skin_btn.clicked.connect(lambda: self._open_skin_browser())
        tl.addWidget(self.skin_btn)

        tl.addStretch(1)
        self.settings_btn = QPushButton("⚙ 设置")
        self.settings_btn.clicked.connect(self._open_settings)
        self.settings_btn.setObjectName("accentBtn")
        self.settings_btn.setToolTip("所有设置与测试功能都在这里")
        tl.addWidget(self.settings_btn)

        # ---- 三栏 ----
        self.main_splitter = QSplitter(Qt.Horizontal)
        main_splitter = self.main_splitter

        # ---- 左：服务器 / 玩家树 ----
        self.tree = QTreeWidget()  # ① 创建
        self.tree.setHeaderLabels(
            ["服务器 / 玩家", "地图 / Team", "人数 / 战队", "状态", "地址", "延迟"]
        )
        self.tree.setColumnWidth(0, 220)
        self.tree.setColumnWidth(1, 360)
        self.tree.setColumnWidth(2, 90)
        self.tree.setColumnWidth(3, 60)
        self.tree.setColumnWidth(4, 220)
        self.tree.setColumnWidth(5, 70)

        self.tree.setIconSize(QSize(80, 60))  # ② 原有
        self.tree.setUniformRowHeights(True)  # ③ 新增
        self.tree.setWordWrap(True)  # ③ 新增
        self.tree.setItemDelegate(
            TwoLineDelegate(
                self.tree,
                max_lines=2,
                min_height=60,
                elide_modes={1: Qt.ElideLeft},  # 地图列：省略前面，保留类型/分数
            )
        )

        self.tree.itemSelectionChanged.connect(self._on_selection_changed)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_tree_context_menu)
        self.tree.itemDoubleClicked.connect(self._on_tree_double_clicked)
        main_splitter.addWidget(self.tree)

        # ---- 中：详情 ----
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setFont(QFont("Consolas", 10))
        main_splitter.addWidget(self.detail)
        self.detail.setVisible(bool(self.settings.get("show_detail", True)))

        # ---- 右侧面板容器 + 标题行 ----
        player_panel = QWidget()
        pl = QVBoxLayout(player_panel)
        pl.setContentsMargins(0, 0, 0, 0)

        title_row = QWidget()
        title_row.setObjectName("titleRow")
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(4, 4, 4, 4)

        self.player_title = QLabel(f"👤 {self.main_player or '未设置玩家'} — 完整档案")
        self.player_title.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.player_title.setObjectName("panelTitle")
        title_layout.addWidget(self.player_title, 1)

        self.restore_btn = QPushButton(f"↩ 恢复 {self.main_player or '主玩家'}")
        self.restore_btn.clicked.connect(lambda: self._switch_player(self.main_player))
        self.restore_btn.setVisible(False)
        title_layout.addWidget(self.restore_btn)

        pl.addWidget(title_row)

        self.right_tabs = QTabWidget()
        self.right_tabs.currentChanged.connect(self._on_right_tab_changed)

        # ---- 档案树（带搜索 / 排序工具条）----
        self.player_tree = QTreeWidget()  # ① 创建（不能删）
        self.player_tree.setHeaderLabels(
            ["名称 / 类别", "排名", "分数 / 最大总分", "已完成地图"]
        )
        self.player_tree.setColumnWidth(0, 260)
        self.player_tree.setColumnWidth(1, 110)
        self.player_tree.setColumnWidth(2, 150)
        self.player_tree.setColumnWidth(3, 130)
        self.player_tree.setFont(QFont("Consolas", 9))
        self.player_tree.setIconSize(QSize(72, 48))
        self.player_tree.setUniformRowHeights(True)
        self.player_tree.setWordWrap(True)
        self.player_tree.setItemDelegate(
            TwoLineDelegate(
                self.player_tree,
                max_lines=2,
                min_height=48,
                elide_modes={0: Qt.ElideLeft},
            )
        )
        self.player_tree.itemExpanded.connect(self._on_player_tree_expanded)
        self.player_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.player_tree.customContextMenuRequested.connect(
            self._on_player_tree_context_menu
        )

        ptree_bar = QWidget()
        pbl = QHBoxLayout(ptree_bar)
        pbl.setContentsMargins(4, 2, 4, 2)
        pbl.setSpacing(6)

        pbl.addWidget(QLabel("搜索:"))
        self.ptree_search = QLineEdit()
        self.ptree_search.setPlaceholderText("地图 / 类别 / 数值")
        self.ptree_search.setClearButtonEnabled(True)
        self.ptree_search.setMinimumWidth(150)
        self.ptree_search.textChanged.connect(self._ptree_search_reset)
        self.ptree_search.returnPressed.connect(self._ptree_search_next)
        pbl.addWidget(self.ptree_search)

        ptree_search_btn = QPushButton("搜索")
        ptree_search_btn.clicked.connect(self._ptree_search_next)
        pbl.addWidget(ptree_search_btn)

        ptree_next_btn = QPushButton("下一个 ▶")
        ptree_next_btn.clicked.connect(self._ptree_search_next)
        pbl.addWidget(ptree_next_btn)

        pbl.addStretch(1)
        pbl.addWidget(QLabel("排序:"))
        self.ptree_sort_combo = QComboBox()
        for _label, _key in (
            ("默认顺序", "default"),
            ("按排名", "rank"),
            ("按分数", "points"),
            ("按名称", "name"),
            ("按完成次数", "finishes"),
        ):
            self.ptree_sort_combo.addItem(_label, _key)
        self.ptree_sort_combo.currentIndexChanged.connect(self._on_ptree_sort_changed)
        pbl.addWidget(self.ptree_sort_combo)

        ptree_page = QWidget()
        pvl = QVBoxLayout(ptree_page)
        pvl.setContentsMargins(0, 0, 0, 0)
        pvl.setSpacing(0)
        pvl.addWidget(ptree_bar)
        pvl.addWidget(self.player_tree, 1)

        self._ptree_search_hits = []
        self._ptree_search_idx = -1
        self._ptree_search_keyword = ""

        self.right_tabs.addTab(ptree_page, "📊 档案")

        # Tab 1：收藏玩家
        self.fav_players_tree = QTreeWidget()
        self.fav_players_tree.setHeaderLabels(["玩家", "在线状态", "", ""])
        self.fav_players_tree.setColumnWidth(0, 200)
        self.fav_players_tree.setColumnWidth(1, 140)
        self.fav_players_tree.setFont(QFont("Consolas", 9))
        self.fav_players_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.fav_players_tree.customContextMenuRequested.connect(
            self._on_fav_players_context_menu
        )
        self.fav_players_tree.itemDoubleClicked.connect(
            lambda it, col: self._goto_player_in_tree(it.data(0, Qt.UserRole) or "")
        )
        self.right_tabs.addTab(self.fav_players_tree, "⭐ 收藏玩家")

        # Tab 2：收藏地图
        self.fav_maps_tree = QTreeWidget()
        self.fav_maps_tree.setHeaderLabels(["地图", "运行状态", "", ""])
        self.fav_maps_tree.setColumnWidth(0, 220)
        self.fav_maps_tree.setColumnWidth(1, 140)
        self.fav_maps_tree.setFont(QFont("Consolas", 9))
        self.fav_maps_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.fav_maps_tree.customContextMenuRequested.connect(
            self._on_fav_maps_context_menu
        )
        self.fav_maps_tree.itemDoubleClicked.connect(
            lambda it, col: self._goto_map_in_tree(it.data(0, Qt.UserRole) or "")
        )
        self.right_tabs.addTab(self.fav_maps_tree, "🗺 收藏地图")

        pl.addWidget(self.right_tabs)
        main_splitter.addWidget(player_panel)

        main_splitter.setSizes([700, 280, 780])

        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)

        # ---- 顶部中间：帧率 ----
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        tbl = QHBoxLayout(top_bar)
        tbl.setContentsMargins(0, 2, 0, 0)
        tbl.addStretch(1)
        self.fps_label = QLabel("FPS: --")
        self.fps_label.setObjectName("hint")
        tbl.addWidget(self.fps_label)
        tbl.addStretch(1)
        cl.addWidget(top_bar)

        cl.addWidget(toolbar)
        cl.addWidget(main_splitter, 1)
        self.setCentralWidget(central)

        self._update_title()

        # ---- 地图缩略图 / 元数据状态 ----
        load_map_meta_cache()
        self._thumb_cache = {}  # map_name -> QPixmap
        self._thumb_icons = {}  # map_name -> QIcon（复用，避免每次 new）
        self._skin_icons = {}  # (name, body, feet) -> QIcon，皮肤缩略图缓存
        self._ptree_items = {}  # map_name -> [档案树里的 QTreeWidgetItem]
        self._profile_map_index = {}  # 当前档案：地图名(casefold) -> 完成信息
        self._pending_profile_map_jump = None  # (玩家名, 地图名) 等档案加载后跳转
        self._saved_tree_top = ("", 0, 0)
        self._tree_top_restored = True
        self._fetching = False  # 防止 10 秒定时器把请求堆叠
        self._player_sig = None  # 档案数据指纹，没变就不重建树

        for tv in (self.tree, self.player_tree):
            tv.verticalScrollBar().valueChanged.connect(self._on_any_scroll)
            tv.itemExpanded.connect(self._on_any_scroll)
            tv.itemCollapsed.connect(self._on_any_scroll)

        self._map_items = {}  # map_name -> [QTreeWidgetItem, ...]
        self._create_crawler()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.start_fetch)
        self._refresh_ms = int(self.settings.get("refresh_sec", 10)) * 1000
        self.timer.start(self._refresh_ms)

        self._fps_timer = QTimer(self)
        self._fps_timer.setInterval(1000)
        self._fps_timer.timeout.connect(self._update_fps)
        self._fps_timer.start()

        self._restore_window_state()
        self.start_fetch()


        self._apply_ui_settings()
        self.start_fetch()

    # ========== 标题 / tab ==========
    def _on_right_tab_changed(self, idx):
        self._update_title()
        self._pending_scan.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._pending_scan.start()

    # ========== 爬虫 / 设置 ==========
    def _create_crawler(self):
        gap = float(self.settings.get("thumb_gap", 0.30))
        workers = int(self.settings.get("thumb_workers", 3))
        self.crawler = MapCrawler(min_interval=gap, max_interval=gap, workers=workers)
        self.crawler.meta_ready.connect(self._on_meta_ready)
        self.crawler.meta_failed.connect(self._on_meta_failed)
        self.crawler.thumb_ready.connect(self._on_thumb_ready)
        self.crawler.thumb_failed.connect(self._on_thumb_failed)
        self.crawler.queue_size.connect(self._on_crawler_queue)
        self.crawler.start()

    def _apply_theme(self, tid, save=False):
        tid = theme.apply_theme(QApplication.instance(), tid)
        self.settings["theme"] = tid
        if hasattr(self, "toast_ui"):
            self.toast_ui.set_colors(theme.colors(tid))
        self._apply_custom_theme()
        self._pending_scan.start()
        if save:
            save_settings(SETTINGS_FILE, self.settings)

    def _apply_custom_theme(self):
        """在主题 QSS 之后追加自定义配色（可重复调用，不会叠加）"""
        app = QApplication.instance()
        base = (app.styleSheet() or "").split("/*__CUSTOM_THEME__*/")[0]
        ct = self.settings.get("custom_theme") or {}
        if not ct.get("enabled"):
            app.setStyleSheet(base)
            return
        bg = ct.get("bg") or "#1e1e1e"
        panel = ct.get("panel") or "#252526"
        text = ct.get("text") or "#d4d4d4"
        accent = ct.get("accent") or "#0a84ff"
        extra = f"""
QMainWindow, QDialog {{ background-color: {bg}; color: {text}; }}
QWidget#toolbar, QWidget#topBar, QWidget#titleRow {{ background-color: {bg}; }}
QLabel {{ color: {text}; }}
QTreeWidget, QListWidget, QTextEdit, QPlainTextEdit {{
    background-color: {panel}; color: {text};
    selection-background-color: {accent}; selection-color: #ffffff;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QFontComboBox {{
    background-color: {panel}; color: {text};
    border: 1px solid {accent}; border-radius: 3px; padding: 2px 4px;
}}
QPushButton {{
    background-color: {panel}; color: {text};
    border: 1px solid {accent}; border-radius: 3px; padding: 3px 8px;
}}
QPushButton:hover {{ background-color: {accent}; color: #ffffff; }}
QHeaderView::section {{
    background-color: {panel}; color: {text}; border-color: {accent};
}}
QTabWidget::pane {{ border: 1px solid {accent}; }}
QTabBar::tab {{ background: {panel}; color: {text}; padding: 4px 10px; }}
QTabBar::tab:selected {{ background: {accent}; color: #ffffff; }}
QStatusBar {{ background-color: {panel}; color: {text}; }}
QMenu {{ background-color: {panel}; color: {text}; }}
QMenu::item:selected {{ background-color: {accent}; color: #ffffff; }}
"""
        app.setStyleSheet(base + "\n/*__CUSTOM_THEME__*/" + extra)

    def _on_theme_changed(self, index):
        tid = self.theme_combo.itemData(index)
        if not tid:
            return
        self._apply_theme(tid, save=True)
        self.status_label.setText(f"主题已切换：{self.theme_combo.currentText()}")

    def _skin_dir(self):
        return skin_loader.resolve_skin_dir(self.settings.get("skin_dir"))

    def _set_skin_dir(self, path):
        self.settings["skin_dir"] = path
        save_settings(SETTINGS_FILE, self.settings)
        self.status_label.setText(f"皮肤目录：{path}")

    def _open_skin_browser(self, name="", body=None, feet=None):
        dlg = SkinBrowserDialog(
            self.settings,
            self,
            initial_name=name or "",
            body_color=body,
            feet_color=feet,
            on_dir_changed=self._set_skin_dir,
            icon_size=int(self.settings.get("skin_grid_size", 64)),
        )
        dlg.exec_()

    def _apply_ui_settings(self):
        """统一应用：缩放、字体（含自定义字体文件）、字号样式、缩略图尺寸"""
        s = self.settings
        scale = max(50, min(200, int(s.get("ui_scale", 100)))) / 100.0
        self._ui_scale_factor = scale

        fam = s.get("font_family") or "Consolas"
        fp = (s.get("font_path") or "").strip()
        if fp and os.path.isfile(fp):
            fid = QFontDatabase.addApplicationFont(fp)
            if fid >= 0:
                fams = QFontDatabase.applicationFontFamilies(fid)
                if fams:
                    fam = fams[0]

        size = max(6, int(s.get("font_size", 10)))
        style = s.get("font_style") or "常规"
        bold = "加粗" in style
        italic = "斜体" in style
        fsize = max(7, int(round(size * scale)))

        base = QFont(fam, fsize)
        base.setBold(bold)
        base.setItalic(italic)
        QApplication.instance().setFont(base)

        tree_font = QFont(fam, max(6, fsize - 1))
        tree_font.setBold(bold)
        tree_font.setItalic(italic)
        anim = bool(s.get("tree_animated", True))
        for tv in (
            self.tree,
            self.player_tree,
            self.fav_players_tree,
            self.fav_maps_tree,
        ):
            tv.setFont(tree_font)
            tv.setAnimated(anim)

        self.detail.setFont(QFont(fam, fsize))
        self.detail.setVisible(bool(s.get("show_detail", True)))

        self.player_title.setFont(QFont(fam, fsize + 1, QFont.Bold))

        map_h = max(24, int(round(int(s.get("thumb_size", 60)) * scale)))
        map_w = int(round(map_h * 4 / 3))
        self.tree.setIconSize(QSize(map_w, map_h))

        skin_h = max(20, int(round(int(s.get("skin_thumb_size", 48)) * scale)))
        skin_w = int(round(skin_h * 3 / 2))
        self.player_tree.setIconSize(QSize(skin_w, skin_h))

        self.tree.setItemDelegate(
            TwoLineDelegate(
                self.tree,
                max_lines=2,
                min_height=max(36, map_h),
                elide_modes={1: Qt.ElideLeft},
            )
        )
        self.player_tree.setItemDelegate(
            TwoLineDelegate(
                self.player_tree,
                max_lines=2,
                min_height=max(28, skin_h),
                elide_modes={0: Qt.ElideLeft},
            )
        )

        # 兜底：主题 QSS 若写了 font-family，用这里强制覆盖全部文本字体
        app = QApplication.instance()
        qss = (app.styleSheet() or "").split("/*__FONT_OVERRIDE__*/")[0]
        app.setStyleSheet(
            qss + f"\n/*__FONT_OVERRIDE__*/ * {{ font-family: '{fam}'; }}"
        )

        self._skin_icons.clear()
        self._pending_scan.start()
        self._apply_custom_theme()

    def _open_settings(self):
        # 已经开着一个设置窗 → 只激活，不再新建
        if getattr(self, "_settings_dlg", None) is not None:
            try:
                self._settings_dlg.raise_()
                self._settings_dlg.activateWindow()
                return
            except RuntimeError:
                self._settings_dlg = None

        old_scale = int(self.settings.get("toast_scale", 100))
        dlg = SettingsDialog(
            self.settings,
            self,
            preview_func=self._preview_toast_scale,
            on_test_notify=self._test_notification,
            on_test_ping=self._start_ping,
        )
        self._settings_dlg = dlg

        try:
            accepted = dlg.exec_() == QDialog.Accepted
        finally:
            self._settings_dlg = None

        if not accepted:
            # 取消：恢复原来的大小并关掉预览
            self.toast_ui.set_scale(old_scale)
            self._close_preview_card()
            return


        new = {**self.settings, **dlg.values()}
        save_settings(SETTINGS_FILE, new)

        old_player = self.main_player
        self.settings = new
        self.main_player = new["player"]

        self._apply_theme(new.get("theme") or theme.DEFAULT_THEME)
        self._apply_ui_settings()

        self._refresh_ms = int(new["refresh_sec"]) * 1000
        self.timer.setInterval(self._refresh_ms)

        try:
            self.crawler.stop()
            self.crawler.wait(3000)
        except Exception:
            pass
        self._create_crawler()

        if self.main_player and self.main_player != old_player:
            self.current_player = self.main_player
            self._switch_player(self.main_player)
        else:
            self._update_title()

        self._notified_online.clear()
        self.status_label.setText("设置已保存")
        self.toast_ui.set_scale(new.get("toast_scale", 100))
        self._close_preview_card()

        self.notifier.show(
            "DDnetGI 设置已保存",
            "看到这条说明上线推送可用",
            seconds=5,
        )

    def _preview_toast_scale(self, pct):
        """滑块拖动回调：防抖后弹一张预览卡片"""
        self.toast_ui.set_scale(pct)
        self._preview_pct = pct

        if not hasattr(self, "_preview_timer"):
            self._preview_timer = QTimer(self)
            self._preview_timer.setSingleShot(True)
            self._preview_timer.setInterval(120)  # 拖动时 120ms 防抖
            self._preview_timer.timeout.connect(self._show_preview_card)

        self._preview_timer.start()

    def _show_preview_card(self):
        self._close_preview_card()
        pct = getattr(self, "_preview_pct", 100)
        if pct <= 0:
            return
        self._preview_card = self.toast_ui.show_now(
            "通知大小预览",
            f"当前大小 {pct}%，松开滑块后继续拖动可实时查看",
            seconds=3,
        )

    def _close_preview_card(self):
        card = getattr(self, "_preview_card", None)
        if card is not None:
            try:
                card.close()
            except Exception:
                pass
        self._preview_card = None

    def _test_notification(self):
        self.notifier.show(
            "DDnetGI 测试通知",
            "如果你看到这条，说明推送通道正常",
            seconds=5,
        )

    # ========== FPS ==========
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Paint:
            self._frame_count += 1
        elif (
            event.type() == QEvent.MouseButtonRelease
            and event.button() == Qt.LeftButton
            and hasattr(self, "detail")
            and obj is self.detail.viewport()
        ):
            try:
                self._copy_from_detail_at(event.pos())
            except Exception:
                pass
        elif (
            event.type() == QEvent.MouseButtonRelease
            and event.button() == Qt.LeftButton
            and hasattr(self, "crawler_status_label")
            and obj is self.crawler_status_label
        ):
            self._open_crawl_monitor()
            return True
        return super().eventFilter(obj, event)

    def _update_fps(self):
        frames = self._frame_count
        self._frame_count = 0
        self.fps_label.setText(f"FPS: {frames}")

    def _update_title(self):
        idx = self.right_tabs.currentIndex()
        if idx == 0:
            self.player_title.setText(f"👤 {self.current_player} — 完整档案")
            self.restore_btn.setVisible(
                bool(self.main_player) and self.current_player != self.main_player
            )
        elif idx == 1:
            self.player_title.setText(f"⭐ 收藏玩家 ({len(self.fav_players)})")
            self.restore_btn.setVisible(False)
        else:
            self.player_title.setText(f"🗺 收藏地图 ({len(self.fav_maps)})")
            self.restore_btn.setVisible(False)

    # ========== 数据拉取 ==========
    def start_fetch(self):
        if self._fetching:
            return
        self._fetching = True
        self.status_label.setText("正在刷新...")
        self.worker = FetchWorker(self.current_player)
        self.worker.data_ready.connect(self._on_data_ready)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.start()


    def _on_data_ready(self, servers, player, elapsed):
        if (
            player.get("player") != self.current_player
            and self.current_player != self.main_player
        ):
            self._fetching = False
            return

        self.servers_data = servers
        self._update_type_filter_options()
        self._update_community_filter_options()
        self._refresh_server_tree()

        self._build_online_index()
        self._check_online_notifications()

        sig = hash(json.dumps(player, sort_keys=True, ensure_ascii=False))
        if sig != self._player_sig:
            self._player_sig = sig
            self.player_data = player
            self._refresh_player_tree()

        self._refresh_fav_players()
        self._refresh_fav_maps()
        self._fetching = False

        total = len(servers.get("servers", []))
        shown = self._last_shown_count
        filter_note = (
            f"过滤后 {shown}/{total}" if shown != total else f"服务器: {total}"
        )
        self.status_label.setText(
            f"{filter_note}  |  耗时: {elapsed:.2f}s  |  "
            f"更新: {datetime.now().strftime('%H:%M:%S')}"
        )

    def _on_error(self, msg):
        self._fetching = False
        self.status_label.setText(msg)

    # ========== 在线索引 ==========
    def _build_online_index(self):
        self._online_players.clear()
        self._map_servers.clear()
        for srv in self.servers_data.get("servers", []):
            info = srv.get("info", srv)
            sk = self._server_key(srv)
            mi = info.get("map", {})
            mname = mi.get("name", "") if isinstance(mi, dict) else ""
            if mname:
                self._map_servers.setdefault(mname, []).append(sk)
            for c in info.get("clients", []):
                if isinstance(c, dict) and c.get("is_player"):
                    pname = c.get("name", "")
                    if pname:
                        self._online_players.setdefault(pname, []).append((sk, info))

    def _check_online_notifications(self):
        """监听玩家「离线 → 在线」时推一次 Windows 通知；离线不推"""
        if not self.settings.get("notify_enabled", True):
            return

        watched = self.settings.get("notify_players") or []
        if isinstance(watched, str):
            watched = [p for p in watched.replace("，", ",").split(",") if p]
        watched = [w.strip() for w in watched if w and w.strip()]
        if not watched:
            self.notifier.log("check: 监听名单为空")
            return

        seconds = int(self.settings.get("toast_seconds", 10) or 0)

        # DDNet 玩家名大小写敏感，这里用 lower 兜一层
        online_lower = {k.lower(): k for k in self._online_players}
        matched = {}
        for w in watched:
            actual = online_lower.get(w.lower())
            if actual:
                matched[w] = actual

        online_now = set(matched)
        self.notifier.log(
            f"check: watched={watched} online={sorted(online_now)} "
            f"notified={sorted(self._notified_online)}"
        )
        for name in sorted(online_now - self._notified_online):
            entries = self._online_players.get(matched[name]) or []
            servers = []
            for _sk, info in entries:
                sname = (info or {}).get("name") or ""
                if sname and sname not in servers:
                    servers.append(sname)
            msg = (
                "所在服务器：" + "、".join(servers[:3]) if servers else "DDraceNetwork"
            )
            self.notifier.show(f"🟢 {name} 已上线", msg, seconds=seconds)

        # 防抖：连续 2 次（约 2 个刷新周期）都看不到，才认为真的离线
        # 只掉一帧不算离线，避免网络抖动导致反复推送
        for name in list(self._notified_online):
            if name in online_now:
                self._offline_streak[name] = 0
            else:
                self._offline_streak[name] = self._offline_streak.get(name, 0) + 1
                if self._offline_streak[name] >= 2:
                    self._notified_online.discard(name)
                    self._offline_streak[name] = 0

        # 把本次在线的人记为“已推过”（不会因为掉一帧被清掉）
        self._notified_online |= online_now
        self.notifier.log(f"check-done notified={sorted(self._notified_online)}")

    def _toggle_notify_player(self, pname):
        """好友右键：切换是否推送该玩家上线"""
        if not pname:
            return
        names = list(self.settings.get("notify_players") or [])
        if isinstance(names, str):
            names = [p for p in names.replace("，", ",").split(",") if p]

        if pname in names:
            names.remove(pname)
            self._notified_online.discard(pname)
            msg = f"已取消上线推送：{pname}"
        else:
            names.append(pname)
            msg = f"已添加上线推送：{pname}"

        self.settings["notify_players"] = names
        save_settings(SETTINGS_FILE, self.settings)
        self.status_label.setText(msg)

    def _remove_notify_player(self, pname):
        """取消收藏好友时，顺手移除推送"""
        names = list(self.settings.get("notify_players") or [])
        if pname in names:
            names.remove(pname)
            self.settings["notify_players"] = names
            save_settings(SETTINGS_FILE, self.settings)
        self._notified_online.discard(pname)

    # ========== 切换玩家 ==========
    def _switch_player(self, name):
        if not name:
            return
        if name == self.current_player:
            self.right_tabs.setCurrentIndex(0)
            return
        self.current_player = name
        self._profile_map_index = {}
        self._refresh_server_map_texts()
        self._update_title()
        self.status_label.setText(f"正在加载玩家 {name} 的数据...")

        self.player_worker = PlayerFetchWorker(name)
        self.player_worker.data_ready.connect(self._on_player_data_ready)
        self.player_worker.error_occurred.connect(self._on_player_data_error)
        self.player_worker.start()
        self.right_tabs.setCurrentIndex(0)

    def _on_player_data_ready(self, data):
        self.player_data = data
        self._build_profile_map_index()
        self._refresh_player_tree()
        self._refresh_server_map_texts()
        if self._sort_mode == "completed":
            self._refresh_server_tree(keep_view=True)
        self.status_label.setText(f"已加载玩家 {self.current_player} 的数据")

        pending = getattr(self, "_pending_profile_map_jump", None)
        if pending and pending[0] == self.current_player:
            self._pending_profile_map_jump = None
            map_name = pending[1]
            if not self._goto_profile_map(map_name, quiet=True):
                self.status_label.setText(
                    f"{pending[0]} 没有完成该地图：{map_name}"
                )


    def _on_player_data_error(self, msg):
        self.status_label.setText(msg)


    # ========== 收藏 ==========
    def _persist_favorites(self):
        _save_favorites(self.fav_players, self.fav_maps)

    def _toggle_fav_player(self, pname):
        if not pname:
            return
        if pname in self.fav_players:
            self.fav_players.discard(pname)
            self._remove_notify_player(pname)
            msg = f"已取消收藏玩家 {pname}"
        else:
            self.fav_players.add(pname)
            msg = f"已收藏玩家 {pname}"
        self._persist_favorites()
        self._refresh_fav_players()
        self._update_title()
        self.status_label.setText(msg)

    def _toggle_fav_map(self, mname):
        if not mname:
            return
        if mname in self.fav_maps:
            self.fav_maps.discard(mname)
            msg = f"已取消收藏地图 {mname}"
        else:
            self.fav_maps.add(mname)
            msg = f"已收藏地图 {mname}"
        self._persist_favorites()
        self._refresh_fav_maps()
        self._update_title()
        self.status_label.setText(msg)

    def _refresh_fav_players(self):
        existing = {}
        for i in range(self.fav_players_tree.topLevelItemCount()):
            it = self.fav_players_tree.topLevelItem(i)
            n = it.data(0, Qt.UserRole)
            if n:
                existing[n] = it
        for n, it in list(existing.items()):
            if n not in self.fav_players:
                idx = self.fav_players_tree.indexOfTopLevelItem(it)
                if idx >= 0:
                    self.fav_players_tree.takeTopLevelItem(idx)
                del existing[n]
        for pname in sorted(self.fav_players):
            locs = self._online_players.get(pname, [])
            is_online = len(locs) > 0
            text = f"🟢 {pname}" if is_online else f"🔴 {pname}"
            status = f"在线 · {len(locs)} 台" if is_online else "离线"
            color = ONLINE_COLOR if is_online else OFFLINE_COLOR

            if pname in existing:
                it = existing[pname]
                it.setText(0, text)
                it.setText(1, status)
                it.setForeground(0, color)
                it.setForeground(1, color)
                if is_online:
                    it.setToolTip(
                        0, "\n".join(info.get("name", "?") for _, info in locs)
                    )
                else:
                    it.setToolTip(0, "")
            else:
                it = QTreeWidgetItem([text, status, "", ""])
                it.setForeground(0, color)
                it.setForeground(1, color)
                it.setData(0, Qt.UserRole, pname)
                if is_online:
                    it.setToolTip(
                        0, "\n".join(info.get("name", "?") for _, info in locs)
                    )
                self.fav_players_tree.addTopLevelItem(it)

    def _refresh_fav_maps(self):
        existing = {}
        for i in range(self.fav_maps_tree.topLevelItemCount()):
            it = self.fav_maps_tree.topLevelItem(i)
            n = it.data(0, Qt.UserRole)
            if n:
                existing[n] = it
        for n, it in list(existing.items()):
            if n not in self.fav_maps:
                idx = self.fav_maps_tree.indexOfTopLevelItem(it)
                if idx >= 0:
                    self.fav_maps_tree.takeTopLevelItem(idx)
                del existing[n]
        for mname in sorted(self.fav_maps):
            sks = self._map_servers.get(mname, [])
            is_active = len(sks) > 0
            text = f"🟢 {mname}" if is_active else f"🔴 {mname}"
            status = f"运行中 · {len(sks)} 台" if is_active else "未运行"
            color = ONLINE_COLOR if is_active else OFFLINE_COLOR

            if mname in existing:
                it = existing[mname]
                it.setText(0, text)
                it.setText(1, status)
                it.setForeground(0, color)
                it.setForeground(1, color)
            else:
                it = QTreeWidgetItem([text, status, "", ""])
                it.setForeground(0, color)
                it.setForeground(1, color)
                it.setData(0, Qt.UserRole, mname)
                self.fav_maps_tree.addTopLevelItem(it)

    # ========== 跳转 ==========
    def _goto_player_in_tree(self, pname):
        if not pname:
            return
        locs = self._online_players.get(pname, [])
        if not locs:
            self.status_label.setText(f"玩家 {pname} 当前不在线")
            return
        for sk, _ in locs:
            key = f"{sk}|PLAYER|{pname}"
            item = self._item_map.get(key)
            if item:
                parent = item.parent()
                while parent:
                    parent.setExpanded(True)
                    parent = parent.parent()
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item, QTreeWidget.PositionAtCenter)
                self.status_label.setText(f"已定位玩家 {pname}")
                return
        self.status_label.setText(
            f"玩家 {pname} 在线，但被当前过滤条件隐藏，请清除过滤"
        )

    def _goto_map_in_tree(self, mname):
        if not mname:
            return
        sks = self._map_servers.get(mname, [])
        if not sks:
            self.status_label.setText(f"地图 {mname} 当前无服务器运行")
            return
        for sk in sks:
            item = self._item_map.get(sk)
            if item:
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item, QTreeWidget.PositionAtCenter)
                self.status_label.setText(f"已定位到运行 {mname} 的服务器")
                return
        self.status_label.setText(f"地图 {mname} 有服务器运行，但被过滤条件隐藏")

    # ========== 名称过滤 ==========
    def _on_name_filter_text_changed(self, text):
        self._name_filter_timer.start()

    def _apply_name_filter(self):
        if self.servers_data:
            self._refresh_server_tree(keep_view=False)
            self._build_online_index()
            shown = self._last_shown_count
            total = len(self.servers_data.get("servers", []))
            if shown != total:
                self.status_label.setText(f"名称过滤生效：{shown}/{total} 个服务器")
            else:
                self.status_label.setText(f"名称过滤：{total} 个服务器全部匹配")

    # ========== 类型过滤 ==========
    def _update_type_filter_options(self):
        game_types = set()
        for srv in self.servers_data.get("servers", []):
            info = srv.get("info", srv)
            gt = info.get("game_type", "")
            if gt:
                game_types.add(gt)
        current = self.type_filter_combo.currentText()
        self.type_filter_combo.blockSignals(True)
        self.type_filter_combo.clear()
        self.type_filter_combo.addItem("全部类型")

        # 1) DDraceNetwork 单独一项
        if any((gt or "").lower() == "ddracenetwork" for gt in game_types):
            self.type_filter_combo.addItem("DDraceNetwork")

        # 2) 其他每个 game_type 各一项（按字母序）
        others = sorted(
            (gt for gt in game_types if (gt or "").lower() != "ddracenetwork"),
            key=lambda s: s.lower(),
        )
        for gt in others:
            self.type_filter_combo.addItem(gt)

        # 3) 非 DDraceNetwork 汇总一项
        if others:
            self.type_filter_combo.addItem("非 DDraceNetwork")

        idx = self.type_filter_combo.findText(current)
        self.type_filter_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.type_filter_combo.blockSignals(False)

    def _on_type_filter_changed(self, index):
        if self.servers_data:
            self._refresh_server_tree(keep_view=False)
            self._build_online_index()

    # ========== 社区过滤 ==========
    COMMUNITY_LABELS = {
        "ddnet": "DDNet",
        "kog": "KoG",
        "teefusion": "TF",
        "axiom": "Axiom",
        "ntcn": "NTCN",
        "unique": "Unique",
        "blockworlds": "BW",
        "nobyfng": "FNG",
    }

    def _update_community_filter_options(self):
        if not hasattr(self, "community_combo"):
            return
        keys = set()
        servers = self.servers_data.get("servers", []) if self.servers_data else []
        for srv in servers:
            c = srv.get("community")
            if c:
                keys.add(c)
        current = self.community_combo.currentData() or ""
        self.community_combo.blockSignals(True)
        self.community_combo.clear()
        self.community_combo.addItem("全部社区", "")
        for c in sorted(keys, key=lambda s: str(s).lower()):
            self.community_combo.addItem(
                self.COMMUNITY_LABELS.get(c, str(c).upper()), c
            )
        idx = self.community_combo.findData(current)
        self.community_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.community_combo.blockSignals(False)

    def _on_community_filter_changed(self, index):
        if self.servers_data:
            self._refresh_server_tree(keep_view=False)
            self._build_online_index()

    # ========== key / 排序 ==========
    @staticmethod
    def _server_key(srv):
        addresses = srv.get("addresses", [])
        if addresses:
            return f"ADDR:{addresses[0]}"
        info = srv.get("info", {})
        mi = info.get("map", {}) if isinstance(info.get("map"), dict) else {}
        return f"NAME:{info.get('name', '?')}|{mi.get('name', '')}"

    def _sorted_servers(self):
        servers = list(self.servers_data.get("servers", []))
        filter_type = self.type_filter_combo.currentText()
        if filter_type and filter_type != "全部类型":
            if filter_type == "非 DDraceNetwork":
                servers = [
                    s
                    for s in servers
                    if (s.get("info", s).get("game_type", "") or "").lower()
                    != "ddracenetwork"
                ]
            else:
                servers = [
                    s
                    for s in servers
                    if (s.get("info", s).get("game_type", "") or "").lower()
                    == filter_type.lower()
                ]
        comm = (
            self.community_combo.currentData()
            if hasattr(self, "community_combo")
            else ""
        )
        if comm:
            servers = [s for s in servers if (s.get("community") or "") == comm]

        name_kw = self.name_filter_edit.text().strip().lower()

        if name_kw:
            servers = [
                s
                for s in servers
                if name_kw in (s.get("info", s).get("name", "") or "").lower()
            ]

        def player_count(srv):
            info = srv.get("info", srv)
            return len([c for c in info.get("clients", []) if c.get("is_player")])

        def latency(srv):
            addrs = srv.get("addresses", [])
            if not addrs:
                return float("inf")
            ms = self.server_ping.get(addrs[0], -1)
            return ms if ms and ms > 0 else float("inf")

        def name_key(srv):
            return (srv.get("info", srv).get("name", "") or "").lower()

        def cap_key(srv):
            info = srv.get("info", srv)
            try:
                return int(info.get("max_players", 0) or 0)
            except (TypeError, ValueError):
                return 0

        def map_key(srv):
            info = srv.get("info", srv)
            mi = info.get("map", {})
            name = mi.get("name", "") if isinstance(mi, dict) else ""
            return (name or "").lower()

        def finished_key(srv):
            """当前档案已完成 → (1, -完成时间)，未完成 → (0, 0)"""
            info = srv.get("info", srv)
            mi = info.get("map", {})
            name = mi.get("name", "") if isinstance(mi, dict) else ""
            md = self._profile_map_info(name)
            if not md:
                return (0, 0.0)
            try:
                t = float(md.get("time") or 0)
            except (TypeError, ValueError):
                t = 0.0
            return (1, -t)

        if self._sort_mode == "players":
            # 人数相同再按服务器名，避免每次刷新顺序乱跳
            servers.sort(
                key=lambda s: (player_count(s), name_key(s)),
                reverse=self._sort_desc,
            )
        elif self._sort_mode == "latency":
            servers.sort(key=latency, reverse=self._sort_desc)
        elif self._sort_mode == "capacity":
            servers.sort(
                key=lambda s: (cap_key(s), player_count(s)),
                reverse=self._sort_desc,
            )
        elif self._sort_mode == "map":
            servers.sort(
                key=lambda s: (map_key(s), name_key(s)),
                reverse=self._sort_desc,
            )
        elif self._sort_mode == "completed":
            servers.sort(
                key=lambda s: (finished_key(s), name_key(s)),
                reverse=self._sort_desc,
            )
        else:  # "name"
            servers.sort(key=name_key, reverse=self._sort_desc)
        return servers


        if self._sort_mode == "players":
            # 人数相同再按服务器名，避免每次刷新顺序乱跳
            servers.sort(
                key=lambda s: (player_count(s), name_key(s)),
                reverse=self._sort_desc,
            )
        elif self._sort_mode == "latency":
            servers.sort(key=latency, reverse=self._sort_desc)
        elif self._sort_mode == "capacity":
            servers.sort(
                key=lambda s: (cap_key(s), player_count(s)),
                reverse=self._sort_desc,
            )
        elif self._sort_mode == "map":
            servers.sort(
                key=lambda s: (map_key(s), name_key(s)),
                reverse=self._sort_desc,
            )
        else:  # "name"
            servers.sort(key=name_key, reverse=self._sort_desc)
        return servers

    def _on_sort_changed(self, index):
        # 顺序必须和 sort_combo.addItems 一一对应
        modes = ["players", "latency", "capacity", "name", "map", "completed"]
        self._sort_mode = modes[index] if 0 <= index < len(modes) else "players"
        # 人数 / 容量 / 延迟 / 地图完成默认降序；名称 / 地图默认升序
        self._sort_desc = self._sort_mode in (
            "players", "capacity", "latency", "completed"
        )
        self._update_sort_btn()
        self._refresh_server_tree(keep_view=False)


    def _toggle_sort_order(self):
        self._sort_desc = not self._sort_desc
        self._update_sort_btn()
        self._refresh_server_tree(keep_view=False)

    def _update_sort_btn(self):
        self.sort_order_btn.setText("↓ 降序" if self._sort_desc else "↑ 升序")


    def _servers_signature(self, servers):
        """只包含树里实际显示的字段；用于判断是否需要重建"""
        out = []
        for srv in servers:
            info = srv.get("info", srv) or {}
            mi = info.get("map", {})
            map_name = mi.get("name", "") if isinstance(mi, dict) else ""

            players = []
            for c in info.get("clients", []) or []:
                if isinstance(c, dict) and c.get("is_player"):
                    players.append((
                        c.get("name", ""),
                        (c.get("clan") or "").strip(),
                        c.get("team", 0),
                        bool(c.get("afk", False)),
                        c.get("score", 0),
                    ))
            players.sort(key=lambda x: (x[0], x[1], x[2]))

            out.append((
                self._server_key(srv),
                info.get("name", ""),
                map_name,
                info.get("max_players", 0),
                tuple(srv.get("addresses", [])[:1]),
                server_badges(srv),
                tuple(players),
            ))
        return tuple(out)



    # ========== 服务器树 ==========
    def _refresh_server_tree(self, keep_view=True):
        filtered = self._sorted_servers()
        self._last_shown_count = len(filtered)

        desired = [(self._server_key(s), s) for s in filtered]
        desired_keys = [k for k, _ in desired]

        # 记录刷新前的当前项 / 选中项
        cur = self.tree.currentItem()
        cur_key = cur.data(0, Qt.UserRole) if cur else None
        selected_keys = [
            it.data(0, Qt.UserRole)
            for it in self.tree.selectedItems()
            if it.data(0, Qt.UserRole)
        ]

        self.tree.setAnimated(False)
        self.tree.setAnimated(False)
        self.tree.setUpdatesEnabled(False)
        self.tree.viewport().setUpdatesEnabled(False)
        self.tree.blockSignals(True)
        try:
            # 1) 删除已经不存在的服务器
            want = set(desired_keys)
            for i in range(self.tree.topLevelItemCount() - 1, -1, -1):
                it = self.tree.topLevelItem(i)
                k = it.data(0, Qt.UserRole)
                if k not in want:
                    self._drop_top_item(it)
                    self.tree.takeTopLevelItem(i)

            # 2) 按目标顺序更新 / 新增 / 移动
            for idx, (key, srv) in enumerate(desired):
                item = self._item_map.get(key)
                is_new = item is None
                if is_new:
                    self._add_server_node(srv)
                    item = self._item_map.get(key)

                if item is None:
                    continue

                cur = self.tree.indexOfTopLevelItem(item)
                if cur != idx:
                    self.tree.takeTopLevelItem(cur)
                    self.tree.insertTopLevelItem(idx, item)

                if not is_new:
                    self._update_server_node(item, srv)
        finally:
            self.tree.blockSignals(False)
            self.tree.setAnimated(
                bool(self.settings.get("tree_animated", True))
            )
            self.tree.viewport().setUpdatesEnabled(True)
            self.tree.setUpdatesEnabled(True)


        # 恢复刷新前的选中项（移动节点可能把选中清掉）
        if cur_key:
            it = self._item_map.get(cur_key)
            if it is not None:
                self.tree.setCurrentItem(it)

        for k in selected_keys:
            it = self._item_map.get(k)
            if it is not None:
                it.setSelected(True)

        if not keep_view:
            self.tree.scrollToTop()

        self._tree_version += 1
        self._pending_scan.start()

    def _drop_top_item(self, item):
        """删除顶层 item 前，清理所有缓存引用"""
        old_map = item.data(0, Qt.UserRole + 2)
        if old_map:
            lst = self._map_items.get(old_map)
            if lst and item in lst:
                lst.remove(item)

        for i in range(item.childCount()):
            k = item.child(i).data(0, Qt.UserRole)
            if k:
                self._item_map.pop(k, None)

        k = item.data(0, Qt.UserRole)
        if k:
            self._item_map.pop(k, None)


    def _add_server_node(self, srv):
        info = srv.get("info", srv)
        name = info.get("name") or "未命名服务器"
        mi = info.get("map", {})
        map_name = mi.get("name", "") if isinstance(mi, dict) else ""
        addresses = srv.get("addresses", [])
        address = addresses[0] if addresses else ""
        clients = info.get("clients", []) or []
        players = [
            c for c in clients if isinstance(c, dict) and c.get("is_player", False)
        ]
        max_players = info.get("max_players", 0)
        server_key = self._server_key(srv)
        ms = self.server_ping.get(address, None)
        lat = f"{ms:.0f} ms" if ms and ms > 0 else ("超时" if ms == -1 else "")

        item = QTreeWidgetItem()
        badges = server_badges(srv)
        item.setText(0, f"{badges} {name}" if badges else name)
        if badges:
            item.setToolTip(
                0,
                f"{name}\n地区: {srv.get('location') or '—'}\n"
                f"社区: {srv.get('community') or '—'}",
            )
        item.setText(2, f"{len(players)}/{max_players}")
        item.setText(4, self._clean_address(address))
        item.setText(5, lat)
        if item.data(0, Qt.UserRole) != server_key:
            item.setData(0, Qt.UserRole, server_key)

        payload = {
            "type": "server",
            "info": info,
            "address": address,
            "location": srv.get("location"),
            "community": srv.get("community"),
        }
        if item.data(0, Qt.UserRole + 1) != payload:
            item.setData(0, Qt.UserRole + 1, payload)

        f = QFont(item.font(0))
        f.setBold(True)
        if item.font(0) != f:
            item.setFont(0, f)
        self.tree.addTopLevelItem(item)
        self._item_map[server_key] = item

        # ---- 地图列：只写文字 + 登记；图标等进入视口再挂 ----
        game_type = (info.get("game_type") or "").strip()
        is_ddnet = game_type.lower() == "ddracenetwork"

        if map_name:
            if not is_ddnet:
                # 非 DDraceNetwork 服务器：ddnet.org 没有数据，不爬不存
                item.setText(1, self._non_ddnet_text(map_name))
                item.setToolTip(
                    1,
                    f"{map_name}\n服务器类型：{game_type or '未知'}\n"
                    "非 DDraceNetwork 服务器，ddnet.org 无此地图的类型/分数/缩略图",
                )
                self._apply_non_ddnet_style(item)
            else:
                meta = map_meta_memory.get(map_name)
                item.setText(1, self._map_cell_text(map_name, meta))
                item.setToolTip(1, map_tooltip(map_name, meta))
                item.setData(0, Qt.UserRole + 2, map_name)  # 可见区渲染用
                self._map_items.setdefault(map_name, []).append(item)

                if meta is None:
                    self.crawler.enqueue_meta(map_name, priority=PRIO_BULK)
                self._request_thumb(map_name, priority=PRIO_BULK)

        players.sort(key=lambda c: c.get("score", 0), reverse=True)
        for cli in players:
            self._add_player_node(item, cli, info, address, server_key)


    def _update_server_node(self, item, srv):
        """原地更新一个服务器节点，不删除、不重建"""
        info = srv.get("info", srv)
        name = info.get("name") or "未命名服务器"
        mi = info.get("map", {})
        map_name = mi.get("name", "") if isinstance(mi, dict) else ""
        addresses = srv.get("addresses", [])
        address = addresses[0] if addresses else ""
        clients = info.get("clients", []) or []
        players = [
            c for c in clients
            if isinstance(c, dict) and c.get("is_player", False)
        ]
        max_players = info.get("max_players", 0)
        server_key = self._server_key(srv)
        ms = self.server_ping.get(address, None)
        lat = f"{ms:.0f} ms" if ms and ms > 0 else ("超时" if ms == -1 else "")

        badges = server_badges(srv)
        col0 = f"{badges} {name}" if badges else name
        if item.text(0) != col0:
            item.setText(0, col0)

        tip0 = (
            f"{name}\n地区: {srv.get('location') or '—'}\n"
            f"社区: {srv.get('community') or '—'}"
        ) if badges else ""
        if item.toolTip(0) != tip0:
            item.setToolTip(0, tip0)

        col2 = f"{len(players)}/{max_players}"
        if item.text(2) != col2:
            item.setText(2, col2)

        col4 = self._clean_address(address)
        if item.text(4) != col4:
            item.setText(4, col4)

        if item.text(5) != lat:
            item.setText(5, lat)

        item.setData(0, Qt.UserRole, server_key)
        item.setData(
            0,
            Qt.UserRole + 1,
            {
                "type": "server",
                "info": info,
                "address": address,
                "location": srv.get("location"),
                "community": srv.get("community"),
            },
        )

        f = item.font(0)
        f.setBold(True)
        item.setFont(0, f)

        # ---- 地图列 ----
        old_map = item.data(0, Qt.UserRole + 2)
        if old_map and old_map != map_name:
            lst = self._map_items.get(old_map)
            if lst and item in lst:
                lst.remove(item)

        game_type = (info.get("game_type") or "").strip()
        is_ddnet = game_type.lower() == "ddracenetwork"

        if map_name:
            if not is_ddnet:
                text = self._non_ddnet_text(map_name)
                if item.text(1) != text:
                    item.setText(1, text)
                tip = (
                    f"{map_name}\n服务器类型：{game_type or '未知'}\n"
                    "非 DDraceNetwork 服务器，ddnet.org 无此地图的类型/分数/缩略图"
                )
                if item.toolTip(1) != tip:
                    item.setToolTip(1, tip)
                self._apply_non_ddnet_style(item)

                lst = self._map_items.get(map_name)
                if lst and item in lst:
                    lst.remove(item)
            else:
                # 从非 DDNet 地图切回 DDNet 时恢复列 1 字体/颜色
                base_font = QFont(self.tree.font())
                if item.font(1) != base_font:
                    item.setFont(1, base_font)
                if item.foreground(1) != QBrush():
                    item.setData(1, Qt.ForegroundRole, None)

                meta = map_meta_memory.get(map_name)
                text = self._map_cell_text(map_name, meta)
                if item.text(1) != text:
                    item.setText(1, text)
                tip = map_tooltip(map_name, meta)
                if item.toolTip(1) != tip:
                    item.setToolTip(1, tip)

                if item.data(0, Qt.UserRole + 2) != map_name:
                    item.setData(0, Qt.UserRole + 2, map_name)
                lst = self._map_items.setdefault(map_name, [])
                if item not in lst:
                    lst.append(item)

                if meta is None:
                    self.crawler.enqueue_meta(map_name, priority=PRIO_BULK)
                if self._icon_from_cache(map_name) is None:
                    self._request_thumb(map_name, priority=PRIO_BULK)
        else:
            if item.text(1):
                item.setText(1, "")
            if item.data(0, Qt.UserRole + 2) is not None:
                item.setData(0, Qt.UserRole + 2, None)

        players.sort(key=lambda c: c.get("score", 0), reverse=True)
        self._sync_player_nodes(item, players, info, address, server_key)

    def _sync_player_nodes(self, parent, players, info, address, server_key):
        """按玩家 key 原地增删改子节点，不重建整个服务器节点"""
        existing = {}
        for i in range(parent.childCount()):
            ch = parent.child(i)
            k = ch.data(0, Qt.UserRole)
            if k:
                existing[k] = ch

        desired = []
        want = set()
        for cli in players:
            pname = cli.get("name", "?")
            key = f"{server_key}|PLAYER|{pname}"
            want.add(key)

            ch = existing.get(key)
            if ch is None:
                self._add_player_node(parent, cli, info, address, server_key)
                ch = self._item_map.get(key)
            else:
                self._update_player_node(ch, cli, info, address, server_key)

            if ch is not None:
                desired.append(ch)

        # 删除已经离开的玩家
        for k, ch in list(existing.items()):
            if k not in want:
                idx = parent.indexOfChild(ch)
                if idx >= 0:
                    parent.takeChild(idx)
                self._item_map.pop(k, None)

        # 保持按分数排序后的顺序
        for idx, ch in enumerate(desired):
            cur = parent.indexOfChild(ch)
            if cur != idx:
                parent.takeChild(cur)
                parent.insertChild(idx, ch)


    def _update_player_node(self, p_item, cli, srv_info, address, server_key):
        """原地更新玩家节点；所有字段都先比较，没变不触发重绘"""
        pname = cli.get("name", "?")
        team = cli.get("team", 0)
        clan = (cli.get("clan") or "").strip()
        afk = bool(cli.get("afk", False))

        values = {
            0: f"  {pname}",
            1: f"Team {team}" if team else "",
            2: clan,
            3: "挂机" if afk else "",
        }
        for col, text in values.items():
            if p_item.text(col) != text:
                p_item.setText(col, text)

        f0 = QFont(self.tree.font())
        f0.setBold(pname == self.main_player)
        f0.setItalic(pname in self.fav_players and pname != self.main_player)
        if p_item.font(0) != f0:
            p_item.setFont(0, f0)

        if pname == self.main_player:
            self._set_item_fg(p_item, 0, QColor("#FF6B6B"))
        elif pname in self.fav_players:
            self._set_item_fg(p_item, 0, FAV_PLAYER_COLOR)
        else:
            self._set_item_fg(p_item, 0, None)

        f3 = QFont(self.tree.font())
        f3.setBold(afk)
        if p_item.font(3) != f3:
            p_item.setFont(3, f3)

        self._set_item_fg(
            p_item, 3, QColor("#ff4d4f") if afk else None
        )

        brush = self._team_brush(team)
        for col in range(6):
            self._set_item_bg(p_item, col, brush)

        s_name, _, _ = skin_loader.skin_summary(cli.get("skin"))
        tips = {
            0: (
                f"{pname}\n战队: {clan or '—'}\n队伍: {team or '无队伍'}\n"
                f"状态: {'挂机' if afk else '正常'}\n"
                f"皮肤: {s_name or '默认'}"
            ),
            1: f"队伍 {team}" if team else "",
            2: f"战队：{clan}" if clan else "",
            3: "该玩家当前处于挂机状态" if afk else "",
        }
        for col, text in tips.items():
            if p_item.toolTip(col) != text:
                p_item.setToolTip(col, text)

        key = f"{server_key}|PLAYER|{pname}"
        if p_item.data(0, Qt.UserRole) != key:
            p_item.setData(0, Qt.UserRole, key)

        payload = {
            "type": "player",
            "data": cli,
            "server": srv_info,
            "address": address,
        }
        if p_item.data(0, Qt.UserRole + 1) != payload:
            p_item.setData(0, Qt.UserRole + 1, payload)


    @staticmethod
    def _apply_non_ddnet_style(item):
        """非 DDraceNetwork 地图：第 2 列红色小字（幂等，不会每次刷新继续缩小）"""
        try:
            tw = item.treeWidget()
            f = QFont(tw.font()) if tw is not None else QFont(item.font(1))

            size = f.pointSizeF()
            if size > 0:
                f.setPointSizeF(max(7.0, size - 1.5))
            else:
                px = f.pixelSize()
                if px > 0:
                    f.setPixelSize(max(9, px - 2))

            if item.font(1) != f:
                item.setFont(1, f)

            color = QColor("#e74c3c")
            if item.foreground(1).color() != color:
                item.setForeground(1, color)
        except RuntimeError:
            pass


    def _non_ddnet_text(self, map_name):
        """非 DDNet 地图：标签直接接在地图名后面，由 delegate 自动换行"""
        return f"{map_name}（非 DDraceNetwork）"

    def _map_cell_text(self, map_name, meta=None, game_type=None):
        """列 1 文字：地图名 | 类型 | 分数 | 星级；当前档案完成过则加 ✅ 和完成时间"""
        if meta is None:
            if game_type and game_type.lower() != "ddracenetwork":
                return self._non_ddnet_text(map_name)
            text = map_name
        else:
            mtype = meta.get("type")
            if not mtype:
                return self._non_ddnet_text(map_name)
            points = meta.get("points", "?")
            diff = meta.get("difficulty")
            if isinstance(diff, int) and diff >= 0:
                stars = "★" * diff + "☆" * (5 - diff)
            else:
                stars = "?"
            text = f"{map_name}  |  {type_label(mtype)}  |  {points}分  |  {stars}"

        md = self._profile_map_info(map_name)
        if md:
            try:
                t = float(md.get("time") or 0)
            except (TypeError, ValueError):
                t = 0.0
            text = f"✅ {text}  ·  完成 {self._fmt_time_short(t)}"
        return text

    @staticmethod
    def _fmt_time(sec):
        """12.34秒 / 123.45秒 (2分3.45秒) / 3725.50秒 (1小时2分5.50秒)"""
        try:
            s = float(sec or 0)
        except (TypeError, ValueError):
            return "—"
        if s < 60:
            return f"{s:.2f}秒"
        h = int(s // 3600)
        m = int((s % 3600) // 60)
        r = s % 60
        if h:
            core = f"{h}小时{m}分{r:.2f}秒"
        else:
            core = f"{m}分{r:.2f}秒"
        return f"{s:.2f}秒 ({core})"

    @staticmethod
    def _fmt_time_short(sec):
        """只显示时分秒：12.34秒 / 2分3.45秒 / 1小时2分5.50秒"""
        try:
            s = float(sec or 0)
        except (TypeError, ValueError):
            return "—"
        if s < 60:
            return f"{s:.2f}秒"
        h = int(s // 3600)
        m = int((s % 3600) // 60)
        r = s % 60
        if h:
            return f"{h}小时{m}分{r:.2f}秒"
        return f"{m}分{r:.2f}秒"

    def _build_profile_map_index(self):
        """当前档案中已完成的地图 → 最快完成信息"""
        idx = {}
        for tdata in (self.player_data or {}).get("types", {}).values():
            for mk, md in (tdata.get("maps") or {}).items():
                if isinstance(md, dict) and md.get("finishes", 0) > 0:
                    try:
                        key = unescape_map_name(str(mk)).casefold()
                    except Exception:
                        key = str(mk).casefold()
                    idx[key] = md
        self._profile_map_index = idx

    def _profile_map_info(self, map_name):
        if not map_name:
            return None
        try:
            key = unescape_map_name(str(map_name)).casefold()
        except Exception:
            key = str(map_name).casefold()
        return getattr(self, "_profile_map_index", {}).get(key)

    def _refresh_server_map_texts(self):
        """档案切换后只改服务器树第 1 列文字，不重建整棵树"""
        for name, items in list(self._map_items.items()):
            meta = map_meta_memory.get(name)
            text = self._map_cell_text(name, meta)
            tip = map_tooltip(name, meta)
            for it in list(items):
                try:
                    it.setText(1, text)
                    it.setToolTip(1, tip)
                except RuntimeError:
                    pass

    def _goto_profile_map(self, map_name, quiet=False):
        """在右侧档案树中定位到指定地图；返回是否找到"""
        if not map_name:
            return False
        if not self.player_data:
            if not quiet:
                self.status_label.setText("当前档案尚未加载")
            return False
        self.right_tabs.setCurrentIndex(0)
        try:
            norm = unescape_map_name(str(map_name)).casefold()
        except Exception:
            norm = str(map_name).casefold()

        def find_items():
            for k, v in self._ptree_items.items():
                try:
                    if unescape_map_name(str(k)).casefold() == norm:
                        return v
                except Exception:
                    if str(k).casefold() == norm:
                        return v
            return []

        items = find_items()
        if not items and self._profile_map_info(map_name):
            self._refresh_player_tree()
            items = find_items()
        if not items:
            if not quiet:
                self.status_label.setText(f"当前档案中没有地图：{map_name}")
            return False
        it = items[0]
        p = it.parent()
        while p is not None:
            p.setExpanded(True)
            p = p.parent()
        self.player_tree.setCurrentItem(it)
        self.player_tree.scrollToItem(it, QTreeWidget.PositionAtCenter)
        self.status_label.setText(f"已跳到档案地图：{map_name}")
        return True

    def _goto_player_map(self, pname, map_name):
        """右键玩家 → 自动查看该玩家档案并定位地图"""
        if not pname or not map_name:
            return
        self._pending_profile_map_jump = (pname, map_name)

        if pname == self.current_player:
            if self.player_data:
                self._pending_profile_map_jump = None
                if not self._goto_profile_map(map_name, quiet=True):
                    self.status_label.setText(f"{pname} 没有完成该地图：{map_name}")
            else:
                self.status_label.setText(f"正在加载 {pname} 的档案...")
            return

        self._switch_player(pname)


    @staticmethod
    def _team_brush(team):
        """队伍 1-127 用黄金角生成可分辨背景色；0/无效返回 None"""
        try:
            t = int(team)
        except (TypeError, ValueError):
            return None
        if t <= 0:
            return None
        hue = int((t * 137.508) % 360)
        return QBrush(QColor.fromHsv(hue, 170, 235, 120))


    @staticmethod
    def _set_item_fg(item, col, color):
        target = QBrush(color) if color is not None else QBrush()
        if item.foreground(col) == target:
            return
        if color is None:
            item.setData(col, Qt.ForegroundRole, None)
        else:
            item.setForeground(col, color)

    @staticmethod
    def _set_item_bg(item, col, brush):
        target = brush if brush is not None else QBrush()
        if item.background(col) == target:
            return
        if brush is None:
            item.setData(col, Qt.BackgroundRole, None)
        else:
            item.setBackground(col, brush)



    @staticmethod
    def _clean_address(addr):
        """只去掉开头的 tw-0.6+udp:// / tw-0.7+udp:// / tw+udp://，中间内容保持原样"""
        a = (addr or "").strip()
        low = a.lower()
        for pfx in ("tw-0.6+udp://", "tw-0.7+udp://", "tw+udp://"):
            if low.startswith(pfx):
                return a[len(pfx):]
        return a


    def _add_player_node(self, parent_item, cli, srv_info, address, server_key):
        pname = cli.get("name", "?")
        team = cli.get("team", 0)
        clan = (cli.get("clan") or "").strip()
        afk = bool(cli.get("afk", False))

        p_item = QTreeWidgetItem()
        p_item.setText(0, f"  {pname}")

        if team:
            p_item.setText(1, f"Team {team}")
            p_item.setToolTip(1, f"队伍 {team}")

        if clan:
            # 战队放在「人数 / 战队」列，不加 []
            p_item.setText(2, clan)
            p_item.setToolTip(2, f"战队：{clan}")

        if afk:
            p_item.setText(3, "挂机")
            p_item.setForeground(3, QColor("#ff4d4f"))
            f = p_item.font(3)
            f.setBold(True)
            p_item.setFont(3, f)
            p_item.setToolTip(3, "该玩家当前处于挂机状态")

        brush = self._team_brush(team)
        if brush is not None:
            for col in range(6):
                p_item.setBackground(col, brush)

        if pname and pname == self.main_player:
            p_item.setForeground(0, QColor("#FF6B6B"))
            f = p_item.font(0)
            f.setBold(True)
            p_item.setFont(0, f)
        elif pname in self.fav_players:
            p_item.setForeground(0, FAV_PLAYER_COLOR)
            f = p_item.font(0)
            f.setItalic(True)
            p_item.setFont(0, f)

        player_key = f"{server_key}|PLAYER|{pname}"
        s_name, _, _ = skin_loader.skin_summary(cli.get("skin"))
        p_item.setToolTip(
            0,
            f"{pname}\n战队: {clan or '—'}\n队伍: {team or '无队伍'}\n"
            f"状态: {'挂机' if afk else '正常'}\n"
            f"皮肤: {s_name or '默认'}",
        )

        p_item.setData(0, Qt.UserRole, player_key)
        p_item.setData(
            0,
            Qt.UserRole + 1,
            {"type": "player", "data": cli, "server": srv_info, "address": address},
        )
        parent_item.addChild(p_item)
        self._item_map[player_key] = p_item



    # ---------- 视口位置存取（无感刷新用） ----------
    @staticmethod
    def _capture_view(tree):
        """记录：顶部可见项的 key、被裁掉的高度(px)、滚动条值"""
        vb = tree.verticalScrollBar()
        value = vb.value()
        key, delta = None, 0
        top = tree.itemAt(0, 0)
        if top is not None:
            k = top.data(0, Qt.UserRole)
            if k:
                rect = tree.visualItemRect(top)
                if rect.isValid():
                    key = k
                    delta = max(0, -rect.top())
        return key, delta, value

    @staticmethod
    def _find_item_by_key(tree, key):
        def walk(it):
            if it.data(0, Qt.UserRole) == key:
                return it
            for i in range(it.childCount()):
                r = walk(it.child(i))
                if r is not None:
                    return r
            return None

        for i in range(tree.topLevelItemCount()):
            r = walk(tree.topLevelItem(i))
            if r is not None:
                return r
        return None

    def _restore_view(self, tree, key, delta, value, item_map=None):
        vb = tree.verticalScrollBar()
        it = None
        if key:
            it = (item_map or {}).get(key)
            if it is None and item_map is None:
                it = self._find_item_by_key(tree, key)
        if it is not None:
            tree.scrollToItem(it, QTreeWidget.PositionAtTop)
            if delta:
                vb.setValue(min(vb.maximum(), vb.value() + delta))
        else:
            vb.setValue(min(value, vb.maximum()))

    # ========== 折叠状态 ==========
    def _save_tree_state(self, keep_view=True):
        self._expanded_keys.clear()

        def walk(item):
            if item.isExpanded():
                k = item.data(0, Qt.UserRole)
                if k:
                    self._expanded_keys.add(k)
            for i in range(item.childCount()):
                walk(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i))

        cur = self.tree.currentItem()
        self._selected_key = cur.data(0, Qt.UserRole) if cur else None

        # 记录刷新前的视口位置；排序/筛选时清零 = 回到顶部
        if keep_view:
            (
                self._view_top_key,
                self._view_top_delta,
                self._view_scroll_value,
            ) = self._capture_view(self.tree)
        else:
            self._view_top_key = None
            self._view_top_delta = 0
            self._view_scroll_value = 0

    def _restore_tree_state(self):
        def expand(item):
            k = item.data(0, Qt.UserRole)
            if k and k in self._expanded_keys:
                item.setExpanded(True)
            for i in range(item.childCount()):
                expand(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            expand(self.tree.topLevelItem(i))

        # 先定展开状态，再动滚动，行高才是最终值
        self._apply_expanded_state()

        # 选中项保持高亮，但不要再用 scrollToItem 把它拽到视口
        cur = self._item_map.get(self._selected_key) if self._selected_key else None
        if cur is not None:
            self.tree.setCurrentItem(cur)
        else:
            self._on_selection_changed()  # 选中项没了 → 详情清空

        # 关键：把视口还原到刷新前的位置
        self._restore_view(
            self.tree,
            getattr(self, "_view_top_key", None),
            getattr(self, "_view_top_delta", 0),
            getattr(self, "_view_scroll_value", 0),
            item_map=self._item_map,
        )

    def _apply_expanded_state(self):
        def apply(item):
            k = item.data(0, Qt.UserRole)
            if k:
                item.setExpanded(k in self._expanded_keys)
            for i in range(item.childCount()):
                apply(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            apply(self.tree.topLevelItem(i))

    @staticmethod
    def _collapse_tree(tree):
        tree.setUpdatesEnabled(False)
        try:

            def walk(it):
                it.setExpanded(False)
                for j in range(it.childCount()):
                    walk(it.child(j))

            for i in range(tree.topLevelItemCount()):
                walk(tree.topLevelItem(i))
        finally:
            tree.setUpdatesEnabled(True)

    @staticmethod
    def _collapse_item_at(tree, pos):
        """点击时才重新取 item，避免持有已被 clear() 销毁的对象"""
        try:
            item = tree.itemAt(pos)
            if item is not None:
                item.setExpanded(False)
        except RuntimeError:
            pass

    def _collapse_all_tree(self):
        self._collapse_tree(self.tree)
        self._pending_scan.start()

    def _collapse_all_player_tree(self):
        self._collapse_tree(self.player_tree)
        self._pending_scan.start()

    # ========== 主树右键 ==========
    def _on_tree_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        payload = item.data(0, Qt.UserRole + 1) if item is not None else None

        menu = QMenu(self)

        # 折叠操作：点在空白处也能用「全部折叠」
        act = menu.addAction("📁 全部折叠")
        act.triggered.connect(self._collapse_all_tree)
        if item is not None:
            act = menu.addAction("📂 折叠当前项")
            act.triggered.connect(
                lambda checked=False, p=pos: self._collapse_item_at(self.tree, p)
            )
        if payload:
            menu.addSeparator()

        if payload and payload.get("type") == "server":
            info = payload["info"]
            mi = info.get("map", {})
            map_name = mi.get("name", "") if isinstance(mi, dict) else ""
            if map_name:
                act = menu.addAction(f"🌐 查看此地图: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._open_map(m)
                )
                label = (
                    "❌ 取消收藏地图" if map_name in self.fav_maps else "⭐ 收藏此地图"
                )
                act = menu.addAction(f"{label}: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._toggle_fav_map(m)
                )
                act = menu.addAction(f"📋 复制地图名: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._copy_text(m)
                )
                act = menu.addAction(f"📄 在档案中定位地图: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._goto_profile_map(m)
                )
            addr = payload.get("address", "")
            if addr:
                act = menu.addAction("📋 复制服务器地址")
                act.triggered.connect(
                    lambda checked=False, a=addr:
                    self._copy_text(self._clean_address(a))
                )
            name = info.get("name", "")
            if name:
                act = menu.addAction("📋 复制服务器名")
                act.triggered.connect(lambda checked=False, n=name: self._copy_text(n))

        elif payload.get("type") == "player":
            cli = payload["data"]
            info = payload["server"]
            mi = info.get("map", {})
            map_name = mi.get("name", "") if isinstance(mi, dict) else ""
            pname = cli.get("name", "")

            skin_dict = cli.get("skin") if isinstance(cli.get("skin"), dict) else {}
            s_name, s_body, s_feet = skin_loader.skin_summary(skin_dict)
            act = menu.addAction(f"🎨 查看皮肤: {s_name or '默认'}")
            act.triggered.connect(
                lambda checked=False, n=s_name, b=s_body, f=s_feet: self._open_skin_browser(
                    n, b, f
                )
            )

            if pname:
                act = menu.addAction(f"🔍 查看玩家信息: {pname}")
                act.triggered.connect(
                    lambda checked=False, n=pname: self._switch_player(n)
                )
                label = (
                    "❌ 取消收藏玩家" if pname in self.fav_players else "⭐ 收藏此玩家"
                )
                act = menu.addAction(f"{label}: {pname}")
                act.triggered.connect(
                    lambda checked=False, n=pname: self._toggle_fav_player(n)
                )
            if map_name:
                act = menu.addAction(f"🌐 查看所在服务器地图: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._open_map(m)
                )
                label = (
                    "❌ 取消收藏地图" if map_name in self.fav_maps else "⭐ 收藏此地图"
                )
                act = menu.addAction(f"{label}: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._toggle_fav_map(m)
                )
                act = menu.addAction(f"📋 复制地图名: {map_name}")
                act.triggered.connect(
                    lambda checked=False, m=map_name: self._copy_text(m)
                )
                act = menu.addAction(f"📄 在档案中定位地图: {map_name}")
                act.triggered.connect(
                    lambda checked=False, n=pname, m=map_name:
                    self._goto_player_map(n, m)
                )
            if pname:
                act = menu.addAction(f"📋 复制玩家名: {pname}")
                act.triggered.connect(lambda checked=False, n=pname: self._copy_text(n))

                # 只有好友（已收藏玩家）才显示推送开关
                if pname in self.fav_players:
                    watching = pname in (self.settings.get("notify_players") or [])
                    act = menu.addAction(
                        "🔕 取消上线推送" if watching else "🔔 添加上线推送"
                    )
                    act.triggered.connect(
                        lambda checked=False, n=pname: self._toggle_notify_player(n)
                    )

        if menu.actions():
            menu.exec_(self.tree.viewport().mapToGlobal(pos))

    # ========== 档案树右键 ==========
    def _on_player_tree_context_menu(self, pos):
        item = self.player_tree.itemAt(pos)
        menu = QMenu(self)

        act = menu.addAction("📁 全部折叠")
        act.triggered.connect(self._collapse_all_player_tree)
        if item is not None:
            act = menu.addAction("📂 折叠当前项")
            act.triggered.connect(
                lambda checked=False, p=pos: self._collapse_item_at(self.player_tree, p)
            )

        if item is None:
            menu.exec_(self.player_tree.viewport().mapToGlobal(pos))
            return

        key = item.data(0, Qt.UserRole) or ""
        menu.addSeparator()

        if key.startswith("map:"):
            map_name = key[4:].split("#", 1)[0]
            act = menu.addAction(f"🌐 查看此地图: {map_name}")
            act.triggered.connect(lambda checked=False, m=map_name: self._open_map(m))
            label = "❌ 取消收藏地图" if map_name in self.fav_maps else "⭐ 收藏此地图"
            act = menu.addAction(label)
            act.triggered.connect(
                lambda checked=False, m=map_name: self._toggle_fav_map(m)
            )
            act = menu.addAction("📋 复制地图名")
            act.triggered.connect(lambda checked=False, m=map_name: self._copy_text(m))
        elif key.startswith("type:"):
            type_name = key[5:]
            act = menu.addAction(f"📋 复制类型名: {type_name}")
            act.triggered.connect(lambda checked=False, t=type_name: self._copy_text(t))
            act = menu.addAction("展开该类型全部地图")
            act.triggered.connect(lambda checked=False, i=item: i.setExpanded(True))
            act = menu.addAction("折叠该类型")
            act.triggered.connect(lambda checked=False, i=item: i.setExpanded(False))
        elif key == "overview":
            act = menu.addAction("📋 复制总览信息")
            act.triggered.connect(lambda checked=False, i=item: self._copy_overview(i))
        elif key == "recent":
            act = menu.addAction("📋 复制最近完成列表")
            act.triggered.connect(lambda checked=False, i=item: self._copy_subtree(i))
        elif key == "partners":
            act = menu.addAction("📋 复制常用伙伴列表")
            act.triggered.connect(lambda checked=False, i=item: self._copy_subtree(i))
        else:
            parent = item.parent()
            if parent:
                parent_key = parent.data(0, Qt.UserRole) or ""
                if parent_key.startswith("type:"):
                    map_name = item.text(0).strip()
                    if map_name:
                        act = menu.addAction(f"🌐 查看此地图: {map_name}")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._open_map(m)
                        )
                        label = (
                            "❌ 取消收藏地图"
                            if map_name in self.fav_maps
                            else "⭐ 收藏此地图"
                        )
                        act = menu.addAction(f"{label}")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._toggle_fav_map(m)
                        )
                        act = menu.addAction("📋 复制地图名")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._copy_text(m)
                        )
                        act = menu.addAction("📋 复制该行完整信息")
                        act.triggered.connect(
                            lambda checked=False, i=item: self._copy_row(i)
                        )
                elif parent_key == "recent":
                    map_name = item.text(0).strip()
                    if map_name:
                        act = menu.addAction(f"🌐 查看此地图: {map_name}")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._open_map(m)
                        )
                        label = (
                            "❌ 取消收藏地图"
                            if map_name in self.fav_maps
                            else "⭐ 收藏此地图"
                        )
                        act = menu.addAction(f"{label}")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._toggle_fav_map(m)
                        )
                        act = menu.addAction("📋 复制地图名")
                        act.triggered.connect(
                            lambda checked=False, m=map_name: self._copy_text(m)
                        )
                    act = menu.addAction("📋 复制该行完整信息")
                    act.triggered.connect(
                        lambda checked=False, i=item: self._copy_row(i)
                    )
                elif parent_key == "partners":
                    partner = item.text(0).strip()
                    if partner:
                        act = menu.addAction(f"🔍 查看玩家信息: {partner}")
                        act.triggered.connect(
                            lambda checked=False, n=partner: self._switch_player(n)
                        )
                        label = (
                            "❌ 取消收藏玩家"
                            if partner in self.fav_players
                            else "⭐ 收藏此玩家"
                        )
                        act = menu.addAction(f"{label}")
                        act.triggered.connect(
                            lambda checked=False, n=partner: self._toggle_fav_player(n)
                        )
                        act = menu.addAction("📋 复制伙伴名")
                        act.triggered.connect(
                            lambda checked=False, n=partner: self._copy_text(n)
                        )
                    act = menu.addAction("📋 复制该行完整信息")
                    act.triggered.connect(
                        lambda checked=False, i=item: self._copy_row(i)
                    )
                elif parent_key in ("overview", "time"):
                    act = menu.addAction("📋 复制该行")
                    act.triggered.connect(
                        lambda checked=False, i=item: self._copy_row(i)
                    )

        if menu.actions():
            menu.exec_(self.player_tree.viewport().mapToGlobal(pos))

    # ========== 收藏面板右键 ==========
    def _on_fav_players_context_menu(self, pos):
        item = self.fav_players_tree.itemAt(pos)
        menu = QMenu(self)

        # 空白区域：手动添加收藏玩家
        if not item:
            act = menu.addAction("➕ 手动添加收藏玩家…")
            act.triggered.connect(self._add_fav_players_manually)
            act = menu.addAction("📋 从剪贴板添加玩家")
            act.triggered.connect(self._add_fav_players_from_clipboard)
            menu.exec_(self.fav_players_tree.viewport().mapToGlobal(pos))
            return

        pname = item.data(0, Qt.UserRole) or ""
        if not pname:
            return
        online = bool(self._online_players.get(pname))
        act = menu.addAction(f"🎯 跳转到位置: {pname}")
        act.triggered.connect(
            lambda checked=False, n=pname: self._goto_player_in_tree(n)
        )
        act.setEnabled(online)
        act = menu.addAction("🔍 查看玩家档案")
        act.triggered.connect(lambda checked=False, n=pname: self._show_profile(n))
        act = menu.addAction("📋 复制玩家名")
        act.triggered.connect(lambda checked=False, n=pname: self._copy_text(n))

        watching = pname in (self.settings.get("notify_players") or [])
        act = menu.addAction("🔕 取消上线推送" if watching else "🔔 添加上线推送")
        act.triggered.connect(
            lambda checked=False, n=pname: self._toggle_notify_player(n)
        )

        menu.addSeparator()
        act = menu.addAction("❌ 取消收藏")
        act.triggered.connect(lambda checked=False, n=pname: self._toggle_fav_player(n))
        menu.exec_(self.fav_players_tree.viewport().mapToGlobal(pos))

    def _add_fav_players_from_text(self, raw):
        """按分隔符拆出玩家名加入收藏；名字内部空格保留"""
        raw = (raw or "").strip()
        if not raw:
            return
        for sep in ("，", "、", "；", ";", "\n", "\r", "\t"):
            raw = raw.replace(sep, ",")
        names = []
        for part in raw.split(","):
            n = part.strip()
            if n and n not in names:
                names.append(n)
        if not names:
            return
        added = [n for n in names if n not in self.fav_players]
        for n in added:
            self.fav_players.add(n)
        if not added:
            self.status_label.setText("这些玩家已经在收藏列表里了")
            return
        self._persist_favorites()
        self._refresh_fav_players()
        self._update_title()
        self.status_label.setText("已添加收藏玩家: " + "、".join(added))

    def _add_fav_players_manually(self):
        text, ok = QInputDialog.getMultiLineText(
            self,
            "手动添加收藏玩家",
            "输入玩家名（多个可用逗号、分号或换行分隔，名字中的空格会保留）：",
            "",
        )
        if ok:
            self._add_fav_players_from_text(text)

    def _add_fav_players_from_clipboard(self):
        cb = QApplication.clipboard()
        self._add_fav_players_from_text(cb.text() if cb else "")

    def _on_fav_maps_context_menu(self, pos):
        item = self.fav_maps_tree.itemAt(pos)
        if not item:
            return
        mname = item.data(0, Qt.UserRole) or ""
        if not mname:
            return
        active = bool(self._map_servers.get(mname))
        menu = QMenu(self)
        act = menu.addAction(f"🎯 跳转到服务器: {mname}")
        act.triggered.connect(lambda checked=False, m=mname: self._goto_map_in_tree(m))
        act.setEnabled(active)
        act = menu.addAction("🌐 打开地图网页")
        act.triggered.connect(lambda checked=False, m=mname: self._open_map(m))
        act = menu.addAction("📋 复制地图名")
        act.triggered.connect(lambda checked=False, m=mname: self._copy_text(m))
        menu.addSeparator()
        act = menu.addAction("❌ 取消收藏")
        act.triggered.connect(lambda checked=False, m=mname: self._toggle_fav_map(m))
        menu.exec_(self.fav_maps_tree.viewport().mapToGlobal(pos))

    def _show_profile(self, pname):
        self._switch_player(pname)
        self.right_tabs.setCurrentIndex(0)

    # ========== 工具 ==========
    def _copy_overview(self, item):
        lines = []
        for i in range(item.childCount()):
            c = item.child(i)
            lines.append(f"{c.text(0).strip()}: {c.text(1)}")
        self._copy_text("\n".join(lines))

    def _copy_subtree(self, item):
        lines = []
        for i in range(item.childCount()):
            c = item.child(i)
            lines.append(
                " | ".join(c.text(j) for j in range(c.columnCount()) if c.text(j))
            )
        self._copy_text("\n".join(lines))

    def _copy_row(self, item):
        parts = [item.text(j) for j in range(item.columnCount()) if item.text(j)]
        self._copy_text(" | ".join(parts))

    def _open_map(self, map_name):
        if not map_name:
            return
        url = MAP_WEB_BASE + quote(map_name, safe="!$&'()*+,;=:@")
        QDesktopServices.openUrl(QUrl(url))
        self.status_label.setText(f"已打开地图页面: {map_name}")

    def _copy_text(self, text):
        QApplication.clipboard().setText(text)
        self.status_label.setText(
            f"已复制: {text[:40]}{'...' if len(text) > 40 else ''}"
        )

    def _copy_from_detail_at(self, pos):
        """详情面板点击复制：点 #RRGGBB 复制色值，点「皮肤:」后的名字复制皮肤名"""
        cur = self.detail.cursorForPosition(pos)
        text = cur.block().text()
        col = cur.positionInBlock()

        # 1) 落在 #RRGGBB 上 → 复制该色值
        hexchars = "0123456789abcdefABCDEF"
        i = 0
        while True:
            i = text.find("#", i)
            if i < 0:
                break
            token = text[i : i + 7]
            if len(token) == 7 and all(ch in hexchars for ch in token[1:]):
                if i <= col <= i + 7:
                    self._copy_text(token.upper())
                    return True
                i += 7
            else:
                i += 1

        # 2) 落在「皮肤: xxx」的值上 → 复制皮肤名
        if text.startswith("皮肤:") and col >= len("皮肤:"):
            name = text[len("皮肤:") :].strip()
            name = name.replace("⭐ 已收藏", "").strip()
            if name and name != "默认":
                self._copy_text(name)
                return True
        return False

    # ========== 搜索 ==========
    def _on_search(self):
        kw = self.search_edit.text().strip().lower()
        if not kw:
            self.status_label.setText("请输入搜索内容")
            return
        self._search_keyword = kw
        self._search_matches = []
        self._search_index = -1
        self._search_tree_version = self._tree_version

        def walk(item):
            t0 = item.text(0).lower()
            t1 = item.text(1).lower()
            t5 = item.text(5).lower()
            if kw in t0 or kw in t1 or kw in t5:
                self._search_matches.append(item)
            for i in range(item.childCount()):
                walk(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i))
        self._goto_next_match()

    def _on_search_next(self):
        if not self._search_matches or self._search_tree_version != self._tree_version:
            self._on_search()
            return
        self._goto_next_match()

    def _goto_next_match(self):
        if not self._search_matches:
            self.status_label.setText(f"未找到包含 “{self._search_keyword}” 的节点")
            return
        self._search_index = (self._search_index + 1) % len(self._search_matches)
        item = self._search_matches[self._search_index]
        parent = item.parent()
        while parent:
            parent.setExpanded(True)
            parent = parent.parent()
        self.tree.setCurrentItem(item)
        self.tree.scrollToItem(item, QTreeWidget.PositionAtCenter)
        self.status_label.setText(
            f"匹配 {self._search_index + 1}/{len(self._search_matches)}: "
            f"{item.text(0).strip()}"
        )

    # ========== 延迟测量 ==========
    def _start_ping(self):
        if self._ping_running:
            if hasattr(self, "ping_worker") and self.ping_worker:
                self.ping_worker.cancel()
                self.status_label.setText("正在取消测量...")
            return
        addresses = []
        for srv in self.servers_data.get("servers", []):
            addrs = srv.get("addresses", [])
            if addrs:
                addresses.append(addrs[0])
        if not addresses:
            self.status_label.setText("没有可测量的服务器地址")
            return
        self._ping_running = True
        if hasattr(self, "ping_btn"):
            self.ping_btn.setText("取消测量")
        self.status_label.setText(f"测量 0/{len(addresses)} ...")
        self.ping_worker = PingWorker(addresses, timeout=1.2, workers=40)
        self.ping_worker.ping_result.connect(self._on_ping_result)
        self.ping_worker.progress.connect(self._on_ping_progress)
        self.ping_worker.finished_all.connect(self._on_ping_finished)
        self.ping_worker.start()

    def _on_ping_result(self, address, ms):
        self.server_ping[address] = ms

    def _on_ping_progress(self, done, total):
        self.status_label.setText(f"测量 {done}/{total} ...")

    def _on_ping_finished(self):
        self._ping_running = False
        if hasattr(self, "ping_btn"):
            self.ping_btn.setText("测延迟")
        self.status_label.setText("延迟测量完成")
        if self._sort_mode == "latency":
            self._refresh_server_tree()
        else:
            self._update_latency_column()

    def _update_latency_column(self):
        def walk(item):
            key = item.data(0, Qt.UserRole)
            if key and key.startswith("ADDR:"):
                addr = key[5:]
                ms = self.server_ping.get(addr, None)
                item.setText(
                    5, f"{ms:.0f} ms" if ms and ms > 0 else ("超时" if ms == -1 else "")
                )
            for i in range(item.childCount()):
                walk(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i))


    def _find_ptree_item_by_key(self, key):
        """在右侧档案树里按 UserRole key 查找节点"""
        if not key:
            return None

        def walk(it):
            if it.data(0, Qt.UserRole) == key:
                return it
            for i in range(it.childCount()):
                r = walk(it.child(i))
                if r is not None:
                    return r
            return None

        for i in range(self.player_tree.topLevelItemCount()):
            r = walk(self.player_tree.topLevelItem(i))
            if r is not None:
                return r
        return None




    def _build_profile_tree_model(self, pd):
        """把玩家数据显示结构转换成档案树模型；同 key 节点会被原地复用"""
        models = []
        types = pd.get("types") or {}

        type_map_counts = {}
        total_finished = 0
        for type_name, type_data in types.items():
            maps = type_data.get("maps", {}) or {}
            finished = {
                k: v
                for k, v in maps.items()
                if isinstance(v, dict) and v.get("finishes", 0) > 0
            }
            type_map_counts[type_name] = len(finished)
            total_finished += len(finished)

        # ---------- 总览 ----------
        points = pd.get("points", {})
        ov_children = []

        def add_ov(label, value):
            ov_children.append({
                "key": f"overview:{label}",
                "texts": [f"  {label}", str(value), "", ""],
            })

        add_ov("总排名", points.get("rank"))
        add_ov("总分数", points.get("points"))
        add_ov("可获得最大分数", points.get("total"))
        add_ov("已完成地图总数", f"{total_finished} 张")
        add_ov("常用服务器", pd.get("favorite_server", {}).get("server", "?"))

        if pd.get("hours_played_past_365_days"):
            add_ov("近一年时长", f"{pd.get('hours_played_past_365_days')} 小时")
        if pd.get("deleted_ranks"):
            add_ov("被删除记录", f"{len(pd['deleted_ranks'])} 条")

        ff = pd.get("first_finish", {})
        if ff:
            ts = datetime.fromtimestamp(ff.get("timestamp", 0)).strftime("%Y-%m-%d")
            add_ov(
                "首次完成",
                f"{unescape_map_name(ff.get('map', '?'))}  "
                f"{self._fmt_time(ff.get('time', 0))}  ({ts})",
            )

        models.append({
            "key": "overview",
            "texts": ["📊 总览", "", "", ""],
            "expanded": True,
            "children": ov_children,
        })

        # ---------- 时间维度 ----------
        tn_children = []
        for label, key in [
            ("上周", "points_last_week"),
            ("上月", "points_last_month"),
            ("去年", "points_last_year"),
        ]:
            d = pd.get(key, {}) or {}
            tn_children.append({
                "key": f"time:{key}",
                "texts": [
                    f"  {label}",
                    f"排名 {d.get('rank', '?')}",
                    f"分数 {d.get('points', '?')}",
                    "",
                ],
            })
        models.append({
            "key": "time",
            "texts": ["📅 时间维度", "", "", ""],
            "expanded": False,
            "children": tn_children,
        })

        # ---------- 活跃度 ----------
        act = pd.get("activity") or []
        if act:
            by_month = {}
            for row in act:
                d = str(row.get("date") or "")
                h = float(row.get("hours_played") or 0)
                if len(d) >= 7:
                    by_month[d[:7]] = by_month.get(d[:7], 0.0) + h

            an_children = []
            for ym in sorted(by_month)[-12:]:
                an_children.append({
                    "key": f"activity:{ym}",
                    "texts": [f"  {ym}", f"{by_month[ym]:.0f} 小时", "", ""],
                })

            total365 = pd.get("hours_played_past_365_days")
            if total365:
                an_children.append({
                    "key": "activity:365",
                    "texts": ["  近 365 天", f"{total365} 小时", "", ""],
                })

            models.append({
                "key": "activity",
                "texts": ["📈 活跃度", "", "", ""],
                "expanded": False,
                "children": an_children,
            })

        # ---------- 被删除记录 ----------
        dr = pd.get("deleted_ranks") or []
        if dr:
            dn_children = []
            for idx, r in enumerate(dr[:100]):
                ts = datetime.fromtimestamp(
                    float(r.get("timestamp") or 0)
                ).strftime("%Y-%m-%d")
                dt = datetime.fromtimestamp(
                    float(r.get("deleted_at") or 0)
                ).strftime("%Y-%m-%d")
                dn_children.append({
                    "key": f"deleted:{idx}",
                    "texts": [
                        f"  {unescape_map_name(r.get('map', '?'))}",
                        self._fmt_time(r.get("time")),
                        f"完成 {ts}",
                        f"删除 {dt}",
                    ],
                })
            models.append({
                "key": "deleted",
                "texts": ["🗑 被删除记录", "", "", ""],
                "expanded": False,
                "children": dn_children,
            })

        # ---------- 类型 / 地图 ----------
        for type_name, type_data in types.items():
            tp = type_data.get("points") or {}
            count = type_map_counts.get(type_name, 0)
            t_children = []

            maps = type_data.get("maps", {}) or {}
            finished = {
                k: v
                for k, v in maps.items()
                if isinstance(v, dict) and v.get("finishes", 0) > 0
            }

            for map_key, md in sorted(
                finished.items(), key=lambda x: -x[1].get("points", 0)
            ):
                map_name = unescape_map_name(map_key)
                tip = map_tooltip(map_name, map_meta_memory.get(map_name))
                if md.get("total_finishes"):
                    tip += f"\n全服完成: {md['total_finishes']} 次"
                if md.get("first_finish"):
                    ft = datetime.fromtimestamp(
                        float(md["first_finish"])
                    ).strftime("%Y-%m-%d")
                    tip += f"\n你的首次完成: {ft}"
                if md.get("team_rank"):
                    tip += f"\n团队排名: {md['team_rank']}"

                t_children.append({
                    "key": f"map:{map_name}",
                    "texts": [
                        f"  {map_name}",
                        f"排名 {md.get('rank', '?')}",
                        f"分数 {md.get('points', '?')}",
                        f"{md.get('finishes', 0)} 次完成 · "
                        f"{self._fmt_time(md.get('time', 0))}",
                    ],
                    "tooltips": {0: tip},
                })

            models.append({
                "key": f"type:{type_name}",
                "texts": [
                    f"🎮 {type_label(type_name)}",
                    f"排名 {tp.get('rank', '?')}",
                    f"分数 {tp.get('points', '?')} / 最大 {tp.get('total', '?')}",
                    f"已完成 {count} 张地图",
                ],
                "expanded": False,
                "tooltips": {
                    0: type_tooltip(type_name),
                    2: f"当前获得 {tp.get('points', '?')} 分 / "
                       f"可获得最大 {tp.get('total', '?')} 分",
                    3: f"该类型下已完成 {count} 张地图",
                },
                "children": t_children,
            })

        # ---------- 最近完成 ----------
        rc_children = []
        for idx, f in enumerate(pd.get("last_finishes", []) or []):
            ts = datetime.fromtimestamp(f.get("timestamp", 0)).strftime(
                "%m-%d %H:%M"
            )
            mname = unescape_map_name(f.get("map", "?"))
            rc_children.append({
                # #idx 只用于区分同一地图多次完成；显示/查找时会被截掉
                "key": f"map:{mname}#{idx}",
                "texts": [
                    f"  {mname}",
                    f.get("type", ""),
                    self._fmt_time(f.get("time", 0)),
                    f"{f.get('country', '')}  {ts}",
                ],
            })
        models.append({
            "key": "recent",
            "texts": ["🕒 最近完成", "", "", ""],
            "expanded": False,
            "children": rc_children,
        })

        # ---------- 常用伙伴 ----------
        pt_children = []
        for idx, p in enumerate(pd.get("favorite_partners", []) or []):
            pt_children.append({
                "key": f"partner:{idx}:{p.get('name', '?')}",
                "texts": [
                    f"  {p.get('name', '?')}",
                    f"{p.get('finishes', 0)} 次",
                    "",
                    "",
                ],
            })
        models.append({
            "key": "partners",
            "texts": ["🤝 常用伙伴", "", "", ""],
            "expanded": False,
            "children": pt_children,
        })

        return models



    def _sync_profile_nodes(self, parent, desired):
        """按 key 原地同步档案树节点，不 clear、不重建整棵树"""
        is_tree = isinstance(parent, QTreeWidget)
        count = (
            parent.topLevelItemCount() if is_tree else parent.childCount()
        )

        def get_child(i):
            return parent.topLevelItem(i) if is_tree else parent.child(i)

        existing = {}
        for i in range(count):
            ch = get_child(i)
            k = ch.data(0, Qt.UserRole)
            if k:
                existing[k] = ch

        want = {n["key"] for n in desired}

        # 删除不再需要的节点
        for i in range(count - 1, -1, -1):
            ch = get_child(i)
            k = ch.data(0, Qt.UserRole)
            if k not in want:
                if is_tree:
                    parent.takeTopLevelItem(i)
                else:
                    parent.takeChild(i)
                if k:
                    existing.pop(k, None)

        # 按目标顺序更新 / 新建 / 移动
        for idx, node in enumerate(desired):
            key = node["key"]
            it = existing.get(key)

            if it is None:
                it = QTreeWidgetItem(node.get("texts", ["", "", "", ""]))
                it.setData(0, Qt.UserRole, key)

                if is_tree:
                    parent.insertTopLevelItem(idx, it)
                else:
                    parent.insertChild(idx, it)

                if node.get("expanded"):
                    it.setExpanded(True)
            else:
                for col, text in enumerate(node.get("texts", [])):
                    if it.text(col) != text:
                        it.setText(col, text)

                cur = (
                    parent.indexOfTopLevelItem(it)
                    if is_tree
                    else parent.indexOfChild(it)
                )
                if cur != idx:
                    if is_tree:
                        parent.takeTopLevelItem(cur)
                        parent.insertTopLevelItem(idx, it)
                    else:
                        parent.takeChild(cur)
                        parent.insertChild(idx, it)

            for col, tip in (node.get("tooltips") or {}).items():
                if it.toolTip(col) != tip:
                    it.setToolTip(col, tip)

            children = node.get("children") or []
            if children:
                self._sync_profile_nodes(it, children)
            elif it.childCount():
                it.takeChildren()



    def _collect_ptree_map_items(self):
        """同步后重建 map 名称 → 档案树节点 的索引"""
        self._ptree_items.clear()

        def walk(it):
            k = it.data(0, Qt.UserRole) or ""
            if isinstance(k, str) and k.startswith("map:"):
                name = k[4:].split("#", 1)[0]
                self._ptree_items.setdefault(name, []).append(it)
            for i in range(it.childCount()):
                walk(it.child(i))

        for i in range(self.player_tree.topLevelItemCount()):
            walk(self.player_tree.topLevelItem(i))




    # ========== 档案树 ==========
    def _refresh_player_tree(self):
        pd = self.player_data
        desired = self._build_profile_tree_model(pd) if pd else []

        self.player_tree.setUpdatesEnabled(False)
        self.player_tree.viewport().setUpdatesEnabled(False)
        self.player_tree.setAnimated(False)
        self.player_tree.blockSignals(True)
        try:
            self._sync_profile_nodes(self.player_tree, desired)
            self._collect_ptree_map_items()
        finally:
            self.player_tree.blockSignals(False)
            self.player_tree.setAnimated(
                bool(self.settings.get("tree_animated", True))
            )
            self.player_tree.viewport().setUpdatesEnabled(True)
            self.player_tree.setUpdatesEnabled(True)

        self._ptree_search_reset()
        self._apply_ptree_sort()
        self._enqueue_expanded_ptree_thumbs()





    def _on_player_tree_expanded(self, item):
        """展开类型节点时，把该组地图排到 PRIO_NEAR（比后台批量优先）"""
        for i in range(item.childCount()):
            k = item.child(i).data(0, Qt.UserRole) or ""
            if isinstance(k, str) and k.startswith("map:"):
                name = k[4:].split("#", 1)[0]
                if self._icon_from_cache(name) is None:
                    self._request_thumb(name, priority=PRIO_NEAR)
        self._pending_scan.start()

    def _enqueue_expanded_ptree_thumbs(self):
        """重建树后，已经处于展开状态的节点补一次入队"""

        def walk(it):
            if it.isExpanded():
                self._on_player_tree_expanded(it)
            for i in range(it.childCount()):
                walk(it.child(i))

        for i in range(self.player_tree.topLevelItemCount()):
            walk(self.player_tree.topLevelItem(i))

    # ---------- 档案搜索 / 排序 ----------
    def _ptree_search_reset(self, *_):
        self._ptree_search_hits = []
        self._ptree_search_idx = -1
        self._ptree_search_keyword = ""

    def _ptree_search_next(self):
        kw = self.ptree_search.text().strip().lower()
        if not kw:
            return

        def alive(it):
            try:
                it.text(0)
                return True
            except RuntimeError:
                return False

        need_rebuild = (
            not self._ptree_search_hits
            or self._ptree_search_keyword != kw
            or not all(alive(it) for it in self._ptree_search_hits)
        )
        if need_rebuild:
            hits = []

            def walk(it):
                try:
                    text = " ".join(it.text(c) for c in range(4)).lower()
                except RuntimeError:
                    return
                if kw in text:
                    hits.append(it)
                for i in range(it.childCount()):
                    walk(it.child(i))

            for i in range(self.player_tree.topLevelItemCount()):
                walk(self.player_tree.topLevelItem(i))
            self._ptree_search_hits = hits
            self._ptree_search_idx = -1
            self._ptree_search_keyword = kw

        if not self._ptree_search_hits:
            self.status_label.setText(f"档案中未找到：{kw}")
            return

        self._ptree_search_idx = (self._ptree_search_idx + 1) % len(
            self._ptree_search_hits
        )
        it = self._ptree_search_hits[self._ptree_search_idx]

        try:
            p = it.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
            self.player_tree.setCurrentItem(it)
            self.player_tree.scrollToItem(it, QTreeWidget.PositionAtCenter)
            label = it.text(0).strip()
        except RuntimeError:
            # 极少数情况下缓存刚失效：重建后重来一次
            self._ptree_search_reset()
            self._ptree_search_next()
            return

        self.status_label.setText(
            f"档案匹配 {self._ptree_search_idx + 1}/"
            f"{len(self._ptree_search_hits)}：{label}"
        )

    def _on_ptree_sort_changed(self, *_):
        self._apply_ptree_sort()

    @staticmethod
    def _num_after(text, prefix=""):
        t = str(text or "")
        if prefix:
            t = t.replace(prefix, "")
        m = re.search(r"-?\d+(?:\.\d+)?", t)
        return float(m.group()) if m else 0.0

    def _apply_ptree_sort(self):
        if not hasattr(self, "ptree_sort_combo"):
            return
        mode = self.ptree_sort_combo.currentData() or "default"
        if mode == "default":
            return

        # 外层可能已经 setUpdatesEnabled(False)，这里只恢复到自己进来时的状态
        was_updating = self.player_tree.updatesEnabled()
        if was_updating:
            self.player_tree.setUpdatesEnabled(False)
        try:
            for i in range(self.player_tree.topLevelItemCount()):
                top = self.player_tree.topLevelItem(i)
                if top.childCount() < 2:
                    continue

                old_kids = [top.child(j) for j in range(top.childCount())]
                kids = list(old_kids)

                if mode == "name":
                    kids.sort(key=lambda it: it.text(0).strip().lower())
                elif mode == "rank":
                    kids.sort(key=lambda it: self._num_after(it.text(1), "排名"))
                elif mode == "points":
                    kids.sort(key=lambda it: -self._num_after(it.text(2), "分数"))
                elif mode == "finishes":
                    kids.sort(key=lambda it: -self._num_after(it.text(3)))
                else:
                    continue

                # 顺序没变就完全不动，避免 takeChildren/addChildren 造成闪烁
                if kids == old_kids:
                    continue

                top.takeChildren()
                top.addChildren(kids)
        finally:
            if was_updating:
                self.player_tree.setUpdatesEnabled(True)


    @staticmethod
    def _fmt_time(sec):
        """123.45   -> 123.45秒 (2分3.45秒)
        3725.5    -> 3725.50秒 (1小时2分5.50秒)
        """
        try:
            s = float(sec or 0.0)
        except (TypeError, ValueError):
            s = 0.0
        if s < 0:
            s = 0.0

        h = int(s // 3600)
        m = int((s % 3600) // 60)
        r = s % 60

        if h:
            return f"{s:.2f}秒 ({h}小时{m}分{r:.2f}秒)"
        if m:
            return f"{s:.2f}秒 ({m}分{r:.2f}秒)"
        return f"{s:.2f}秒"


    @staticmethod
    def _row(parent, label, value):
        parent.addChild(QTreeWidgetItem([f"  {label}", str(value), "", ""]))

    # ========== 详情 ==========
    def _on_selection_changed(self):
        item = self.tree.currentItem()
        if not item:
            self.detail.clear()
            return
        payload = item.data(0, Qt.UserRole + 1)
        if not payload:
            self.detail.clear()
            return
        if payload.get("type") == "player":
            self._show_player_detail(payload)
        else:
            self._show_server_detail(payload)

    def _show_server_detail(self, payload):
        info = payload["info"]
        address = payload.get("address", "")
        mi = info.get("map", {})
        msize = mi.get("size") if isinstance(mi, dict) else None
        msha = (mi.get("sha256") or "")[:8] if isinstance(mi, dict) else ""
        murl = mi.get("url") if isinstance(mi, dict) else ""
        map_name = mi.get("name", "?") if isinstance(mi, dict) else "?"
        ms = self.server_ping.get(address, None)
        lat = f"{ms:.0f} ms" if ms and ms > 0 else ("超时" if ms == -1 else "未测量")
        fav_map = " ⭐ 已收藏" if map_name in self.fav_maps else ""

        lines = [
            f"服务器: {info.get('name', '?')}",
            f"地址: {address or '?'}",
            f"延迟: {lat}",
            f"类型: {info.get('game_type', '?')}",
            f"地图: {map_name}{fav_map}",
            f"版本: {info.get('version', '?')}",
            f"最大客户端: {info.get('max_clients', '?')}",
            f"最大玩家: {info.get('max_players', '?')}",
            f"需要登录: {info.get('requires_login', False)}",
            f"有密码: {info.get('passworded', False)}",
            f"地区: {payload.get('location') or '—'}  社区: {payload.get('community') or '—'}",
            f"计分方式: {info.get('client_score_kind') or '—'}",
            "",
            "提示：右键可收藏地图、打开地图、复制信息",
            "",
            "玩家列表:",
            f"地图文件: {msize / 1048576:.1f} MB" if msize else "地图文件: —",
            f"地图校验: {msha or '—'}",
            f"下载直链: {murl or '—'}",
        ]
        for c in info.get("clients", []):
            if isinstance(c, dict) and c.get("is_player"):
                mark = " ⭐" if c.get("name") in self.fav_players else ""
                lines.append(
                    f"  {c.get('name', '?')}{mark}  |  分数 {c.get('score', 0)}  |  Team {c.get('team', 0)}"
                )
        self.detail.setPlainText("\n".join(lines))

        # 清掉上一次（玩家详情 HTML）残留的字符格式，避免服务器信息整篇继承蓝色/白色
        cur = QTextCursor(self.detail.document())
        cur.select(QTextCursor.Document)
        fmt = QTextCharFormat()
        fmt.setForeground(self.detail.palette().color(QPalette.Text))
        cur.setCharFormat(fmt)

    def _show_player_detail(self, payload):
        cli = payload["data"]
        info = payload["server"]
        address = payload.get("address", "")
        ms = self.server_ping.get(address, None)
        lat = f"{ms:.0f} ms" if ms and ms > 0 else ("超时" if ms == -1 else "未测量")
        pname = cli.get("name", "?")
        fav = " ⭐ 已收藏" if pname in self.fav_players else ""
        s_name, s_body, s_feet = skin_loader.skin_summary(cli.get("skin"))

        lines = [
            f"玩家: {pname}{fav}",
            f"所在服务器: {info.get('name', '?')}",
            f"服务器地址: {address or '?'}",
            f"服务器延迟: {lat}",
            f"分数: {cli.get('score', 0)}",
            f"队伍: {cli.get('team', 0)}",
            f"国家: {cli.get('country', '?')}",
            f"战队: {(cli.get('clan') or '').strip() or '—'}",
            f"皮肤: {s_name or '默认'}",
            f"配色: 身体 {s_body.name().upper() if s_body else '默认'} / "
            f"脚 {s_feet.name().upper() if s_feet else '默认'}",
            f"AFK: {'挂机' if cli.get('afk') else '否'}",
            "",
            "提示：右键可操作；点击皮肤名或 #颜色值 可复制",
        ]
        pal = self.detail.palette()
        base_c = pal.color(QPalette.Text)
        bg_c = pal.color(QPalette.Base)
        lb = 0.299 * base_c.red() + 0.587 * base_c.green() + 0.114 * base_c.blue()
        lg = 0.299 * bg_c.red() + 0.587 * bg_c.green() + 0.114 * bg_c.blue()
        if abs(lb - lg) < 50:
            base_c = QColor("#FFFFFF") if lg < 128 else QColor("#000000")
        base = base_c.name()

        parts = [
            '<div style="margin:0;">' + self._decorate_line_html(ln) + "</div>"
            for ln in lines
        ]
        _f = self.detail.font()
        _fam = (_f.family() or "Consolas").replace("'", "")
        _fsize = _f.pointSize() if _f.pointSize() > 0 else 10
        self.detail.setHtml(
            f"<div style=\"font-family:'{_fam}', monospace; "
            f'font-size:{_fsize}pt; color:{base};">' + "".join(parts) + "</div>"
        )

    @staticmethod
    def _esc_html(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _decorate_line_html(self, line):
        """单行 HTML：#RRGGBB 的背景色 = 该颜色；皮肤名蓝色下划线"""
        hexchars = "0123456789abcdefABCDEF"
        safe = self._esc_html(line)

        out = []
        i = 0
        while True:
            j = safe.find("#", i)
            if j < 0:
                out.append(safe[i:])
                break
            token = safe[j : j + 7]
            if len(token) == 7 and all(ch in hexchars for ch in token[1:]):
                c = QColor(token)
                bright = (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) > 140
                fg = "#000000" if bright else "#FFFFFF"
                out.append(safe[i:j])
                out.append(
                    f'<span style="background-color:{token.upper()}; color:{fg}; '
                    f'text-decoration:underline;">{token.upper()}</span>'
                )
                i = j + 7
            else:
                out.append(safe[i : j + 1])
                i = j + 1

        html_line = "".join(out)

        # 皮肤名单独重排：避免和颜色 span 混在一起
        if line.startswith("皮肤:"):
            val = line[len("皮肤:") :]
            name = val.strip()
            if name and name != "默认":
                lead = len(val) - len(val.lstrip())
                html_line = (
                    "皮肤:"
                    + "&nbsp;" * lead
                    + '<span style="color:#3DAEE9; text-decoration:underline;">'
                    + self._esc_html(name)
                    + "</span>"
                )
        return html_line

    # ========== 地图元数据 / 缩略图回调 ==========
    def _on_meta_ready(self, map_name, meta):
        text = self._map_cell_text(map_name, meta)
        tip = map_tooltip(map_name, meta)
        non_ddnet = not (meta or {}).get("type")
        for item in self._map_items.get(map_name, []):
            try:
                item.setText(1, text)
                item.setToolTip(1, tip)
                if non_ddnet:
                    self._apply_non_ddnet_style(item)
            except RuntimeError:
                pass

    def _on_meta_failed(self, map_name):
        pass

    # ========== 可见区域懒加载 ==========
    def _init_loading_asset(self):
        if os.path.exists(LOADING_GIF):
            movie = QMovie(LOADING_GIF)
            if movie.isValid():
                movie.setCacheMode(QMovie.CacheAll)  # 先把帧都读进内存，动画更顺
                movie.jumpToFrame(0)  # ← PyQt5 用这个，不是 jumpToFirstFrame
                pix = movie.currentPixmap()
                if not pix.isNull():
                    self._loading_movie = movie
                    self._loading_pix = pix

        if self._loading_pix is None or self._loading_pix.isNull():
            self._loading_pix = self._make_placeholder("加载中…", "#2b2b2b")
        self._loading_icon = QIcon(self._loading_pix)
        self._broken_icon = QIcon(self._make_placeholder("无图", "#3a2020"))

    def _make_placeholder(self, text, bg):
        pm = QPixmap(160, 120)
        pm.fill(QColor(bg))
        p = QPainter(pm)
        p.setPen(QColor("#9a9a9a"))
        p.setFont(QFont("Microsoft YaHei", 10))
        p.drawText(pm.rect(), Qt.AlignCenter, text)
        p.end()
        return pm

    def _on_any_scroll(self, *args):
        self._pending_scan.start()

    def _iter_items(self, tree):
        stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            if it is None:
                continue
            yield it
            for i in range(it.childCount()):
                stack.append(it.child(i))

    def _iter_visible_items(self, tree):
        """只遍历当前视口内的行（含已展开子项），折叠的子树不会被访问。"""
        if tree.topLevelItemCount() == 0:
            return
        vp = tree.viewport().rect()
        if vp.isEmpty():
            return

        idx = tree.indexAt(vp.topLeft() + QPoint(1, 1))
        if not idx.isValid():
            for i in range(tree.topLevelItemCount()):
                it = tree.topLevelItem(i)
                if tree.visualItemRect(it).isValid():
                    idx = tree.indexFromItem(it)
                    break
        if not idx.isValid():
            return

        bottom = vp.bottom()
        guard = 0
        while idx.isValid() and guard < 2000:
            guard += 1
            item = tree.itemFromIndex(idx)
            if item is None:
                break
            rect = tree.visualItemRect(item)
            if rect.isValid() and rect.top() > bottom:
                break
            yield item
            idx = tree.indexBelow(idx)

    @staticmethod
    def _item_map_name(item):
        name = item.data(0, Qt.UserRole + 2) or ""
        if name:
            return name
        k = item.data(0, Qt.UserRole) or ""
        if isinstance(k, str) and k.startswith("map:"):
            return k[4:].split("#", 1)[0]
        return ""

    def _request_thumb(self, name, priority=PRIO_BULK):
        """同一条地图只发一次请求；本地已有图直接跳过"""
        self._thumb_requested.add(name)
        p = thumb_path(name)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            return          # 本地缓存命中，_icon_from_cache 会直接读取，不必入队
        self.crawler.enqueue_thumb(name, priority=priority)

    def _apply_skin_icons(self, tree):
        if not tree.isVisible():
            return
        for item in self._iter_visible_items(tree):
            key = item.data(0, Qt.UserRole)  # 便宜的字符串判断
            if not (isinstance(key, str) and "|PLAYER|" in key):
                continue
            payload = item.data(0, Qt.UserRole + 1)  # 只有玩家行才取 dict
            if not isinstance(payload, dict):
                continue
            icon = self._skin_icon_for(payload.get("data") or {})
            if icon is None:
                continue
            try:
                if item.icon(0).cacheKey() != icon.cacheKey():
                    item.setIcon(0, icon)
            except RuntimeError:
                continue

    def _skin_icon_for(self, cli):
        name, body, feet = skin_loader.skin_summary(cli.get("skin"))
        if not name:
            return self._make_skin_missing_icon()

        key = (
            name,
            body.rgba() if body else -1,
            feet.rgba() if feet else -1,
        )
        icon = self._skin_icons.get(key)
        if icon is not None:
            return icon

        path = skin_loader.find_skin(self._skin_dir(), name)
        if not path:
            return self._make_skin_missing_icon()

        h = max(
            20,
            int(
                round(
                    int(self.settings.get("skin_thumb_size", 48))
                    * getattr(self, "_ui_scale_factor", 1.0)
                )
            ),
        )
        pm = tee_render.render_static_pixmap(path, h, body_color=body, feet_color=feet)
        icon = QIcon(pm)
        self._skin_icons[key] = icon
        return icon

    def _make_skin_missing_icon(self):
        key = "_skin_missing"
        icon = self._skin_icons.get(key)
        if icon is not None:
            return icon
        sz = self.player_tree.iconSize()
        w = max(24, sz.width())
        h = max(18, sz.height())
        pm = QPixmap(w, h)
        pm.fill(QColor("#3a2020"))
        p = QPainter(pm)
        p.setPen(QColor("#e0b0b0"))
        f = QFont("Microsoft YaHei", 8)
        p.setFont(f)
        p.drawText(pm.rect(), Qt.AlignCenter, "未找到皮肤")
        p.end()
        icon = QIcon(pm)
        self._skin_icons[key] = icon
        return icon

    def _apply_visible_icons(self):
        self._visible_pending = []
        self._apply_visible_in(self.tree, 1)
        self._apply_visible_in(self.player_tree, 0)
        self._apply_skin_icons(self.tree)

    def _apply_visible_in(self, tree, col):
        if not tree.isVisible():
            return

        only_visible = bool(self.settings.get("visible_only", True))
        items = (
            self._iter_visible_items(tree) if only_visible else self._iter_items(tree)
        )

        for item in items:
            name = self._item_map_name(item)
            if not name:
                continue

            icon = self._icon_from_cache(name)
            if icon is None:
                if name in self._broken_thumbs:
                    icon = self._broken_icon
                else:
                    icon = self._loading_icon
                    self._visible_pending.append((tree, item, col))
                    self._request_thumb(name, priority=PRIO_VISIBLE)

            try:
                if item.icon(col).cacheKey() != icon.cacheKey():
                    item.setIcon(col, icon)
            except RuntimeError:
                pass

    def _tick_loading(self):
        """只推进视口内 loading 行的动画帧"""
        if not self._visible_pending:
            return
        if self._loading_movie is not None:
            self._loading_movie.jumpToNextFrame()
            pm = self._loading_movie.currentPixmap()
            if not pm.isNull():
                self._loading_icon = QIcon(pm)
        alive = []
        for tree, item, col in self._visible_pending:
            try:
                name = self._item_map_name(item)
                if name in self._broken_thumbs:
                    item.setIcon(col, self._broken_icon)
                    continue
                item.setIcon(col, self._loading_icon)
                alive.append((tree, item, col))
            except RuntimeError:
                pass
        self._visible_pending = alive

    def _icon_from_cache(self, map_name):
        """本地有图就立刻返回 QIcon，不等爬虫队列"""
        icon = self._thumb_icons.get(map_name)
        if icon is not None:
            return icon
        p = thumb_path(map_name)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            icon = QIcon(p)  # 延迟解码：只解码可见行
            self._thumb_icons[map_name] = icon
            return icon
        return None

    def _on_thumb_ready(self, map_name, payload):
        if isinstance(payload, str):
            pix = QPixmap(payload)
        else:
            pix = QPixmap.fromImage(payload)
        if pix.isNull():
            # 缓存里的坏文件（0 字节 / 错误页）删掉，下次可重下
            if isinstance(payload, str):
                try:
                    os.remove(payload)
                except OSError:
                    pass
            self._broken_thumbs.add(map_name)
            self._thumb_requested.discard(map_name)
            self._pending_scan.start()
            return

        self._broken_thumbs.discard(map_name)

        self._thumb_icons[map_name] = QIcon(pix)
        self._thumb_cache[map_name] = pix
        # 不遍历全树 setIcon，只让可见区重刷一次
        self._pending_scan.start()

    def _on_thumb_failed(self, map_name):
        self._broken_thumbs.add(map_name)
        self._thumb_requested.discard(map_name)
        self._pending_scan.start()  # 关键：让可见区重算，换成“无图”

    def _open_crawl_monitor(self):
        dlg = getattr(self, "_crawl_monitor", None)
        if dlg is None:
            self._crawl_monitor = CrawlMonitorDialog(self.crawler, self)
        else:
            self._crawl_monitor.crawler = self.crawler
        self._crawl_monitor.show()
        self._crawl_monitor.raise_()
        self._crawl_monitor.activateWindow()

    def _on_crawler_queue(self, pending):
        if pending > 0:
            self.crawler_status_label.setText(f"🐢 爬取队列: {pending} 个任务")
        else:
            self.crawler_status_label.setText("✅ 爬取队列空闲")

    # ========== 双击地图列 ==========
    def _on_tree_double_clicked(self, item, column):
        payload = item.data(0, Qt.UserRole + 1)
        if not payload:
            return

        # 双击玩家行：跳到右侧对应档案
        if payload.get("type") == "player":
            pname = (payload.get("data") or {}).get("name", "")
            if pname:
                self._switch_player(pname)
            return

        if column != 1 or payload.get("type") != "server":
            return
        info = payload.get("info", {})
        mi = info.get("map", {})
        map_name = mi.get("name", "") if isinstance(mi, dict) else ""
        if not map_name:
            return
        self._open_map(unescape_map_name(map_name))



    # ========== 托盘 ==========
    def _show_main_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason):
        # 左键单击 / 双击托盘图标：显示主窗口
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_main_window()

    def _open_settings_from_tray(self):
        self._show_main_window()
        self._open_settings()

    def _quit_app(self):
        self._really_quit = True
        try:
            if hasattr(self, "crawler") and self.crawler.isRunning():
                self.crawler.stop()
                self.crawler.wait(3000)
        except Exception:
            pass
        if hasattr(self, "tray"):
            self.tray.hide()
        QApplication.instance().quit()

    def _save_window_state(self):
        try:
            self.settings["win_geometry"] = bytes(
                self.saveGeometry().toBase64()
            ).decode("ascii")
        except Exception:
            pass
        try:
            sp = getattr(self, "main_splitter", None)
            if sp is not None:
                self.settings["splitter_state"] = bytes(
                    sp.saveState().toBase64()
                ).decode("ascii")
        except Exception:
            pass
        try:
            key, delta, value = self._capture_view(self.tree)
            self.settings["tree_top_key"] = key or ""
            self.settings["tree_top_delta"] = int(delta)
            self.settings["tree_scroll_value"] = int(value)
        except Exception:
            pass

        # 树形列宽
        try:
            self.settings["tree_column_widths"] = [
                int(self.tree.columnWidth(i))
                for i in range(self.tree.columnCount())
            ]
        except Exception:
            pass

        # 树形表头状态（列宽、列顺序、隐藏列等）
        try:
            self.settings["tree_header_state"] = bytes(
                self.tree.header().saveState().toBase64()
            ).decode("ascii")
        except Exception:
            pass

        # 三个框的分隔位置
        try:
            sp = getattr(self, "main_splitter", None)
            if sp is not None:
                self.settings["splitter_sizes"] = [int(x) for x in sp.sizes()]
        except Exception:
            pass

        # 右侧档案树列宽
        try:
            self.settings["player_tree_column_widths"] = [
                int(self.player_tree.columnWidth(i))
                for i in range(self.player_tree.columnCount())
            ]
        except Exception:
            pass

        # 右侧档案树表头状态
        try:
            self.settings["player_tree_header_state"] = bytes(
                self.player_tree.header().saveState().toBase64()
            ).decode("ascii")
        except Exception:
            pass

        # 右侧当前标签页
        try:
            self.settings["right_tab_index"] = int(self.right_tabs.currentIndex())
        except Exception:
            pass
        try:
            save_settings(SETTINGS_FILE, self.settings)
        except Exception:
            pass

    def _restore_window_state(self):
        g = self.settings.get("win_geometry")
        if g:
            try:
                self.restoreGeometry(QByteArray.fromBase64(g.encode("ascii")))
            except Exception:
                pass

        st = self.settings.get("splitter_state")
        sp = getattr(self, "main_splitter", None)
        if st and sp is not None:
            try:
                sp.restoreState(QByteArray.fromBase64(st.encode("ascii")))
            except Exception:
                pass

        # 树形表头状态
        hs = self.settings.get("tree_header_state")
        if hs:
            try:
                self.tree.header().restoreState(
                    QByteArray.fromBase64(hs.encode("ascii"))
                )
            except Exception:
                pass

        # 树形列宽
        widths = self.settings.get("tree_column_widths")
        if isinstance(widths, list):
            for i, w in enumerate(widths[: self.tree.columnCount()]):
                try:
                    self.tree.setColumnWidth(i, int(w))
                except Exception:
                    pass

        # 三个框的分隔位置
        sizes = self.settings.get("splitter_sizes")
        if isinstance(sizes, list) and sp is not None:
            try:
                sp.setSizes([int(x) for x in sizes])
            except Exception:
                pass

        # 右侧档案树表头状态
        phs = self.settings.get("player_tree_header_state")
        if phs:
            try:
                self.player_tree.header().restoreState(
                    QByteArray.fromBase64(phs.encode("ascii"))
                )
            except Exception:
                pass

        # 右侧档案树列宽
        pwidths = self.settings.get("player_tree_column_widths")
        if isinstance(pwidths, list):
            for i, w in enumerate(pwidths[: self.player_tree.columnCount()]):
                try:
                    self.player_tree.setColumnWidth(i, int(w))
                except Exception:
                    pass

        # 右侧当前标签页
        try:
            idx = int(self.settings.get("right_tab_index") or 0)
            if 0 <= idx < self.right_tabs.count():
                self.right_tabs.setCurrentIndex(idx)
        except Exception:
            pass

        self._saved_tree_top = (
            self.settings.get("tree_top_key") or "",
            int(self.settings.get("tree_top_delta") or 0),
            int(self.settings.get("tree_scroll_value") or 0),
        )
        self._tree_top_restored = False

    def _restore_saved_tree_top(self):
        if getattr(self, "_tree_top_restored", True):
            return
        key, delta, value = getattr(self, "_saved_tree_top", ("", 0, 0))
        if key or value:
            self._restore_view(self.tree, key, delta, value, self._item_map)
        self._tree_top_restored = True


    def _toggle_detail_pane(self, checked):
        self.detail.setVisible(bool(checked))
        self.settings["show_detail"] = bool(checked)
        save_settings(SETTINGS_FILE, self.settings)

    def _toggle_tree_animation(self, checked):
        enabled = bool(checked)
        self.settings["tree_animated"] = enabled
        for tv in (
            self.tree,
            self.player_tree,
            getattr(self, "fav_players_tree", None),
            getattr(self, "fav_maps_tree", None),
        ):
            if tv is not None:
                try:
                    tv.setAnimated(enabled)
                except Exception:
                    pass
        save_settings(SETTINGS_FILE, self.settings)


    # ========== 关闭窗口 ==========
    def closeEvent(self, event):
        self._save_window_state()
        try:
            if hasattr(self, "crawler") and self.crawler.isRunning():
                self.crawler.stop()
                self.crawler.wait(5000)
        except Exception:
            pass
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    # Windows 任务栏图标需要 AppUserModelID，否则可能仍显示 python.exe 图标
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "DDnetGI.App"
            )
        except Exception:
            pass

    _icon_path = os.path.join(RES_DIR, "icon_1.ico")
    if os.path.exists(_icon_path):
        app.setWindowIcon(QIcon(_icon_path))

    settings = load_settings(SETTINGS_FILE)
    theme.apply_theme(app, settings.get("theme"))  # 首次运行设置窗也带主题
    if not (settings.get("player") or "").strip():
        dlg = SettingsDialog(settings)
        if dlg.exec_() != QDialog.Accepted:
            sys.exit(0)
        settings = dlg.values()
        save_settings(SETTINGS_FILE, settings)

    win = DDNetMonitor(settings)
    win.show()
    sys.exit(app.exec_())
