# -*- coding: utf-8 -*-
"""skin_loader.py — DDNet 皮肤解析 / 静态 Tee 组装

组装规则（基准：身体边长 = 64 = 100%）：
  身体   100%
  脚     150%   (格子边长)
  手     93.75%
  眼睛   120%   (尺寸固定)
  眨眼   正常眼睛 横 120% / 纵 45%
偏移单位：1 = 64/64 = 身体边长
  身体  向上 4/64
  脚    下 10/64、左右 7/64（静态基准；这里放在能对齐的静态位置，见 TEE）
  眼睛  中心 = 身体中心 + (cos(dir)*0.125, sin(dir)*0.1 - 0.05)
        双眼间距(半边) = 0.075 - |cos(dir)|*0.01
        右眼水平镜像

皮肤图布局（8x4 网格）：
  身体 (0,0)-(3/8,3/4)        身体轮廓 (3/8,0)-(6/8,3/4)
  手   (6/8,0)-(7/8,1/4)      手轮廓   (7/8,0)-(8/8,1/4)
  脚右 (6/8,1/4)-(7/8,2/4)    脚右轮廓 (7/8,1/4)-(8/8,2/4)
  脚左 (6/8,2/4)-(7/8,3/4)    脚左轮廓 (7/8,2/4)-(8/8,3/4)
  眼睛 底部一行 6 格：(2/8..8/8, 3/4..4/4)  normal/angry/pain/happy/dead/surprise
"""

import os
import math
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QPixmap, QPainter, QColor, QPen, QTransform

# ---------- 组装参数（要微调就改这里） ----------
BASE = 64.0  # 身体边长基准
CELL_BODY = 96.0  # 皮肤图里 body 格子边长
CELL_LIMB = 32.0  # 手/脚/眼睛格子边长
TINT_ALPHA = 0.55

SCALE = {
    "feet": 1.5,
    "hand": 0.9375,
    "eye": 1.2,
}

# 位置全部是「虚拟坐标系」里的像素（原点 = 身体中心下方 4px）
TEE = {
    "canvas": 128.0,
    "body_center": (0.0, -4.0),
    "foot_left": (-14.0, 24.0),
    "foot_right": (14.0, 24.0),
    "hand_left": (-34.0, -2.0),
    "hand_right": (34.0, -2.0),
}

# 眼睛贴图整格就是「一对眼睛(+嘴)」的解码：一个格子画一次。
# 如果你的皮肤每个格子只有单只眼睛，把它改成 False 会按左右眼各画一次。
EYES_AS_DECAL = True

_G = 1.0 / 8.0
_R = 1.0 / 4.0

SKIN_PARTS = {
    "body": (0.0, 0.0, 3 * _G, 3 * _R),
    "body_outline": (3 * _G, 0.0, 3 * _G, 3 * _R),
    "hand": (6 * _G, 0.0, _G, _R),
    "hand_outline": (7 * _G, 0.0, _G, _R),
    "foot_r": (6 * _G, 1 * _R, _G, _R),
    "foot_r_outline": (7 * _G, 1 * _R, _G, _R),
    "foot_l": (6 * _G, 2 * _R, _G, _R),
    "foot_l_outline": (7 * _G, 2 * _R, _G, _R),
}

EYE_PARTS = {
    "normal": (2 * _G, 3 * _R, _G, _R),
    "angry": (3 * _G, 3 * _R, _G, _R),
    "pain": (4 * _G, 3 * _R, _G, _R),
    "happy": (5 * _G, 3 * _R, _G, _R),
    "dead": (6 * _G, 3 * _R, _G, _R),
    "surprise": (7 * _G, 3 * _R, _G, _R),
}

_CACHE = {}


# ---------------- 目录 / 索引 ----------------


def _appdata():
    return os.environ.get("APPDATA") or os.path.expanduser("~")


def default_skin_dir():
    return os.path.join(_appdata(), "DDNet", "skins")


def resolve_skin_dir(path=None):
    if path and os.path.isdir(path):
        return path
    return default_skin_dir()


def list_skins(skin_dir):
    out = []
    if not skin_dir or not os.path.isdir(skin_dir):
        return out
    for fn in os.listdir(skin_dir):
        if fn.lower().endswith(".png"):
            out.append((os.path.splitext(fn)[0], os.path.join(skin_dir, fn)))
    out.sort(key=lambda x: x[0].casefold())
    return out


def find_skin(skin_dir, name):
    if not name:
        return None
    target = name.strip()
    items = list_skins(skin_dir)
    for n, p in items:
        if n == target:
            return p
    low = target.casefold()
    for n, p in items:
        if n.casefold() == low:
            return p
    for n, p in items:
        nn = n.casefold().replace(" ", "_")
        if nn == low.replace(" ", "_") or nn.replace("_", " ") == low:
            return p
    return None


# ---------------- 颜色 / 摘要 ----------------
def int_to_color(v, default=None, darkest=0.5):
    if v is None:
        return QColor(default) if default else None
    try:
        v = int(v)
    except (TypeError, ValueError):
        return QColor(default) if default else None

    if v < 0:
        v += 1 << 32
    v &= 0xFFFFFF                      # 低 24 位就是 H<<16 | S<<8 | L

    hb = (v >> 16) & 0xFF              # 0..255
    sb = (v >> 8) & 0xFF               # 0..255
    lb = v & 0xFF                      # 0..255

    h = hb / 255.0
    s = sb / 255.0
    l = darkest + (lb / 255.0) * (1.0 - darkest)   # UnclampLighting

    return QColor.fromHslF(
        max(0.0, min(1.0, h)),
        max(0.0, min(1.0, s)),
        max(0.0, min(1.0, l)),
    )



def color_from_hsl(hb, sb, lb, darkest=0.5):
    """H/S/L 字节(0-255) -> QColor，和 int_to_color 同一映射。"""
    h = max(0, min(255, int(hb))) / 255.0
    s = max(0, min(255, int(sb))) / 255.0
    l = darkest + (max(0, min(255, int(lb))) / 255.0) * (1.0 - darkest)
    return QColor.fromHslF(h, s, max(0.0, min(1.0, l)))


def color_to_hsl_bytes(c, darkest=0.5):
    """QColor -> (H,S,L) 字节(0-255)。"""
    if c is None:
        return 0, 0, 255
    h, s, l, _a = c.getHslF()
    if h < 0:
        h = 0.0
    span = max(1e-6, 1.0 - darkest)
    hb = int(round(max(0.0, min(1.0, h)) * 255))
    sb = int(round(max(0.0, min(1.0, s)) * 255))
    lb = int(round(max(0.0, min(1.0, (l - darkest) / span)) * 255))
    return hb, sb, lb



def skin_summary(skin):
    if not isinstance(skin, dict):
        return "", None, None

    is07 = isinstance(skin.get("body"), dict)
    darkest = 61.0 / 255.0 if is07 else 0.5     # DARKEST_LGT7 vs DARKEST_LGT

    name = skin.get("name")
    body = skin.get("color_body")
    feet = skin.get("color_feet")
    if is07:
        if not name:
            name = skin["body"].get("name")
        if body is None:
            body = skin["body"].get("color")
        if feet is None and isinstance(skin.get("feet"), dict):
            feet = skin["feet"].get("color")
    elif feet is None and isinstance(skin.get("feet"), dict):
        feet = skin["feet"].get("color")

    return (name or ""), int_to_color(body, darkest=darkest), int_to_color(feet, darkest=darkest)



# ---------------- 贴图 ----------------


def _crop(pm, norm):
    x, y, w, h = norm
    W, H = pm.width(), pm.height()
    r = QRectF(x * W, y * H, w * W, h * H).toRect()
    return pm.copy(r.intersected(pm.rect()))


TINT_MODE = "flat"   # "flat" = 颜色精确；"multiply" = 保留皮肤明暗

def _tint(pm, color, alpha=1.0):
    if color is None:
        return pm

    c = QColor(color)
    if c.red() >= 250 and c.green() >= 250 and c.blue() >= 250:
        return pm          # 纯白 = 不染色

    out = QPixmap(pm.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    p.drawPixmap(0, 0, pm)

    # 乘法：相当于给皮肤“上色”，保留明暗和黑边
    p.setCompositionMode(QPainter.CompositionMode_Multiply)
    c.setAlpha(255)
    p.fillRect(out.rect(), c)

    # 还原 alpha 形状，透明区不会被填色
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    p.drawPixmap(0, 0, pm)

    p.end()
    return out







def _is_blank(pm):
    if pm.isNull() or pm.width() == 0 or pm.height() == 0:
        return True
    img = pm.toImage()
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            if img.pixelColor(x, y).alpha() > 8:
                return False
    return True


def _limb_size(scale):
    """格子边长按 身体基准 缩放。"""
    return CELL_LIMB * (BASE / CELL_BODY) * scale


def _eye_center(dir_angle):
    bx, by = TEE["body_center"]
    return (
        bx + math.cos(dir_angle) * 0.125 * BASE,
        by + math.sin(dir_angle) * 0.1 * BASE - 0.05 * BASE,
    )


def placeholder_skin(size=96, color=None):
    pm = QPixmap(int(size), int(size))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(color) if isinstance(color, QColor) else QColor(color or "#9aa4b2")
    p.setPen(QPen(c.darker(140), max(2.0, size / 42.0)))
    p.setBrush(c)
    p.drawEllipse(QRectF(size * 0.14, size * 0.10, size * 0.72, size * 0.84))
    p.end()
    return pm


# ---------------- 渲染 ----------------


def render_tee(
    path,
    body_color=None,
    feet_color=None,
    size=96,
    draw_face=True,
    face_style="normal",
    dir_angle=None,
):
    if body_color is not None and not isinstance(body_color, QColor):
        body_color = QColor(body_color)
    if feet_color is not None and not isinstance(feet_color, QColor):
        feet_color = QColor(feet_color)
    if dir_angle is None:
        dir_angle = -math.pi / 2.0  # 面向屏幕（正面静态）

    pm = QPixmap(path) if path else QPixmap()
    if pm.isNull():
        return placeholder_skin(size, body_color)
    W, H = pm.width(), pm.height()
    if W != 2 * H or W % 8 or H % 4:
        return placeholder_skin(size, body_color)

    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0
    key = (
        os.path.abspath(path),
        mtime,
        int(size),
        body_color.rgba() if body_color else -1,
        feet_color.rgba() if feet_color else -1,
        bool(draw_face),
        face_style,
        round(dir_angle, 4),
    )
    if key in _CACHE:
        return _CACHE[key]

    canvas = QPixmap(int(size), int(size))
    canvas.fill(Qt.transparent)
    p = QPainter(canvas)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(float(size) / TEE["canvas"], float(size) / TEE["canvas"])
    p.translate(TEE["canvas"] / 2.0, TEE["canvas"] / 2.0)

    def draw(part, color, center, wh, mirror=False):
        sprite = _crop(pm, SKIN_PARTS[part])
        if color is not None and not part.endswith("_outline"):
            sprite = _tint(sprite, color)
        if mirror:
            sprite = sprite.transformed(QTransform().scale(-1, 1))
        w, h = wh
        p.drawPixmap(
            QRectF(center[0] - w / 2.0, center[1] - h / 2.0, w, h),
            sprite,
            QRectF(sprite.rect()),
        )

    # 1) 身体（本体 100%）
    draw("body_outline", None, TEE["body_center"], (BASE, BASE))
    draw("body", body_color, TEE["body_center"], (BASE, BASE))

    # 2) 脚（150%，画在身体前面，才能压在身体下缘）
    fw = _limb_size(SCALE["feet"])
    draw("foot_l_outline", None, TEE["foot_left"], (fw, fw))
    draw("foot_l", feet_color, TEE["foot_left"], (fw, fw))
    draw("foot_r_outline", None, TEE["foot_right"], (fw, fw))
    draw("foot_r", feet_color, TEE["foot_right"], (fw, fw))

    # 3) 手（93.75%，左右镜像）
    hw = _limb_size(SCALE["hand"])
    draw("hand_outline", None, TEE["hand_left"], (hw, hw), mirror=True)
    draw("hand", body_color, TEE["hand_left"], (hw, hw), mirror=True)
    draw("hand_outline", None, TEE["hand_right"], (hw, hw))
    draw("hand", body_color, TEE["hand_right"], (hw, hw))

    # 4) 眼睛（120% 固定尺寸，按 dir 动态定位）
    if draw_face:
        _draw_eyes(p, pm, dir_angle, face_style)

    p.end()
    if len(_CACHE) > 256:
        _CACHE.clear()
    _CACHE[key] = canvas
    return canvas


def _draw_eyes(p, pm, dir_angle, style):
    style = style if style in EYE_PARTS else "normal"
    if style == "blink":
        base_style, sx, sy = "normal", 1.2, 0.45
    else:
        base_style, sx, sy = style, 1.0, 1.0

    sprite = _crop(pm, EYE_PARTS[base_style])
    if _is_blank(sprite):
        return

    ew = _limb_size(SCALE["eye"]) * sx
    eh = _limb_size(SCALE["eye"]) * sy
    cx, cy = _eye_center(dir_angle)
    facing_left = math.cos(dir_angle) < -0.01

    if EYES_AS_DECAL:
        if facing_left:
            sprite = sprite.transformed(QTransform().scale(-1, 1))
        p.drawPixmap(
            QRectF(cx - ew / 2.0, cy - eh / 2.0, ew, eh), sprite, QRectF(sprite.rect())
        )
    else:
        gap = (0.075 - abs(math.cos(dir_angle)) * 0.01) * BASE
        left_eye = sprite.transformed(QTransform().scale(-1, 1))
        for sign in (-1, 1):
            sp = left_eye if sign > 0 else sprite
            ex = cx + sign * gap
            p.drawPixmap(
                QRectF(ex - ew / 2.0, cy - eh / 2.0, ew, eh), sp, QRectF(sp.rect())
            )


def render_player_skin(
    skin,
    path=None,
    size=96,
    draw_face=True,
    face_style="normal",
    skin_dir=None,
    dir_angle=None,
):
    name, body, feet = skin_summary(skin)
    if path is None and name:
        path = find_skin(resolve_skin_dir(skin_dir), name)
    return render_tee(path, body, feet, size, draw_face, face_style, dir_angle)
