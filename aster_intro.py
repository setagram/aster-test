#!/usr/bin/env python3
"""aster shell — intro animation (pure stdlib, truecolor terminal).

  розовая точка -> глаз (вниз, резкий saccade вверх) -> закрывается
  -> цветок расцветает и двигает лепестками -> сворачивается
  -> по буквам мигает "aster shell"

  python3 aster_intro.py            играть один раз
  python3 aster_intro.py --loop     по кругу
  python3 aster_intro.py --speed 2  быстрее
  python3 aster_intro.py --frame 8  один кадр (без цвета), для отладки
Ctrl+C — выход.
"""
import argparse
import math
import shutil
import sys
import time

PHRASE = "letitbloom"
RAMP = " .:-=+*oxX%#@"  # от лёгкого к плотному

# ── тайминги (секунды) ───────────────────────────────────────────────
T_DOT = 0.2     # появляется точка
T_EYE = 1.4     # точка тянется в глаз
T_OPEN = 2.0    # веки открываются
T_SACC = 3.9    # резкий взгляд вверх
T_CLOSE = 5.0   # глаз закрывается
T_BLOOM = 6.0   # цветок раскрывается
T_SHIFT = 8.4   # цветок чуть сдвигается влево, освобождая место справа
T_TEXT = 9.4    # справа по буквам появляется «ASTER LINUX»
LETTER_DT = 0.12
N_LETTERS = 10
T_END = T_TEXT + N_LETTERS * LETTER_DT + 1.0


# ── утилиты ──────────────────────────────────────────────────────────
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    return 1 - (1 - clamp(x)) ** 3


def ease_in(x):
    return clamp(x) ** 3


def ease_io(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def mix(a, b, k):
    k = clamp(k)
    return (int(a[0] + (b[0] - a[0]) * k),
            int(a[1] + (b[1] - a[1]) * k),
            int(a[2] + (b[2] - a[2]) * k))


STOPS = [(0.0, (40, 0, 30)), (0.35, (170, 20, 110)),
         (0.7, (240, 70, 165)), (1.0, (255, 205, 232))]


def _grad(v):
    for (p0, c0), (p1, c1) in zip(STOPS, STOPS[1:]):
        if v <= p1:
            return mix(c0, c1, (v - p0) / (p1 - p0))
    return STOPS[-1][1]


GRAD = [_grad(i / 63) for i in range(64)]


def gcol(v):
    return GRAD[int(clamp(v) * 63)]


def glyph(v, x, y, t):
    """плотность -> символ; в ярких местах вкрапления текста «let it bloom»"""
    if v < 0.06:
        return " "
    if v > 0.5 and (x * 3 + y * 5) % 4 == 0:
        return PHRASE[(x + y * 2 + int(t * 3)) % len(PHRASE)]
    return RAMP[min(len(RAMP) - 1, int(min(v, 1.0) * len(RAMP)))]


# ── холст ────────────────────────────────────────────────────────────
class Canvas:
    def __init__(self, W, H, probe=False):
        self.W, self.H = W, H
        S = min(H, W / 1.2)  # нормировка: клетка = 1/S по x и 2/S по y
        self.rowh = 2 / S
        self.xs = [(x + 0.5 - W / 2) / S for x in range(W)]
        self.ys = [(y + 0.5 - H / 2) * 2 / S for y in range(H)]
        self.R = [[math.hypot(xx, yy) for xx in self.xs] for yy in self.ys]
        self.A = [[math.atan2(yy, xx) for xx in self.xs] for yy in self.ys]
        self.clear()
        self.shift, self.vt = (0, []) if (probe or W < 40) else build_vtext(W, H)

    def clear(self):
        self.ch = [[" "] * self.W for _ in range(self.H)]
        self.co = [[None] * self.W for _ in range(self.H)]

    def put(self, x, y, v, col, t=0.0, force=None):
        self.ch[y][x] = force or glyph(v, x, y, t)
        self.co[y][x] = col

    def wipe(self, x, y):
        self.ch[y][x] = " "
        self.co[y][x] = None


# ── сцена 1: точка ───────────────────────────────────────────────────
def draw_core(cv, t, a, rad):
    for y in range(cv.H):
        row = cv.R[y]
        for x in range(cv.W):
            d = row[x]
            if d > rad * 3:
                continue
            g = a * math.exp(-(d / rad) ** 2)
            if g < 0.07:
                continue
            cv.put(x, y, min(1.0, g * 1.1),
                   mix((255, 70, 160), (255, 235, 245), g * g), t)


# ── сцена 2: глаз ────────────────────────────────────────────────────
def gaze(t):
    """взгляд: вниз -> микро-саккада -> резкий рывок вверх с перелётом"""
    gx = 0.05 * math.sin(t * 1.7) + 0.03 * math.sin(t * 5.3 + 1.0)
    gy = 0.9 + 0.03 * math.sin(t * 2.3)
    gx += 0.10 * smooth((t - 3.25) / 0.05)
    dil = 1.0
    if t >= T_SACC:
        tau = t - T_SACC
        s = smooth(tau / 0.06)                       # ~60 мс — как настоящий saccade
        gy += (-0.85 - 0.9) * s
        gy -= 0.16 * math.sin(math.pi * clamp((tau - 0.06) / 0.16))  # перелёт
        gx += -0.14 * s
        dil = 1.0 + 0.22 * smooth((tau - 0.05) / 0.25)
    return gx, gy, dil


def draw_eye(cv, t, ew, o, gx, gy, dil):
    a = 0.88 * ew
    if a < 0.03:
        return
    hu = 0.40 * o * (1 - 0.30 * max(gy, 0) + 0.12 * max(-gy, 0))  # веко следит за взглядом
    hl = 0.25 * o
    ix = gx * 0.20 * ew
    iy = 0.5 * (hl - hu) + gy * 0.11
    ri, rp = 0.23, 0.095 * dil
    hx, hy = ix - 0.07, iy - 0.075
    band_t, band_b = 1.1 * cv.rowh, 0.9 * cv.rowh
    for y in range(cv.H):
        ny = cv.ys[y]
        if ny < -0.62 or ny > 0.52:
            continue
        for x in range(cv.W):
            nx = cv.xs[x]
            if abs(nx) > a:
                continue
            f = max(0.0, 1 - (nx / a) ** 2) ** 0.85
            top, bot = -hu * f, hl * f
            if ny < top - band_t or ny > bot + band_b:
                continue
            if ny < top or ny > bot:               # контур век
                cv.put(x, y, 0.95, (255, 80, 170), t)
                continue
            dx, dy = nx - ix, ny - iy
            d = math.hypot(dx, dy)
            shadow = max(0.0, 1 - (ny - top) / 0.12)  # тень от верхнего века
            if d < rp:                              # зрачок
                cv.wipe(x, y)
            elif (nx - hx) ** 2 + (ny - hy) ** 2 < 0.055 ** 2 and d < ri:
                cv.put(x, y, 1.0, (255, 255, 255), t, "@")  # блик
            elif d < ri:                            # радужка
                tt = d / ri
                ang = math.atan2(dy, dx)
                streak = 0.5 + 0.5 * math.sin(ang * 14 + 3 * math.sin(ang * 3))
                v = 0.5 + 0.35 * streak * (1 - tt) + 0.1 * (1 - tt)
                if tt > 0.86:
                    v = 0.42                        # лимбальное кольцо
                v *= 1 - 0.4 * shadow
                cv.put(x, y, v, mix((255, 150, 205), (120, 10, 90), tt ** 1.2), t)
            else:                                   # склера
                shade = 1 - 0.35 * shadow - 0.35 * (abs(nx) / a) ** 3
                cv.put(x, y, 0.78 * shade + 0.05,
                       mix((255, 170, 210), (255, 238, 246), shade), t)


# ── сцена 3: цветок ──────────────────────────────────────────────────
# (лепестков, радиус, фаза, светлота слоя)
LAYERS = [(5, 0.92, 0.0, 0.00), (6, 0.78, 0.55, 0.18), (5, 0.63, 1.2, 0.40),
          (5, 0.47, 0.35, 0.62), (4, 0.30, 0.9, 0.85)]


def draw_flower(cv, t, b, core_a):
    ps = []
    for i, (n, R, ph, h) in enumerate(LAYERS):
        bi = smooth(b * 1.75 - i * 0.17)             # внутренние слои раскрываются позже
        if bi <= 0.01:
            ps.append(None)
            continue
        rot = ph + 0.30 * math.sin(t * 0.9 + i * 1.4) * bi \
            + (1 - bi) * (1.4 if i % 2 == 0 else -1.4)   # покачивание + закрутка
        Rr = R * bi * (1 + 0.035 * math.sin(t * 1.7 + i * 0.9))
        ps.append((n / 2, rot, Rr, h, bi))
    rc = 0.07 + 0.05 * b
    cos, sin, sqrt, exp = math.cos, math.sin, math.sqrt, math.exp
    for y in range(cv.H):
        Rrow, Arow = cv.R[y], cv.A[y]
        for x in range(cv.W):
            r = Rrow[x]
            if r > 1.0:
                continue
            th = Arow[x]
            v, col, edge0 = None, None, None
            for i in range(len(ps) - 1, -1, -1):
                p = ps[i]
                if p is None or r > p[2] * 1.06:
                    continue
                k, rot, Rr, h, bi = p
                c = abs(cos(k * th + rot))
                edge = Rr * (0.42 + 0.58 * sqrt(c)) * (1 + 0.05 * sin(3 * th + t * 1.9 + i))
                if i == 0:
                    edge0 = edge
                if r < edge:
                    rr = r / edge
                    v = 0.26 + 0.30 * h + 0.36 * rr ** 1.3
                    v *= 0.6 + 0.4 * min(1.0, c * 2.5)      # тёмные складки
                    if rr > 0.9:
                        v += 0.22                           # светлый край
                    v += 0.12 * cos(th + 2.36)              # свет сверху-слева
                    v = min(v, 1.0)
                    col = gcol(v)
                    break
            if v is None and edge0 is not None:             # мягкое свечение вокруг
                dist = r - edge0
                if 0 < dist < 0.1:
                    gv = 0.45 * (1 - dist / 0.1) ** 2 * ps[0][4]
                    if gv > 0.08:
                        v, col = gv, gcol(gv + 0.25)
            g = core_a * exp(-(r / rc) ** 2)                # светящаяся сердцевина
            if g > 0.08:
                col = mix(col or (255, 70, 160), (255, 225, 120), g)
                v = max(v or 0.0, g * 0.9 + 0.1)
            if v is not None:
                cv.put(x, y, v, col, t)


# ── сцена 4: текст ───────────────────────────────────────────────────
FONT = {
    "a": ["     ", "     ", " ### ", "    #", " ####", "#   #", " ####"],
    "s": ["     ", "     ", " ####", "#    ", " ### ", "    #", "#### "],
    "t": ["  #  ", "  #  ", "#####", "  #  ", "  #  ", "  #  ", "   ##"],
    "e": ["     ", "     ", " ### ", "#   #", "#####", "#    ", " ####"],
    "r": ["     ", "     ", "# ## ", "##  #", "#    ", "#    ", "#    "],
    "h": ["#    ", "#    ", "# ## ", "##  #", "#   #", "#   #", "#   #"],
    "l": [" ##  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  ## "],
}


VTEXT = "ASTERLINUX"


def flower_span(W, H):
    """крайние колонки полностью раскрытого цветка (с запасом на движение лепестков)"""
    cv = Canvas(W, H, probe=True)
    xs = []
    for t in (9.0, 9.6, 10.2, 10.8):
        cv.clear()
        draw_flower(cv, t, 1.0, 1.0)
        xs += [x for row in cv.ch for x, c in enumerate(row) if c != " "]
    return (min(xs), max(xs)) if xs else (0, W - 1)


def build_vtext(W, H):
    """(сдвиг цветка влево, [(x, y, буква)]): «ASTER» и «LINUX» столбиком справа от цветка"""
    lo, hi = flower_span(W, H)
    gap = 5
    group = (hi - lo + 1) + gap + 1
    left = max(0, (W - group) // 2)
    shift = lo - left
    x = left + (hi - lo + 1) + gap
    x = min(x, W - 2)
    step = 2 if H >= 26 else 1
    rows = [i * step for i in range(5)] + [4 * step + step * 2 + i * step for i in range(5)]
    y0 = max(0, (H - (rows[-1] + 1)) // 2)
    return shift, [(x, y0 + r, VTEXT[k]) for k, r in enumerate(rows)]


def shift_rows(cv, dx):
    if dx == 0:
        return
    for y in range(cv.H):
        if dx > 0:
            cv.ch[y] = cv.ch[y][dx:] + [" "] * dx
            cv.co[y] = cv.co[y][dx:] + [None] * dx
        else:
            cv.ch[y] = [" "] * -dx + cv.ch[y][:dx]
            cv.co[y] = [None] * -dx + cv.co[y][:dx]


def draw_text(cv, t):
    n = len(cv.vt)
    done = T_TEXT + n * LETTER_DT + 0.4
    for k, (x, y, letter) in enumerate(cv.vt):
        tau = t - (T_TEXT + k * LETTER_DT)
        if tau < 0:
            continue
        flash = False
        if tau < 0.4:                                # мерцание при появлении
            if int(tau * 30) % 3 == 1 and tau <= 0.3:
                continue
            flash = tau < 0.15
        col = (255, 245, 250) if flash else mix((255, 95, 175), (255, 190, 225), k / max(1, n - 1))
        ch = "@" if flash else letter
        tw = t - (done + 0.2)
        if tw > 0:                                   # волна переливается сверху вниз, пока идёт подготовка
            pos = (tw % 1.5) / 0.08 - k
            if 0 <= pos < 1.8:
                col, ch = mix(col, (255, 255, 255), 0.85), letter
            elif 1.8 <= pos < 3.5:
                col = mix(col, (255, 255, 255), 0.35)
        cv.ch[y][x] = ch
        cv.co[y][x] = col


# ── таймлайн ─────────────────────────────────────────────────────────
def render(cv, t):
    cv.clear()
    if t < 2.5:
        a = smooth((t - T_DOT) / 0.6) * (1 - smooth((t - 1.9) / 0.5))
        if a > 0:
            draw_core(cv, t, a, 0.07 + 0.012 * math.sin(t * 6))
    if T_EYE <= t < 6.2:
        if t < 5.7:
            ew = 0.04 + 0.96 * ease_out((t - T_EYE) / 1.0)
        else:
            ew = 0.04 + 0.96 * (1 - ease_in((t - 5.7) / 0.5))
        o = ease_io((t - T_OPEN) / 0.7) if t < T_CLOSE else 1 - ease_io((t - T_CLOSE) / 0.7)
        gx, gy, dil = gaze(t)
        draw_eye(cv, t, ew, o, gx, gy, dil)
    if t >= T_BLOOM - 0.4:
        b = smooth((t - T_BLOOM) / 3.2)
        core_a = smooth((t - (T_BLOOM - 0.4)) / 0.5)
        draw_flower(cv, t, b, core_a)
        shift_rows(cv, int(round(cv.shift * ease_io((t - T_SHIFT) / 1.0))))
    if t >= T_TEXT:
        draw_text(cv, t)


# ── вывод ────────────────────────────────────────────────────────────
def to_ansi(cv, pad, top):
    out = ["\x1b[48;2;0;0;0m"]
    for y in range(cv.H):
        out.append("\x1b[%d;%dH" % (top + y + 1, pad + 1))
        last = None
        for x in range(cv.W):
            ch, c = cv.ch[y][x], cv.co[y][x]
            if ch == " " or c is None:
                out.append(" ")
                continue
            if c != last:
                out.append("\x1b[38;2;%d;%d;%dm" % c)
                last = c
            out.append(ch)
    return "".join(out)


def term_size():
    cols, rows = shutil.get_terminal_size((80, 24))
    W, H = min(72, cols), min(34, rows - 1)
    return W, H - H % 2, cols, rows


def play(args, ready=None, status=None):
    """ready() -> bool: пока False, финальный текст продолжает переливаться;
    status() -> str: одна строка лога слева внизу."""
    W, H, cols, rows = term_size()
    if H < 14 or W < 40:
        sys.exit("Терминал слишком маленький (нужно минимум 40x15).")
    cv = Canvas(W, H)
    pad, top = (cols - W) // 2, (rows - H) // 2
    w = sys.stdout.write
    shown = None
    w("\x1b[?25l\x1b[48;2;0;0;0m\x1b[2J")
    try:
        while True:
            start = time.perf_counter()
            while True:
                t = (time.perf_counter() - start) * args.speed
                waiting = ready is not None and not ready()
                render(cv, t if waiting else min(t, T_END))
                w(to_ansi(cv, pad, top))
                if status is not None:
                    msg = status()
                    if msg != shown:
                        shown = msg
                        w("\x1b[%d;1H\x1b[48;2;0;0;0m\x1b[2K\x1b[38;2;146;124;146m  > %s"
                          % (rows, msg[:max(0, cols - 4)]))
                sys.stdout.flush()
                if t >= T_END and not waiting:
                    break
                time.sleep(max(0.0, 1 / args.fps - 0.002))
            if not args.loop:
                time.sleep(1.0)
                break
    except KeyboardInterrupt:
        pass
    finally:
        w("\x1b[0m\x1b[?25h\x1b[%d;1H\x1b[2K\n" % rows)
        sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser(description="aster shell intro")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--frame", type=float, help="напечатать один кадр без цвета")
    args = ap.parse_args()
    if args.frame is not None:
        cv = Canvas(66, 30)
        render(cv, args.frame)
        print("\n".join("".join(r).rstrip() for r in cv.ch))
        return
    play(args)


if __name__ == "__main__":
    main()
