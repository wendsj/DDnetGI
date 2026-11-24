# notifier.py
import collections
import itertools
import os
import subprocess
import threading
import time
from xml.sax.saxutils import escape

GROUP = "DDnetGI"
APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1BAE4E5DA}\WindowsPowerShell\v1.0\powershell.exe"

_PS_HEAD = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
    "ContentType = WindowsRuntime] | Out-Null\n"
    "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, "
    "ContentType = WindowsRuntime] | Out-Null\n"
)


def _q(s):
    return "'" + str(s).replace("'", "''") + "'"


class ToastNotifier:
    def __init__(
        self, max_toasts=5, tray=None, log_path=None, ui_func=None, show_in_app=True
    ):
        self.max_toasts = max(1, int(max_toasts))
        self.tray = tray
        self.log_path = log_path
        self.ui_func = ui_func
        self.show_in_app = bool(show_in_app)  # 应用内弹窗：始终显示
        # 应用内弹窗：func(title, message, seconds)
        self._tags = collections.deque()
        self._seq = itertools.count(1)
        self._lock = threading.Lock()
        self.last_error = ""

    def log(self, msg):
        self.last_error = msg
        if not self.log_path:
            return
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
        except Exception:
            pass

    def _new_tag(self):
        return f"ddnetgi-{int(time.time() * 1000)}-{next(self._seq)}"

    # ---------- PowerShell ----------
    def _run_ps(self, script, timeout=15, quiet=False):
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            err = r.stderr or ""
            if r.returncode != 0 and not quiet:
                if "找不到元素" not in err and "0x80070490" not in err:
                    self.log(f"powershell rc={r.returncode} err={err.strip()[:300]}")
            return r.returncode == 0, err
        except Exception as e:
            if not quiet:
                self.log(f"powershell exception: {e}")
            return False, str(e)

    def _try_powershell(self, title, message, tag):
        xml = (
            "<toast>"
            '<visual><binding template="ToastGeneric">'
            f"<text>{escape(title)}</text><text>{escape(message)}</text>"
            '</binding></visual><audio silent="true"/></toast>'
        )
        script = _PS_HEAD + (
            "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
            f"$xml.LoadXml({_q(xml)})\n"
            "$toast = New-Object Windows.UI.Notifications.ToastNotification $xml\n"
            f"$toast.Tag = {_q(tag)}\n$toast.Group = {_q(GROUP)}\n"
            "[Windows.UI.Notifications.ToastNotificationManager]"
            f"::CreateToastNotifier({_q(APP_ID)}).Show($toast)\n"
        )
        return self._run_ps(script)

    def _remove(self, tag):
        script = _PS_HEAD + (
            "[Windows.UI.Notifications.ToastNotificationManager]::History"
            f".Remove({_q(tag)}, {_q(GROUP)})\n"
        )
        self._run_ps(script, timeout=10, quiet=True)  # ← 加 quiet=True

    # ---------- winotify ----------
    def _try_winotify(self, title, message):
        try:
            from winotify import Notification
        except Exception as e:
            return False, f"winotify 不可用: {e}"
        try:
            Notification(app_id="DDnetGI", title=title, msg=message).show()
            return True, ""
        except Exception as e:
            return False, str(e)

    # ---------- 托盘气泡 ----------
    def _try_tray(self, title, message, seconds):
        if self.tray is None:
            return False, "无托盘"
        try:
            from PyQt5.QtWidgets import QSystemTrayIcon

            self.tray.showMessage(
                title,
                message,
                QSystemTrayIcon.Information,
                max(1000, int(seconds or 5) * 1000),
            )
            return True, "tray"
        except Exception as e:
            return False, str(e)

    def _try_ui(self, title, message, seconds):
        if self.ui_func is None:
            return False, "无应用内弹窗"
        try:
            self.ui_func(title, message, seconds)
            return True, "in-app"
        except Exception as e:
            return False, str(e)

    def _deliver(self, title, message, tag, seconds):
        # ① 应用内弹窗：无条件显示，保证一定能看到
        ui_ok, ui_err = False, "未启用"
        if self.show_in_app and self.ui_func is not None:
            ui_ok, ui_err = self._try_ui(title, message, seconds)

        # ② 系统通知：尽力而为，失败不影响上面的弹窗
        sys_ok, sys_err = self._try_winotify(title, message)
        if not sys_ok:
            sys_ok, sys_err = self._try_powershell(title, message, tag)
        # 注意：托盘气泡也是 GUI 调用，不能在子线程做，这里不再使用；
        # 应用内弹窗已经保证可见。

        self.log(
            f"{'OK' if (ui_ok or sys_ok) else 'FAIL'} | {title} | "
            f"inapp={ui_ok}({ui_err}) system={sys_ok}({str(sys_err)[:120]})"
        )

        # 只有系统通知成功才需要按 tag 删除；应用内弹窗自己会关
        if sys_ok and not ui_ok and seconds and int(seconds) > 0:
            t = threading.Timer(int(seconds), self._remove, args=(tag,))
            t.daemon = True
            t.start()

    def show(self, title, message, seconds=10):
        tag = self._new_tag()
        expired = []
        with self._lock:
            while len(self._tags) >= self.max_toasts:
                expired.append(self._tags.popleft())
            self._tags.append(tag)
        for t in expired:
            threading.Thread(target=self._remove, args=(t,), daemon=True).start()

        threading.Thread(
            target=self._deliver, args=(title, message, tag, seconds), daemon=True
        ).start()
        return tag
