# -*- coding: utf-8 -*-
"""tee_render.py — 移植 test_skin.py 的 Tee 装配逻辑到 PyQt5。
只保留：身体 / 脚 / 手 / 眼睛 + 朝向跟随 + 表情。"""
import os

import math
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPixmap, QPainter, QTransform, QColor, QImage


# 区域：(左, 上, 右, 下) 归一化边界 —— 注意是边界，不是宽高
REGIONS = {
    "body":          (0 / 8, 0 / 4, 3 / 8, 3 / 4),
    "body_outline":  (3 / 8, 0 / 4, 6 / 8, 3 / 4),
    "hand":          (6 / 8, 0 / 4, 7 / 8, 1 / 4),
    "hand_outline":  (7 / 8, 0 / 4, 8 / 8, 1 / 4),
    "foot":          (6 / 8, 1 / 4, 8 / 8, 2 / 4),
    "foot_outline":  (6 / 8, 2 / 4, 8 / 8, 3 / 4),
    "eye_normal":    (2 / 8, 3 / 4, 3 / 8, 4 / 4),
    "eye_angry":     (3 / 8, 3 / 4, 4 / 8, 4 / 4),
    "eye_pain":      (4 / 8, 3 / 4, 5 / 8, 4 / 4),
    "eye_happy":     (5 / 8, 3 / 4, 6 / 8, 4 / 4),
    "eye_dead":      (6 / 8, 3 / 4, 7 / 8, 4 / 4),
    "eye_surprise":  (7 / 8, 3 / 4, 8 / 8, 4 / 4),
}


EYE_ORDER = ["eye_normal", "eye_angry", "eye_pain", "eye_happy", "eye_dead", "eye_surprise"]
EYE_LABELS = {
    "eye_normal": "正常", "eye_angry": "愤怒", "eye_pain": "痛苦",
    "eye_happy": "开心", "eye_dead": "死亡", "eye_surprise": "惊讶",
}

# 单位：64x64 的 body 比例（和 test_skin.py 的 ANIM_BASE + ANIM_IDLE 一致）
BODY_OFFSET = (0.0, -4.0)
BACK_FOOT_OFFSET = (-7.0, 10.0)
FRONT_FOOT_OFFSET = (7.0, 10.0)



def _has_pixels(pm):
    if pm is None or pm.isNull():
        return False
    img = pm.toImage()
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            if img.pixelColor(x, y).alpha() > 8:
                return True
    return False




def _crop(pm, bounds):
    l, u, r, b = bounds
    W, H = pm.width(), pm.height()
    return pm.copy(QRectF(l * W, u * H, (r - l) * W, (b - u) * H).toRect())


def _scale(pm, f):
    return pm.scaled(max(1, int(pm.width() * f)),
                     max(1, int(pm.height() * f)),
                     Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _mirror(pm):
    return pm.transformed(QTransform().scale(-1, 1))


def load_skin(path):
    """返回缓存字典；失败返回 None。"""
    pm = QPixmap(path)
    if pm.isNull():
        return None
    W, H = pm.width(), pm.height()
    if W != 2 * H or W % 8 or H % 4:
        return None

    raw = {k: _crop(pm, b) for k, b in REGIONS.items()}
    cache = {"body": raw["body"], "unit": raw["body"].width()}
    cache["_key"] = os.path.abspath(path)

    # 身体轮廓（与身体同尺寸，只缓存不自调色）
    cache["body_outline"] = raw["body_outline"]

    # 手 93.75%
    cache["hand"] = _scale(raw["hand"], 0.9375)
    cache["hand_mirror"] = _mirror(cache["hand"])
    cache["hand_outline"] = _scale(raw["hand_outline"], 0.9375)
    cache["hand_outline_mirror"] = _mirror(cache["hand_outline"])

    # 脚 150%
    cache["foot"] = _scale(raw["foot"], 1.5)
    cache["foot_mirror"] = _mirror(cache["foot"])
    cache["foot_outline"] = _scale(raw["foot_outline"], 1.5)
    cache["foot_outline_mirror"] = _mirror(cache["foot_outline"])

    # 眼 120%
    for k in REGIONS:
        if k.startswith("eye_"):
            cache[k] = _scale(raw[k], 1.2)
            cache[k + "_mirror"] = _mirror(cache[k])
    return cache


_GRAY_CACHE = {}
_DOM_CACHE = {}


def _gray_of(cache, name):
    """把部件转成灰度（保留 alpha），缓存。"""
    key = (cache.get("_key") or id(cache), name, "gray")
    got = _GRAY_CACHE.get(key)
    if got is not None:
        return got
    pm = cache.get(name)
    if pm is None or pm.isNull():
        return pm

    img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
    g8 = img.convertToFormat(QImage.Format_Grayscale8)
    gray = g8.convertToFormat(QImage.Format_ARGB32)
    p = QPainter(gray)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawImage(0, 0, img)          # 保留原 alpha 形状
    p.end()

    res = QPixmap.fromImage(gray)
    if len(_GRAY_CACHE) > 300:
        _GRAY_CACHE.clear()
    _GRAY_CACHE[key] = res
    return res


def _dominant_gray(cache, name):
    """统计部件里最常见的灰度值（对应 DDNet 的 OrgWeight）。"""
    key = (cache.get("_key") or id(cache), name, "dom")
    got = _DOM_CACHE.get(key)
    if got is not None:
        return got

    pm = cache.get(name)
    hist = [0] * 256
    if pm is not None and not pm.isNull():
        img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
        w, h = img.width(), img.height()
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                px = img.pixelColor(x, y)
                if px.alpha() < 8:
                    continue
                g = int(0.299 * px.red() + 0.587 * px.green() + 0.114 * px.blue())
                hist[max(0, min(255, g))] += 1

    org = max(range(256), key=lambda i: hist[i]) if sum(hist) else 128
    org = max(32, org)
    _DOM_CACHE[key] = org
    return org


def _multiply(gray, color):
    c = QColor(color)
    c.setAlpha(255)

    out = QPixmap(gray.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    p.drawPixmap(0, 0, gray)

    p.setCompositionMode(QPainter.CompositionMode_Multiply)
    p.fillRect(out.rect(), c)

    # ★ 关键：还原 alpha，去掉被填色的背景
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawPixmap(0, 0, gray)

    p.end()
    return out



def _tinted(cache, name, color):
    if color is None:
        return cache[name]
    key = "{0}@{1:08x}".format(name, QColor(color).rgba() & 0xFFFFFFFF)
    got = cache.get(key)
    if got is not None:
        return got

    gray = _gray_of(cache, name)
    # 不再缩放颜色，直接乘
    got = _multiply(gray, QColor(color))
    cache[key] = got
    return got


def draw_tee(p, cache, cx, cy, dir_angle, eye_key="eye_normal",
             mirror=False, blink=False, show_hands=True,
             body_color=None, feet_color=None):
    if not cache:
        return
    unit = cache["unit"]
    scale = unit / 64.0

    body = _tinted(cache, "body", body_color)
    body_outline = cache.get("body_outline")
    body_cx = cx + BODY_OFFSET[0] * scale
    body_cy = cy + BODY_OFFSET[1] * scale

    # ---- 手：先轮廓，再本体（两侧）----
    if show_hands and "hand" in cache:
        hand_l = _tinted(cache, "hand_mirror", body_color)
        hand_r = _tinted(cache, "hand", body_color)
        out_l = cache.get("hand_outline_mirror")
        out_r = cache.get("hand_outline")
        hcy = body_cy + unit * 0.02
        for hx, img, out in (
            (body_cx - unit * 0.5, hand_l, out_l),
            (body_cx + unit * 0.5, hand_r, out_r),
        ):
            if out is not None:
                p.drawPixmap(
                    int(hx - out.width() / 2.0),
                    int(hcy - out.height() / 2.0),
                    out,
                )
            p.drawPixmap(
                int(hx - img.width() / 2.0),
                int(hcy - img.height() / 2.0),
                img,
            )

    # ---- 脚定位 ----
    foot = _tinted(cache, "foot_mirror" if mirror else "foot", feet_color)
    foot_out = cache.get(
        "foot_outline_mirror" if mirror else "foot_outline"
    )
    bdx, bdy = BACK_FOOT_OFFSET
    fdx, fdy = FRONT_FOOT_OFFSET
    if mirror:
        bdx, fdx = -bdx, -fdx
    back_x = cx + bdx * scale
    back_y = cy + bdy * scale
    front_x = cx + fdx * scale
    front_y = cy + fdy * scale

    # ---- 轮廓层：后脚轮廓 → 身体轮廓 → 前脚轮廓 ----
    if foot_out is not None:
        ow, oh = foot_out.width(), foot_out.height()
        p.drawPixmap(int(back_x - ow / 2.0), int(back_y - oh / 2.0), foot_out)
        if body_outline is not None:
            p.drawPixmap(
                int(body_cx - body_outline.width() / 2.0),
                int(body_cy - body_outline.height() / 2.0),
                body_outline,
            )
        p.drawPixmap(int(front_x - ow / 2.0), int(front_y - oh / 2.0), foot_out)
    elif body_outline is not None:
        p.drawPixmap(
            int(body_cx - body_outline.width() / 2.0),
            int(body_cy - body_outline.height() / 2.0),
            body_outline,
        )

    # ---- 本体层：后脚 → 身体 ----
    fw, fh = foot.width(), foot.height()
    p.drawPixmap(int(back_x - fw / 2.0), int(back_y - fh / 2.0), foot)
    p.drawPixmap(
        int(body_cx - body.width() / 2.0),
        int(body_cy - body.height() / 2.0),
        body,
    )

    # ---- 眼睛（跟随身体色调色）----
    if body_color is not None:
        eye = _tinted(cache, eye_key, body_color)
        eye_m = _tinted(cache, eye_key + "_mirror", body_color)
    else:
        eye = cache.get(eye_key) or cache["eye_normal"]
        eye_m = cache.get(eye_key + "_mirror") or cache["eye_normal_mirror"]
    if blink:
        w = max(1, int(eye.width() * 1.2))
        h = max(1, int(eye.height() * 0.45))
        eye = eye.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        eye_m = _mirror(eye)

    eyes_cx = body_cx + math.cos(dir_angle) * 0.125 * unit
    eyes_cy = body_cy + math.sin(dir_angle) * 0.1 * unit - 0.05 * unit
    eyes_off = (0.075 - abs(math.cos(dir_angle)) * 0.01) * unit
    ew, eh = eye.width(), eye.height()
    p.drawPixmap(int(eyes_cx - eyes_off - ew / 2.0), int(eyes_cy - eh / 2.0), eye)
    p.drawPixmap(int(eyes_cx + eyes_off - ew / 2.0), int(eyes_cy - eh / 2.0), eye_m)

    # ---- 前脚（最上层，挡在身体和眼睛前）----
    p.drawPixmap(int(front_x - fw / 2.0), int(front_y - fh / 2.0), foot)




def render_static_pixmap(path, size=64, dir_angle=-math.pi / 2.0, eye_key="eye_normal",
                         body_color=None, feet_color=None, show_hands=False):
    """列表缩略图：按身体+脚的包围盒等比铺满目标尺寸，不画手。"""
    cache = load_skin(path)
    out = QPixmap(int(size), int(size))
    out.fill(Qt.transparent)
    if not cache:
        return out

    l, t, r, b = get_bounds(cache, show_hands=show_hands)
    bw = max(1.0, r - l)
    bh = max(1.0, b - t)

    margin = max(1.0, size * 0.04)
    k = min((size - 2 * margin) / bw, (size - 2 * margin) / bh)
    ox = size / 2.0 - (l + r) / 2.0 * k
    oy = size / 2.0 - (t + b) / 2.0 * k

    p = QPainter(out)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.translate(ox, oy)
    p.scale(k, k)
    draw_tee(p, cache, 0.0, 0.0, dir_angle, eye_key,
             mirror=False, blink=False, show_hands=show_hands,
             body_color=body_color, feet_color=feet_color)
    p.end()
    return out


def get_bounds(cache, show_hands=True):
    """返回 Tee 包围盒 (left, top, right, bottom)，单位=源图像素。"""
    unit = cache["unit"]
    scale = unit / 64.0

    body = cache.get("body_outline") or cache["body"]
    bw, bh = body.width(), body.height()
    bcx = BODY_OFFSET[0] * scale
    bcy = BODY_OFFSET[1] * scale
    l, r = bcx - bw / 2.0, bcx + bw / 2.0
    t, b = bcy - bh / 2.0, bcy + bh / 2.0

    foot = cache.get("foot_outline") or cache.get("foot")
    if foot is not None:
        fw, fh = foot.width(), foot.height()
        for dx, dy in (BACK_FOOT_OFFSET, FRONT_FOOT_OFFSET):
            fx, fy = dx * scale, dy * scale
            l = min(l, fx - fw / 2.0)
            r = max(r, fx + fw / 2.0)
            t = min(t, fy - fh / 2.0)
            b = max(b, fy + fh / 2.0)

    hand = cache.get("hand_outline") or cache.get("hand")
    if show_hands and hand is not None:
        hw, hh = hand.width(), hand.height()
        hy = bcy + unit * 0.02 - hh / 2.0
        for sx in (-1.0, 1.0):
            hx = sx * unit * 0.5
            l = min(l, hx - hw / 2.0)
            r = max(r, hx + hw / 2.0)
            t = min(t, hy)
            b = max(b, hy + hh)

    return l, t, r, b




