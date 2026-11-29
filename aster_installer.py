#!/usr/bin/env python3
"""Aster installer — установщик Arch Linux (TUI, только стандартная библиотека).

Режимы (выбираются сами, безопасно по умолчанию):
  real  — настоящая установка: только на live-ISO Arch, от root, UEFI;
  dry   — --dry-run: интерфейс и чтение дисков настоящие, команды только печатаются в лог;
  demo  — --demo: всё выдуманное, система не затрагивается.
  system — запуск на обычной (не live) системе или с --system: ставит композитор/шелл/софт через sudo,
           диск, пользователей и загрузчик не трогает (с --dry-run — только печатает команды).

  python3 aster_installer.py --demo        посмотреть интерфейс
  python3 aster_installer.py --dry-run     прогнать сценарий на своих дисках, ничего не меняя
"""
import argparse
import os
import re
import select
import shutil
import subprocess
import sys
import termios
import textwrap
import time
import threading
import tty
from types import SimpleNamespace

import aster_core as core
import aster_intro as intro

# ── палитра ──────────────────────────────────────────────────────────
BG = (8, 6, 12)
WIN = (17, 12, 24)
FIELD = (34, 24, 46)
FIELD_ON = (52, 30, 62)
BORDER = (128, 44, 98)
ACCENT = (240, 70, 159)
ACCENT2 = (255, 156, 208)
TEXT = (243, 230, 239)
DIM = (146, 124, 146)
OK = (128, 220, 170)
WARN = (255, 200, 110)
ERR = (255, 112, 132)
DARK = (22, 6, 16)

SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

BIG = dict(intro.FONT)
BIG["A"] = [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"]


def spinner(t):
    return SPIN[int(t * 10) % len(SPIN)]


def wrap(text, width):
    return textwrap.wrap(text, max(10, width)) or [""]


# ── режим Linux-консоли (TERM=linux): 16 цветов, ограниченный шрифт ──
TTY = os.environ.get("TERM") == "linux"

# VGA-палитра консоли ядра (0-7 обычные, 8-15 яркие)
VGA = [(0, 0, 0), (170, 0, 0), (0, 170, 0), (170, 85, 0), (0, 0, 170), (170, 0, 170), (0, 170, 170), (170, 170, 170),
       (85, 85, 85), (255, 85, 85), (85, 255, 85), (255, 255, 85), (85, 85, 255), (255, 85, 255), (85, 255, 255),
       (255, 255, 255)]
TTY_FG = {ACCENT: 13, ACCENT2: 15, TEXT: 7, DIM: 8, BORDER: 5, OK: 10, WARN: 11, ERR: 9, DARK: 0,
          FIELD_ON: 4, FIELD: 0, WIN: 0, BG: 0}
TTY_BG = {ACCENT: 5, FIELD_ON: 4, FIELD: 0, WIN: 0, BG: 0, BORDER: 5}
TTY_GLYPH = {"╭": "┌", "╮": "┐", "╰": "└", "╯": "┘", "▰": "#", "▱": "-", "✓": "+", "▸": ">", "•": "*",
             "·": ".", "…": ".", "—": "-", "–": "-", "«": '"', "»": '"'}
for _i, _c in enumerate(SPIN):
    TTY_GLYPH[_c] = "|/-\\"[_i % 4]


def _near(c, n):
    return min(range(n), key=lambda i: sum((a - b) ** 2 for a, b in zip(c, VGA[i])))


def tty_sgr(ch, fg, bg, bold):
    """(символ, sgr-строка) для консоли: только 16 цветов, фон только 0-7 (без мерцания)"""
    b = TTY_BG.get(bg)
    if b is None:
        b = _near(bg, 8)
    f = TTY_FG.get(fg)
    if f is None:
        f = _near(fg, 16)
    if bg == ACCENT and fg == DARK:  # выбранная кнопка: белый на пурпурном
        f, bold = 15, True
    if f == b or (f % 8 == b and f < 8 and b != 0):  # текст не должен сливаться с фоном
        f = 15 if b in (0, 4, 5) else 0
    sgr = "0;%s%d;%d" % ("1;" if bold and f < 8 else "", 30 + f if f < 8 else 90 + f - 8, 40 + b)
    return TTY_GLYPH.get(ch, ch), sgr


# ── сетка символов ───────────────────────────────────────────────────
class Grid:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.cells = [[(" ", TEXT, BG, False)] * w for _ in range(h)]

    def put(self, x, y, s, fg=TEXT, bg=None, bold=False):
        if y < 0 or y >= self.h:
            return
        row = self.cells[y]
        for i, ch in enumerate(s):
            xx = x + i
            if 0 <= xx < self.w:
                row[xx] = (ch, fg, bg if bg is not None else row[xx][2], bold)

    def fill(self, x, y, w, h, bg):
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self.cells[yy]
            for xx in range(max(0, x), min(self.w, x + w)):
                row[xx] = (" ", TEXT, bg, False)

    def plain(self):
        return "\n".join("".join(c[0] for c in row).rstrip() for row in self.cells)

    def diff(self, prev):
        """ANSI-строка только для изменившихся участков (экономит трафик по ssh)"""
        out = []
        for y in range(self.h):
            row = self.cells[y]
            cells = row[:-1] if y == self.h - 1 else row  # не трогаем правый нижний угол
            old = prev[y] if prev is not None and y < len(prev) else None
            if old is not None and old == row:
                continue
            n, x = len(cells), 0
            while x < n:
                if old is not None and old[x] == cells[x]:
                    x += 1
                    continue
                start = end = x
                gap = 0
                while x < n:
                    if old is None or old[x] != cells[x]:
                        end, gap = x, 0
                    else:
                        gap += 1
                        if gap > 4:
                            break
                    x += 1
                out.append("\x1b[%d;%dH" % (y + 1, start + 1))
                last = None
                for ch, fg, bg, bold in cells[start:end + 1]:
                    st = (fg, bg, bold)
                    if TTY:
                        ch, sgr = tty_sgr(ch, fg, bg, bold)
                        if sgr != last:
                            out.append("\x1b[%sm" % sgr)
                            last = sgr
                    elif st != last:
                        out.append("\x1b[0;%s38;2;%d;%d;%d;48;2;%d;%d;%dm" %
                                   ((("1;" if bold else ""),) + fg + bg))
                        last = st
                    out.append(ch)
                x = end + 1
        return "".join(out)


# ── виджеты ──────────────────────────────────────────────────────────
def draw_window(g, x, y, w, h, title, label, tag=""):
    g.fill(x, y, w, h, WIN)
    g.put(x, y, "╭" + "─" * (w - 2) + "╮", BORDER)
    g.put(x, y + h - 1, "╰" + "─" * (w - 2) + "╯", BORDER)
    for yy in range(y + 1, y + h - 1):
        g.put(x, yy, "│", BORDER)
        g.put(x + w - 1, yy, "│", BORDER)
    g.put(x + 2, y, " %s " % title, ACCENT2, bold=True)
    if label:
        g.put(x + w - len(label) - 4, y, " %s " % label, DIM)
    if tag:
        tag = " %s " % tag
        g.put(x + (w - len(tag)) // 2, y + h - 1, tag, WARN)


def draw_buttons(g, cx, y, labels, sel):
    widths = [len(l) + 4 for l in labels]
    x = cx - (sum(widths) + 3 * (len(labels) - 1)) // 2
    for i, l in enumerate(labels):
        if i == sel:
            g.put(x, y, "  %s  " % l, DARK, ACCENT, True)
        else:
            g.put(x, y, "[ %s ]" % l, ACCENT2)
        x += widths[i] + 3


def draw_field(g, x, y, w, value, masked, active, t):
    shown = ("•" * len(value)) if masked else value
    if len(shown) > w - 3:
        shown = shown[-(w - 3):]
    bg = FIELD_ON if active else FIELD
    g.fill(x, y, w, 1, bg)
    g.put(x + 1, y, shown, TEXT, bg)
    if active and int(t * 2) % 2 == 0:
        g.put(x + 1 + len(shown), y, "▌", ACCENT, bg)


def strength(p):
    score = (len(p) >= 8) + (len(p) >= 12)
    score += any(c.isdigit() for c in p) and any(c.isalpha() for c in p)
    score += any(not c.isalnum() for c in p)
    score = int(score)
    names = ["слабый", "слабый", "средний", "хороший", "сильный"]
    cols = [ERR, ERR, WARN, OK, OK]
    return (score if p else -1), names[score], cols[score]


def draw_progress(g, x, y, w, frac, label=""):
    frac = max(0.0, min(1.0, frac))
    n = int(round(frac * (w - 6)))
    g.put(x, y, "█" * n, ACCENT)
    g.put(x + n, y, "░" * (w - 6 - n), FIELD_ON)
    g.put(x + w - 5, y, "%3d%%" % int(frac * 100), TEXT)
    if label:
        g.put(x, y - 1, label, TEXT, bold=True)


def draw_hints(g, cols, y, hints):
    parts = []
    for k, label in hints:
        parts.append((k, label))
    total = sum(len(k) + 1 + len(l) for k, l in parts) + 4 * (len(parts) - 1)
    x = max(1, (cols - total) // 2)
    for i, (k, label) in enumerate(parts):
        g.put(x, y, k, ACCENT2, bold=True)
        x += len(k) + 1
        g.put(x, y, label, DIM)
        x += len(label)
        if i < len(parts) - 1:
            g.put(x, y, "  ·  ", FIELD_ON)
            x += 5




# ── данные для отрисовки дисков ──────────────────────────────────────
KIND_COLOR = {
    "esp": WARN, "win": (100, 156, 255), "rec": (96, 200, 220), "msr": DIM,
    "free": (86, 150, 120), "root": ACCENT, "home": ACCENT2, "linux": (170, 130, 255), "other": DIM,
}


def fmt_size(gb):
    return "%.1f GB" % gb if gb >= 1 else "%d MB" % round(gb * 1024)


def draw_diskbar(g, x, y, w, parts):
    parts = [p for p in parts if p["size"] > 0] or [dict(size=1, kind="free")]
    total = sum(p["size"] for p in parts)
    ws = [max(1, int(round(p["size"] / total * w))) for p in parts]
    big = max(range(len(ws)), key=lambda k: ws[k])
    ws[big] = max(1, ws[big] + w - sum(ws))
    cx = x
    for p, wd in zip(parts, ws):
        ch = "▓" if p.get("new") else ("░" if p["kind"] == "free" else "█")
        for row in range(2):
            g.put(cx, y + row, ch * wd, KIND_COLOR.get(p["kind"], DIM))
        cx += wd


def draw_legend(g, x, y, parts, limit=6):
    shown = parts if len(parts) <= limit else parts[:limit - 1]
    for i, p in enumerate(shown):
        g.put(x, y + i, "■", KIND_COLOR.get(p["kind"], DIM))
        g.put(x + 2, y + i, "%-13s %-10s %-9s %9s" % ((p["dev"] or "—")[:13], p["name"][:10], p["fs"][:9],
                                                      fmt_size(p["size"])), TEXT)
        if p.get("new"):
            g.put(x + 48, y + i, "новый", OK, bold=True)
    if len(parts) > limit:
        g.put(x + 2, y + len(shown), "… ещё %d" % (len(parts) - len(shown)), DIM)
    return len(shown) + (1 if len(parts) > limit else 0)


# ── система: диски, режим, часовой пояс ──────────────────────────────
class Sys:
    def __init__(self, mode, windows=True, system=False, free=True):
        self.mode, self.windows, self.system, self.free = mode, windows, system, free
        self.disks, self.ready, self.error, self.tz = [], False, "", "UTC"
        self.update = "none"       # none | current | available | unknown
        self.problems = core.problems(mode, system)
        if mode == "dry" and not system and hasattr(os, "geteuid") and os.geteuid() != 0:
            self.problems.append((False, "нет прав root: свободное место на дисках определить нельзя (dry-run)"))
        threading.Thread(target=self._scan, daemon=True).start()

    def _scan(self):
        try:
            if self.mode == "demo":
                time.sleep(0.2)
                self.disks = core.fake_disks(self.windows, self.free)
                self.tz = "Europe/Moscow"
            elif self.system:
                self.tz = "—"
                self.update = core.aster_update_status()
            else:
                self.rescan()
                self.tz = core.detect_tz()
        except Exception as e:      # noqa: BLE001 — покажем пользователю
            self.error = "%s" % e
        self.ready = True

    def rescan(self):
        if self.mode == "demo":
            return
        # в dry-run ничего не выполняется, поэтому показываем и системный диск (чтобы можно было посмотреть)
        self.disks = [d for d in core.scan_disks() if self.mode == "dry" or not d.live]


# ── экраны ───────────────────────────────────────────────────────────
class Screen:
    title = ""

    def enter(self, app, t):
        pass

    def skip(self, app):
        return False

    def draw(self, g, r, t, app):
        pass

    def key(self, app, k):
        pass

    def hints(self, app):
        return [("Enter", "далее")]


def toggle_key(k):
    return k in ("left", "right", "tab", "btab", "up", "down")


class Welcome(Screen):
    title = "Приветствие"

    def enter(self, app, t):
        self.sel, self.err = (2 if self.has_update(app) else 1), ""

    def has_update(self, app):
        return app.sys.system and app.sys.update == "available"

    def labels(self, app):
        return ["Нет", "Обновить Aster", "Да"] if self.has_update(app) else ["Нет", "Да"]

    def hints(self, app):
        return [("←/→", "выбор"), ("Tab", "переключить"), ("Enter", "подтвердить"), ("Ctrl+C", "выход")]

    def draw(self, g, r, t, app):
        y = r.cy
        g.put(r.cx, y, "Добро пожаловать в установщик Aster" + (" (режим «из системы»)" if app.sys.system else ""), ACCENT, bold=True)
        y += 2
        intro_txt = ("Вы запустили установщик в уже работающей системе: здесь можно поставить композитор или "
                     "рабочий стол (в том числе Aster Shell) и нужные программы. Диски, пользователи и загрузчик "
                     "не затрагиваются." if app.sys.system else
                     "В этом установщике вы можете комфортно установить Archlinux, безопасно разметить диск "
                     "для dualboot и установить нужные программы прямо отсюда.")
        for l in wrap(intro_txt, r.cw):
            g.put(r.cx, y, l)
            y += 1
        y += 1
        g.put(r.cx, y, "Управление:", ACCENT2, bold=True)
        y += 1
        for l in ["Стрелками или клавишей Tab переключаться между кнопками",
                  "Enter — выбрать", "Пробел — переключить"]:
            g.put(r.cx, y, "• " + l, TEXT)
            y += 1
        py = r.cy + r.ch - 5
        for blocking, txt in app.sys.problems:
            for l in wrap(("✗ " if blocking else "! ") + txt, r.cw):
                if py < r.cy + r.ch - 3:
                    g.put(r.cx, py, l, ERR if blocking else WARN)
                    py += 1
        if self.err:
            g.put(r.cx, r.cy + r.ch - 4, self.err, ERR)
        g.put(r.cx, r.cy + r.ch - 3, "Продолжить?", ACCENT2, bold=True)
        if self.has_update(app):
            g.put(r.cx + 14, r.cy + r.ch - 3, "· доступно обновление Aster", OK)
        draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, self.labels(app), self.sel)

    def key(self, app, k):
        n = len(self.labels(app))
        if k == "left":
            self.sel = max(0, self.sel - 1)
        elif k == "right":
            self.sel = min(n - 1, self.sel + 1)
        elif toggle_key(k):
            self.sel = (self.sel + 1) % n
        elif k == "enter":
            if self.sel == 0:
                app.quit("Установка отменена.")
            elif any(b for b, _ in app.sys.problems):
                self.err = "Установка невозможна: исправьте отмеченное красным"
            elif n == 3 and self.sel == 1:
                app.start_update()
            else:
                app.next()


class Users(Screen):
    title = "Пользователи"

    def skip(self, app):
        return app.sys.system
    ORDER = ["rootpw", "rootpw2", "nick", "pw", "pw2", "more", "nick2", "pw_b", "pw_b2"]
    MASKED = {"rootpw", "rootpw2", "pw", "pw2", "pw_b", "pw_b2"}
    PREV = {"rootpw2": "rootpw", "pw2": "pw", "pw_b2": "pw_b"}

    def enter(self, app, t):
        self.step, self.buf, self.err, self.sel = "rootpw", "", "", 0
        self.tmp, self.names, self.pw = {}, [], {}
        self.root_ok = False

    def question(self):
        n1 = self.names[0] if self.names else "user"
        n2 = self.names[1] if len(self.names) > 1 else "user2"
        return {
            "rootpw": "В Linux обычно есть два пользователя — вы и root. Второй обладает максимальными правами "
                      "над системой, поэтому он отдельный. Придумайте пароль для входа от лица root:",
            "rootpw2": "Повторите пароль root:",
            "nick": "Придумайте себе никнейм, который будет удобно писать и вы всегда будете его помнить:",
            "pw": "Придумайте для %s пароль:" % n1,
            "pw2": "Повторите пароль для %s:" % n1,
            "more": "Будет ли кто-то ещё пользоваться этим устройством?",
            "nick2": "Никнейм второго пользователя:",
            "pw_b": "Придумайте для %s пароль:" % n2,
            "pw_b2": "Повторите пароль для %s:" % n2,
        }[self.step]

    def hints(self, app):
        if self.step == "more":
            return [("←/→", "выбор"), ("Enter", "подтвердить"), ("Esc", "назад")]
        return [("Enter", "далее"), ("Backspace", "стереть"), ("Esc", "назад")]

    def draw(self, g, r, t, app):
        y = r.cy
        for l in wrap(self.question(), r.cw):
            g.put(r.cx, y, l, ACCENT, bold=True)
            y += 1
        y += 1
        if self.step == "more":
            draw_buttons(g, r.cx + r.cw // 2, y + 1, ["Нет", "Да"], self.sel)
        else:
            draw_field(g, r.cx, y, min(r.cw, 44), self.buf, self.step in self.MASKED, True, t)
            y += 1
            if self.err:
                g.put(r.cx, y, self.err, ERR)
            elif self.step in ("rootpw", "pw", "pw_b"):
                score, name, col = strength(self.buf)
                if score >= 0:
                    g.put(r.cx, y, "Надёжность: ", DIM)
                    g.put(r.cx + 12, y, "▰" * (score + 1) + "▱" * (4 - score), col)
                    g.put(r.cx + 18, y, name, col)
        done = []
        if self.root_ok:
            done.append("пароль root задан")
        for n in self.names:
            done.append("пользователь %s" % n)
        for i, s in enumerate(done):
            g.put(r.cx, r.cy + r.ch - len(done) + i, "✓ " + s, OK)

    def back_step(self, app):
        if self.step == "rootpw":
            app.back()
            return
        i = self.ORDER.index(self.step)
        new = "rootpw" if self.step == "nick" else "nick" if self.step == "more" else self.ORDER[i - 1]
        if new == "nick" and self.names:
            self.names = []
        if new == "nick2" and len(self.names) > 1:
            self.names = self.names[:1]
        self.step, self.buf, self.err = new, "", ""

    def key(self, app, k):
        if k == "esc":
            self.back_step(app)
            return
        if self.step == "more":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 1:
                    self.step = "nick2"
                else:
                    self.finish(app)
            return
        if k == "backspace":
            self.buf = self.buf[:-1]
            self.err = ""
            return
        if k == "space":
            k = " "
        if len(k) == 1 and k.isprintable():
            if len(self.buf) < 40:
                self.buf += k
            self.err = ""
            return
        if k != "enter":
            return
        s = self.step
        if s in ("rootpw", "pw", "pw_b"):
            if not self.buf:
                self.err = "Пароль не может быть пустым"
                return
            self.tmp[s] = self.buf
            self.step = {"rootpw": "rootpw2", "pw": "pw2", "pw_b": "pw_b2"}[s]
            self.buf = ""
        elif s in ("rootpw2", "pw2", "pw_b2"):
            first = self.PREV[s]
            if self.buf != self.tmp.get(first):
                self.err = "Пароли не совпадают — придумайте заново"
                self.step, self.buf = first, ""
                return
            val = self.tmp.pop(first)
            self.buf = ""
            if s == "rootpw2":
                self.pw["root"] = val
                self.root_ok, self.step = True, "nick"
            elif s == "pw2":
                self.pw[self.names[0]] = val
                self.step = "more"
            else:
                self.pw[self.names[1]] = val
                self.finish(app)
        elif s in ("nick", "nick2"):
            if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", self.buf) or self.buf in self.names or self.buf == "root":
                self.err = "Латиница в нижнем регистре, цифры, _ и -; первой — буква; не root и не повторять"
                return
            self.names.append(self.buf)
            self.step = "pw" if s == "nick" else "pw_b"
            self.buf = ""

    def finish(self, app):
        app.data["users"] = list(self.names)
        app.secrets = dict(self.pw)      # пароли живут только в памяти и уходят в chpasswd через stdin
        app.next()


class Disks(Screen):
    def skip(self, app):
        return app.sys.system

    title = "Разметка дисков"
    BACK = {"scan": None, "nodisk": None, "disk": None, "mode": "disk", "dual": "mode", "nofree": "mode",
            "nodual": "mode", "manual": "mode", "pick_root": "manual", "pick_esp": "pick_root",
            "boot": "mode", "plan": "boot", "c1": "plan", "c2": "c1", "c3": "c2",
            "sh_scan": "nofree", "sh_plan": "nofree", "sh_check": "sh_plan", "sh_choice": "sh_check",
            "sh_manual": "sh_choice", "sh_confirm": "sh_choice"}

    def enter(self, app, t):
        self.t0, self.phase, self.sel, self.buf, self.err = t, "scan", 0, "", ""
        self.disk, self.kind, self.boot, self.plan = None, "wipe", "grub", None
        self.root = self.esp = ""
        self.t_ready = None
        self.orig = self.shrink = self.info = self.th = None
        self.give, self.checked = 0, [False, False]

    def hints(self, app):
        p = self.phase
        if p == "sh_plan":
            return [("←/→", "±5 GB"), ("↑/↓", "±1 GB"), ("Enter", "дальше"), ("Esc", "назад")]
        if p == "sh_check":
            return [("↑/↓", "выбор"), ("Space", "отметить"), ("Enter", "дальше"), ("Esc", "назад")]
        if p == "sh_choice":
            return [("↑/↓", "выбор"), ("Enter", "выбрать"), ("Esc", "назад")]
        if p == "scan":
            return [("Esc", "назад")]
        if p in ("disk", "mode", "boot", "pick_root", "pick_esp"):
            return [("↑/↓", "выбор"), ("Enter", "выбрать"), ("Esc", "назад")]
        if p == "c3":
            return [("Enter", "подтвердить"), ("Esc", "назад")]
        return [("←/→", "выбор"), ("Enter", "подтвердить"), ("Esc", "назад")]

    def head(self, g, r, text, color=ACCENT):
        y = r.cy
        for l in wrap(text, r.cw):
            g.put(r.cx, y, l, color, bold=True)
            y += 1
        return y + 1

    def note(self, g, r, y, text, color=DIM, w=None):
        for l in wrap(text, w or r.cw):
            if y < r.cy + r.ch - 2:
                g.put(r.cx, y, l, color)
                y += 1
        return y

    def goto(self, ph, sel=0):
        if ph in ("mode", "disk") and self.shrink is not None:      # отказались от сжатия — вернуть исходный диск
            self.disk, self.shrink = self.orig, None
        if ph == "sh_scan":
            self.th, self.info = None, None
        self.phase, self.sel, self.buf, self.err = ph, sel, "", ""

    def win(self):
        return core.windows_part(self.orig or self.disk)

    @staticmethod
    def move(k, sel, n):
        if k in ("left", "up", "btab"):
            return (sel - 1) % n
        if k in ("right", "down", "tab"):
            return (sel + 1) % n
        return sel

    def candidates(self, kinds):
        return [p for p in self.disk.parts if p.kind in kinds and p.path and p.size >= (
            core.MIN_ROOT if "linux" in kinds else 64 * core.MiB)]

    def draw(self, g, r, t, app):
        s = app.sys
        if self.phase == "scan":
            el = t - self.t0
            if s.ready and self.t_ready is None:
                self.t_ready = t
            if self.t_ready is not None and t - self.t_ready > min(1.6, 0.4 + 0.3 * len(s.disks)) and el > 1.0:
                if s.error or not s.disks:
                    self.goto("nodisk")
                elif len(s.disks) == 1:
                    self.disk = s.disks[0]
                    self.goto("mode")
                else:
                    self.goto("disk")
        p = self.phase
        d = self.disk
        if p == "scan":
            y = self.head(g, r, "Самый сложный этап: нужно разметить диски. Идёт сканирование дисков…")
            g.put(r.cx, y, spinner(t), ACCENT)
            g.put(r.cx + 2, y, "читаю таблицы разделов", TEXT)
            y += 2
            if self.t_ready is not None:
                for i, dk in enumerate(s.disks):
                    if t - self.t_ready >= 0.25 * i:
                        g.put(r.cx, y, "✓ " + dk.title()[:r.cw - 4], OK)
                        y += 1
                        if dk.has_windows and t - self.t_ready >= 0.25 * i + 0.2:
                            g.put(r.cx, y, "  найден Windows, EFI: %s" % dk.esp.dev, OK)
                            y += 1
        elif p == "nodisk":
            y = self.head(g, r, "Подходящих дисков не найдено", ERR)
            y = self.note(g, r, y, s.error or "Диск с live-системой (флешку) установщик намеренно не показывает. "
                          "Нужен внутренний диск или виртуальный диск ≥ 8 GB.")
        elif p == "disk":
            y = self.head(g, r, "На какой диск устанавливаем?")
            for i, dk in enumerate(s.disks):
                cur = i == self.sel
                g.put(r.cx, y, ("▸ " if cur else "  ") + dk.title()[:r.cw - 22], ACCENT if cur else TEXT, bold=cur)
                if dk.has_windows:
                    g.put(r.cx + r.cw - 18, y, "найден Windows", (100, 156, 255))
                y += 1
            y += 1
            draw_diskbar(g, r.cx, y, r.cw, s.disks[self.sel].rows())
            draw_legend(g, r.cx, y + 3, s.disks[self.sel].rows(), 4)
        elif p == "mode":
            y = self.head(g, r, "Выберите режим разметки (%s):" % d.dev)
            rows = d.rows()
            draw_diskbar(g, r.cx, y, r.cw, rows)
            y += 3
            y += draw_legend(g, r.cx, y, rows, 5) + 1
            for i, txt in enumerate(["Автоматически — безопасно, с поиском Windows", "Вручную — для опытных (cfdisk)"]):
                g.put(r.cx, y + i, ("▸ " if i == self.sel else "  ") + txt, ACCENT if i == self.sel else TEXT,
                      bold=i == self.sel)
            if d.free_unknown:
                self.note(g, r, y + 3, "Права root не получены: свободное место не определяется.", WARN)
        elif p == "dual":
            f = d.free_usable()
            y = self.head(g, r, "Найден Windows на %s. Установить Arch рядом с ним (dualboot) в свободные %.0f GB?"
                          % (d.dev, f.size / core.GiB))
            draw_diskbar(g, r.cx, y, r.cw, d.rows())
            y += 3
            y = self.note(g, r, y, "Windows и его данные не изменятся: Arch займёт только свободное место, "
                          "загрузчик подхватит Windows сам. «Нет» — сотрёт весь диск.")
            if d.bitlocker:
                self.note(g, r, y + 1, "Windows зашифрован BitLocker: свободное место безопасно, но Arch не сможет "
                          "читать его файлы.", WARN)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, ["Нет", "Да"], self.sel)
        elif p in ("nofree", "nodual"):
            y = self.head(g, r, "Windows найден, но рядом поставить Arch нельзя", WARN)
            why = ("Свободного места меньше %d GB. Я могу освободить его сам: проверю раздел Windows, покажу схему и "
                   "аккуратно сожму его (данные не удаляются). Либо сожмите сами в Windows, либо сотрите весь диск."
                   % (core.MIN_ROOT // core.GiB)) if p == "nofree" else (
                "На диске таблица разделов %s, а dualboot в v1 работает только с GPT/UEFI." % (d.pt or "MBR"))
            self.note(g, r, y, why)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1,
                         ["Назад", "Освободить место", "Стереть весь диск"] if p == "nofree"
                         else ["Назад", "Стереть весь диск"], self.sel)
        elif p == "sh_scan":
            wp = self.win()
            y = self.head(g, r, "Проверяю раздел Windows (%s)…" % wp.dev)
            g.put(r.cx, y, spinner(t), ACCENT)
            g.put(r.cx + 2, y, "ntfs-3g.probe, ntfsresize --info — только чтение, ничего не меняется", TEXT)
            if self.th is None:
                def work(disk=self.orig, part=wp, mode=app.sys.mode):
                    self.info = core.shrink_probe(disk, part, mode)
                self.th = threading.Thread(target=work, daemon=True)
                self.th.start()
            elif self.info is not None:
                i = self.info
                self.give = max(core.MIN_ROOT, min(i.max_give, 50 * core.GiB))
                self.goto("sh_check" if i.blocked or i.max_give < core.MIN_ROOT else "sh_plan")
        elif p == "sh_plan":
            wp, i = self.win(), self.info
            self.give = max(core.MIN_ROOT, min(self.give, i.max_give))
            y = self.head(g, r, "Сколько места отдать Arch? В Windows (%s) занято ~%.0f из %.0f GB." %
                          (wp.dev, i.min_size / core.GiB, wp.size / core.GiB))
            g.put(r.cx, y, "Сейчас", DIM)
            draw_diskbar(g, r.cx, y + 1, r.cw, self.orig.rows())
            d2, _sp = core.project_shrink(self.orig, wp, self.give)
            g.put(r.cx, y + 5, "После", DIM)
            draw_diskbar(g, r.cx, y + 6, r.cw, d2.rows())
            y += 10
            g.put(r.cx, y, "Arch Linux:", TEXT)
            g.put(r.cx + 13, y, "◀ %d GB ▶" % (self.give // core.GiB), ACCENT, bold=True)
            g.put(r.cx + 28, y, "Windows останется: %.0f GB" % ((wp.size - self.give) / core.GiB), TEXT)
            self.note(g, r, y + 1, "от %d до %d GB. Для рабочего стола и игр удобно 50–100 GB." %
                      (core.MIN_ROOT // core.GiB, i.max_give // core.GiB))
        elif p == "sh_check":
            i = self.info
            y = self.head(g, r, "Проверка перед сжатием Windows")
            for c in i.checks:
                sym, col = {"ok": ("✓", OK), "bad": ("✗", ERR), "warn": ("!", WARN), "info": ("•", DIM)}[c.state]
                g.put(r.cx, y, "%s %s" % (sym, c.label), col, bold=c.state == "bad")
                y += 1
                if c.state in ("bad", "warn") and c.detail:
                    y = self.note(g, r, y, c.detail, WARN if c.state == "warn" else TEXT, r.cw - 2)
            y += 1
            g.put(r.cx, y, "Отметьте, что вы сделали (Space):", ACCENT2, bold=True)
            for j, txt in enumerate(["Сделал резервную копию важных данных Windows",
                                     "Ноутбук на зарядке (сжатие нельзя прерывать)"]):
                cur = j == self.sel
                g.put(r.cx, y + 1 + j, "%s[%s] %s" % ("▸ " if cur else "  ", "x" if self.checked[j] else " ", txt),
                      ACCENT if cur else TEXT, bold=cur)
        elif p == "sh_choice":
            i = self.info
            y = self.head(g, r, "Как освободим место?")
            ok = not i.blocked and all(self.checked) and i.max_give >= core.MIN_ROOT
            opts = [("Сжать автоматически (рекомендуется)" + ("" if ok else "  — недоступно"),
                     "Пробный прогон → копия таблицы разделов → настоящее сжатие NTFS. Файлы не удаляются." if ok else
                     ("Недоступно: исправьте красное в проверке." if i.blocked else "Недоступно: отметьте чек-лист (Esc)."),
                     OK if ok else DIM),
                    ("Сожму сам в Windows", "Покажу пошаговую инструкцию. Самый надёжный способ, если волнуетесь.", TEXT),
                    ("Назад", "", TEXT)]
            for j, (n, dsc, col) in enumerate(opts):
                cur = j == self.sel
                g.put(r.cx, y + j, ("▸ " if cur else "  ") + n, (ACCENT if cur else col), bold=cur)
            self.note(g, r, y + 4, opts[self.sel][1], opts[self.sel][2] if self.sel == 0 else DIM)
            if self.err:
                g.put(r.cx, r.cy + r.ch - 1, self.err, ERR)
        elif p == "sh_manual":
            wp = self.win()
            y = self.head(g, r, "Как сжать Windows самому (займёт 5 минут)")
            steps = ["Загрузитесь в Windows. Резервная копия важного — обязательно.",
                     "Отключите быстрый запуск: командная строка от администратора → powercfg /h off.",
                     "Win+R → diskmgmt.msc → правый клик по диску C: → «Сжать том».",
                     "Введите размер: %d GB (≥ %d) → «Сжать». Оставшееся место НЕ форматируйте." %
                     (max(core.MIN_ROOT, self.give or 50 * core.GiB) // core.GiB, core.MIN_ROOT // core.GiB),
                     "Выключите ПК через «Завершение работы» и снова загрузитесь с флешки Arch."]
            for j, st in enumerate(steps):
                y = self.note(g, r, y, "%d. %s" % (j + 1, st), TEXT)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, ["Назад", "Выйти из установщика"], self.sel)
        elif p == "sh_confirm":
            wp, sp = self.win(), None
            y = self.head(g, r, "Последнее предупреждение", ERR)
            lines = ["Раздел Windows (%s) будет сжат на %d GB. Файлы не удаляются, но операция необратима, "
                     "а отключение питания посреди сжатия может повредить Windows." % (wp.dev, self.give // core.GiB),
                     "Копия таблицы разделов сохранится в новой системе (/root/aster-gpt-backup-*.bin).",
                     "Дальше я сам создам раздел Arch в освободившемся месте — повторных вопросов о разметке не будет."]
            for ln in lines:
                y = self.note(g, r, y, "• " + ln, TEXT)
            g.put(r.cx, y + 1, "Введите слово yes, чтобы сжать Windows и продолжить:", ERR, bold=True)
            draw_field(g, r.cx, y + 3, 24, self.buf, False, True, t)
            if self.err:
                g.put(r.cx, y + 4, self.err, ERR)
        elif p == "boot":
            y = self.head(g, r, "Выберите загрузчик:")
            opts = [("GRUB", "Привычный загрузчик, сам находит Windows через os-prober. Рекомендуется для dualboot."),
                    ("systemd-boot", "Проще и быстрее. Ядра лежат в EFI-разделе: при dualboot с Windows нужно ≥ 200 MB "
                                     "свободно в нём (проверим до разметки).")]
            for i, (n, _) in enumerate(opts):
                g.put(r.cx, y + i, ("▸ " if i == self.sel else "  ") + n, ACCENT if i == self.sel else TEXT,
                      bold=i == self.sel)
            self.note(g, r, y + 3, opts[self.sel][1])
            if self.err:
                g.put(r.cx, r.cy + r.ch - 1, self.err, ERR)
        elif p == "manual":
            y = self.head(g, r, "Ручная разметка")
            y = self.note(g, r, y, "Откроется cfdisk: создайте раздел «Linux filesystem» (≥ %d GB) и, если EFI-раздела "
                          "ещё нет, раздел «EFI System» (≥ 512 MB). Сохраните (Write) и выйдите (Quit)."
                          % (core.MIN_ROOT // core.GiB), TEXT)
            draw_diskbar(g, r.cx, y + 1, r.cw, d.rows())
            y += 4
            draw_legend(g, r.cx, y, d.rows(), 4)
            if self.err:
                g.put(r.cx, r.cy + r.ch - 3, self.err, WARN)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, ["Открыть cfdisk", "Продолжить"], self.sel)
        elif p in ("pick_root", "pick_esp"):
            root = p == "pick_root"
            y = self.head(g, r, "Какой раздел станет корневым (/)? Он будет ОТФОРМАТИРОВАН." if root else
                          "Какой раздел использовать как EFI?")
            cands = self.candidates({"linux", "other"} if root else {"esp"})
            if not cands:
                self.note(g, r, y, "Подходящих разделов нет. Вернитесь (Esc) и создайте их в cfdisk.", ERR)
            for i, c in enumerate(cands):
                cur = i == self.sel
                g.put(r.cx, y + i, ("▸ " if cur else "  ") + "%-14s %-9s %s" % (c.dev, c.fs or "—", fmt_size(c.size / core.GiB)),
                      ACCENT if cur else TEXT, bold=cur)
        elif p == "plan":
            y = self.head(g, r, "Вот что получится после разметки:")
            rows = self.plan.after_rows()
            draw_diskbar(g, r.cx, y, r.cw, rows)
            y += 3
            y += draw_legend(g, r.cx, y, rows, 5)
            pl = self.plan
            if pl.mode == "wipe" and any(q.kind != "free" for q in d.parts):
                names = ", ".join(sorted({q.row()["name"] for q in d.parts if q.kind not in ("free", "msr")}))
                g.put(r.cx, y + 1, ("Windows будет УДАЛЁН вместе со всеми данными." if d.has_windows else
                                    "Всё на диске будет стёрто: %s" % names)[:r.cw], ERR, bold=True)
            elif pl.mode == "wipe":
                g.put(r.cx, y + 1, "Диск будет разбит заново.", WARN)
            elif pl.shrink:
                g.put(r.cx, y + 1, ("Сначала будет сжат Windows на %.0f GB, затем создан раздел Arch." %
                                    (pl.shrink.give / core.GiB))[:r.cw], WARN, bold=True)
            if self.err:
                g.put(r.cx, r.cy + r.ch - 3, self.err, ERR)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, ["Изменить", "Продолжить"], self.sel)
        elif p == "c1":
            self.head(g, r, "Применить эту разметку?")
            draw_buttons(g, r.cx + r.cw // 2, r.cy + 3, ["Нет", "Да"], self.sel)
        elif p == "c2":
            pl = self.plan
            msg = {"wipe": "Точно? ВСЕ ДАННЫЕ на %s будут удалены без возможности восстановления." % d.dev,
                   "free": "Точно? Будет создан новый раздел в свободном месте. Windows не изменится, но резервная "
                           "копия важных данных не помешает.",
                   "manual": "Точно? Раздел %s будет отформатирован: все данные на нём пропадут." % pl.root}[pl.mode]
            self.head(g, r, msg, WARN)
            draw_buttons(g, r.cx + r.cw // 2, r.cy + 5, ["Нет", "Да"], self.sel)
        elif p == "c3":
            y = self.head(g, r, "Последнее подтверждение. Введите слово yes, чтобы продолжить:", ERR)
            draw_field(g, r.cx, y, 24, self.buf, False, True, t)
            if self.err:
                g.put(r.cx, y + 1, self.err, ERR)

    def make_plan(self, app):
        try:
            if self.kind == "wipe":
                self.plan = core.plan_wipe(self.disk, self.boot)
            elif self.kind == "free":
                self.plan = core.plan_free(self.disk, self.boot, self.shrink)
            else:
                self.plan = core.plan_manual(self.disk, self.boot, self.root, self.esp)
            self.goto("plan", 1)
        except ValueError as e:
            self.err = str(e)

    def key(self, app, k):
        p = self.phase
        d = self.disk
        if k == "esc":
            back = self.BACK[p]
            if back is None:
                app.back()
            else:
                self.goto(back)
            return
        if p == "disk":
            n = len(app.sys.disks)
            if k == "up":
                self.sel = (self.sel - 1) % n
            elif k in ("down", "tab"):
                self.sel = (self.sel + 1) % n
            elif k == "enter":
                self.disk = app.sys.disks[self.sel]
                self.goto("mode")
        elif p == "mode":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 1:
                    self.kind = "manual"
                    self.goto("manual")
                elif d.has_windows:
                    if d.pt != "gpt":
                        self.goto("nodual")
                    elif d.free_usable():
                        self.goto("dual", 1)
                    else:
                        self.goto("nofree")
                else:
                    self.kind = "wipe"
                    self.goto("boot", 1)
        elif p == "dual":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                self.kind = "free" if self.sel == 1 else "wipe"
                self.goto("boot", 0 if self.kind == "free" else 1)
        elif p in ("nofree", "nodual"):
            n = 3 if p == "nofree" else 2
            if k in ("left", "right", "tab", "btab", "up", "down"):
                self.sel = self.move(k, self.sel, n)
            elif k == "enter":
                if self.sel == 0:
                    self.goto("mode")
                elif n == 3 and self.sel == 1:
                    self.orig = self.disk
                    self.goto("sh_scan")
                else:
                    self.kind = "wipe"
                    self.goto("boot", 1)
        elif p == "sh_plan":
            step = {"left": -5, "right": 5, "down": -1, "up": 1}.get(k)
            if step:
                self.give = self.give + step * core.GiB
                self.give = max(core.MIN_ROOT, min(self.give, self.info.max_give))
            elif k == "enter":
                self.goto("sh_check")
        elif p == "sh_check":
            if k in ("up", "down", "tab"):
                self.sel = 1 - self.sel
            elif k == "space":
                self.checked[self.sel] = not self.checked[self.sel]
            elif k == "enter":
                self.goto("sh_choice", 1 if self.info.blocked or not all(self.checked) else 0)
        elif p == "sh_choice":
            if k in ("up", "left", "btab"):
                self.sel = (self.sel - 1) % 3
            elif k in ("down", "right", "tab"):
                self.sel = (self.sel + 1) % 3
            elif k == "enter":
                i = self.info
                ok = not i.blocked and all(self.checked) and i.max_give >= core.MIN_ROOT
                if self.sel == 0:
                    if ok:
                        self.goto("sh_confirm")
                    else:
                        self.err = "Автоматическое сжатие недоступно: исправьте проверку (Esc) или выберите ручной способ."
                elif self.sel == 1:
                    self.goto("sh_manual")
                else:
                    self.goto("sh_plan" if not i.blocked else "nofree")
        elif p == "sh_manual":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 0:
                    self.goto("sh_choice")
                else:
                    app.quit("Сожмите раздел Windows (инструкция выше) и запустите установщик снова.")
        elif p == "sh_confirm":
            if k == "backspace":
                self.buf = self.buf[:-1]
            elif len(k) == 1 and k.isprintable() and len(self.buf) < 12:
                self.buf += k
                self.err = ""
            elif k == "enter":
                if self.buf.strip().lower() == "yes":
                    wp = self.win()
                    self.disk, self.shrink = core.project_shrink(self.orig, wp, self.give)
                    self.kind = "free"
                    self.goto("boot", 0)
                else:
                    self.err = "Нужно ввести: yes"
        elif p == "boot":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                self.boot = "grub" if self.sel == 0 else "systemd-boot"
                self.make_plan(app)
        elif p == "manual":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 0:
                    if app.sys.mode == "real":
                        app.external = ["cfdisk", d.path]
                    else:
                        self.err = "В демо и dry-run cfdisk не запускается (диск не изменяется)."
                else:
                    self.goto("pick_root")
        elif p in ("pick_root", "pick_esp"):
            root = p == "pick_root"
            cands = self.candidates({"linux", "other"} if root else {"esp"})
            if k == "up" and cands:
                self.sel = (self.sel - 1) % len(cands)
            elif k in ("down", "tab") and cands:
                self.sel = (self.sel + 1) % len(cands)
            elif k == "enter" and cands:
                if root:
                    self.root = cands[self.sel].path
                    self.goto("pick_esp")
                else:
                    self.esp = cands[self.sel].path
                    self.goto("boot", 0)
        elif p == "plan":
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 0:
                    self.goto("mode")
                elif self.shrink is not None:          # всё уже подтверждено на экране сжатия
                    self.finish(app)
                else:
                    self.goto("c1")
        elif p in ("c1", "c2"):
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                self.goto("plan" if self.sel == 0 else ("c2" if p == "c1" else "c3"))
        elif p == "c3":
            if k == "backspace":
                self.buf = self.buf[:-1]
            elif len(k) == 1 and k.isprintable() and len(self.buf) < 12:
                self.buf += k
                self.err = ""
            elif k == "enter":
                if self.buf.strip().lower() == "yes":
                    self.finish(app)
                else:
                    self.err = "Нужно ввести: yes"

    def finish(self, app):
        app.data["plan"] = self.plan
        app.data["disk"] = self.plan.describe()
        app.data["boot"] = "GRUB" if self.plan.boot == "grub" else "systemd-boot"
        app.data["dual"] = self.plan.windows
        app.data["shrunk"] = self.plan.shrink is not None
        app.next()

    def after_external(self, app):
        try:
            app.sys.rescan()
            self.disk = next(x for x in app.sys.disks if x.path == self.disk.path)
        except Exception as e:      # noqa: BLE001
            self.err = "Не удалось перечитать диск: %s" % e
        self.goto("manual", 1)


class Compositor(Screen):
    title = "Композитор"

    def enter(self, app, t):
        self.cur = 0

    def hints(self, app):
        return [("↑/↓", "выбор"), ("Enter", "выбрать"), ("Esc", "назад")]

    def draw(self, g, r, t, app):
        lw = 26
        y = r.cy
        for i, c in enumerate(core.COMPOSITORS):
            sel = i == self.cur
            g.put(r.cx, y, ("▸ " if sel else "  ") + c.name[:lw - 8], ACCENT if sel else TEXT, bold=sel)
            if c.tag != "TTY":
                g.put(r.cx + lw - 4, y, c.tag, DIM)
            y += 1
        y += 1
        for l in wrap(core.WM_HELP.replace("\n", " "), lw):
            if y < r.cy + r.ch:
                g.put(r.cx, y, l, DIM)
                y += 1
        c = core.COMPOSITORS[self.cur]
        x = r.cx + lw + 3
        for yy in range(r.cy, r.cy + r.ch):
            g.put(x - 2, yy, "│", FIELD_ON)
        w = r.cw - lw - 3
        g.put(x, r.cy, "%s [%s]" % (c.name, c.tag) if c.tag != "TTY" else c.name, ACCENT, bold=True)
        yy = r.cy + 2
        for l in wrap(c.short, w):
            g.put(x, yy, l, ACCENT2, bold=True)
            yy += 1
        yy += 1
        for l in wrap(c.desc, w):
            g.put(x, yy, l)
            yy += 1
        if c.compat:
            yy += 1
            g.put(x, yy, "Совместимость:", OK, bold=True)
            yy += 1
            for l in wrap(c.compat, w):
                g.put(x, yy, l, OK)
                yy += 1

    def key(self, app, k):
        n = len(core.COMPOSITORS)
        if k == "up":
            self.cur = (self.cur - 1) % n
        elif k in ("down", "tab"):
            self.cur = (self.cur + 1) % n
        elif k == "esc":
            app.back()
        elif k == "enter":
            app.data["comp"] = core.COMPOSITORS[self.cur].name
            app.data["qs"] = core.COMPOSITORS[self.cur].qs
            app.next()


class ShellPick(Screen):
    title = "Шелл"

    def skip(self, app):
        return not app.data.get("qs", True)

    def options(self, app):
        c = app.data.get("comp")
        return [s for s in core.SHELLS if s.wms is None or c in s.wms]

    def enter(self, app, t):
        self.cur = 0

    def hints(self, app):
        return [("↑/↓", "выбор"), ("Enter", "выбрать"), ("Esc", "назад")]

    def draw(self, g, r, t, app):
        y = r.cy
        for l in wrap("Вы выбрали %s, теперь задайте внешний вид вашей системе:" % app.data.get("comp"), r.cw):
            g.put(r.cx, y, l, ACCENT, bold=True)
            y += 1
        y += 1
        opts = self.options(app)
        self.cur = min(self.cur, len(opts) - 1)
        for i, s in enumerate(opts):
            sel = i == self.cur
            g.put(r.cx, y, "(•)" if sel else "( )", ACCENT if sel else DIM)
            g.put(r.cx + 4, y, s.name, ACCENT if sel else TEXT, bold=sel)
            y += 1
        y += 1
        s = opts[self.cur]
        for l in wrap(s.short, r.cw):
            g.put(r.cx, y, l, ACCENT2, bold=True)
            y += 1
        for l in wrap(s.desc, r.cw):
            g.put(r.cx, y, l, TEXT)
            y += 1
        if s.wms is not None:
            for j, l in enumerate(wrap("! Автоустановка шеллов пока заглушка: выбор запомнится, ставится композитор.",
                                       r.cw)):
                g.put(r.cx, y + 1 + j, l, WARN)

    def key(self, app, k):
        n = len(self.options(app))
        if k == "up":
            self.cur = (self.cur - 1) % n
        elif k in ("down", "tab"):
            self.cur = (self.cur + 1) % n
        elif k == "esc":
            app.back()
        elif k == "enter":
            app.data["shell"] = self.options(app)[self.cur].name
            app.next()


class Software(Screen):
    title = "Программы"
    LW = 34

    def enter(self, app, t):
        self.q, self.cur, self.top = "", 0, 0
        self.sel = {s.name for s in core.SOFTWARE if s.on}

    def hints(self, app):
        return [("↑/↓", "выбор"), ("Space", "отметить"), ("печатайте", "поиск"), ("Enter", "далее"), ("Esc", "назад")]

    def items(self):
        q = self.q.lower()
        return [s for s in core.SOFTWARE if not q or q in s.name.lower() or q in s.cat.lower() or q in s.short.lower()]

    def rows(self, items):
        if self.q:
            return [("i", s) for s in items]
        out = []
        for c in core.CATS:
            grp = [s for s in items if s.cat == c]
            if grp:
                out.append(("h", c))
                out += [("i", s) for s in grp]
        return out

    def draw(self, g, r, t, app):
        g.put(r.cx, r.cy, "Поиск:", ACCENT2, bold=True)
        draw_field(g, r.cx + 7, r.cy, 20, self.q, False, True, t)
        g.put(r.cx + 29, r.cy, "выбрано: %d" % len(self.sel), OK)
        items = self.items()
        rows = self.rows(items)
        room = r.ch - 2
        self.cur = max(0, min(self.cur, len(items) - 1))
        cur_item = items[self.cur] if items else None
        cur_row = next((i for i, (k, v) in enumerate(rows) if k == "i" and v is cur_item), 0)
        if cur_row < self.top:
            self.top = cur_row
        if cur_row >= self.top + room:
            self.top = cur_row - room + 1
        if not items:
            g.put(r.cx, r.cy + 2, "Ничего не найдено", DIM)
        for n in range(room):
            i = self.top + n
            if i >= len(rows):
                break
            kind, v = rows[i]
            y = r.cy + 2 + n
            if kind == "h":
                g.put(r.cx, y, "— %s —" % v, ACCENT2, bold=True)
                continue
            cur = v is cur_item
            on = v.name in self.sel
            g.put(r.cx, y, "▸" if cur else " ", ACCENT)
            g.put(r.cx + 2, y, "[x]" if on else "[ ]", OK if on else DIM)
            g.put(r.cx + 6, y, v.name[:self.LW - 7], ACCENT if cur else TEXT, bold=cur)
        x = r.cx + self.LW + 2
        for yy in range(r.cy + 2, r.cy + r.ch):
            g.put(x - 2, yy, "│", FIELD_ON)
        w = r.cw - self.LW - 2
        if cur_item:
            s = cur_item
            g.put(x, r.cy + 2, s.name[:w], ACCENT, bold=True)
            yy = r.cy + 3
            g.put(x, yy, "[%s]" % {"pacman": "pacman", "aur": "AUR", "flatpak": "flatpak", "github": "GitHub"}[s.src], DIM)
            yy += 1
            for l in wrap(s.short, w):
                g.put(x, yy, l, ACCENT2, bold=True)
                yy += 1
            yy += 1
            for l in wrap(s.desc, w):
                if yy < r.cy + r.ch - 3:
                    g.put(x, yy, l)
                    yy += 1
        for j, l in enumerate(wrap("Уже ставится: " + core.PREINSTALLED, w)[:3]):
            g.put(x, r.cy + r.ch - 3 + j, l, DIM)

    def key(self, app, k):
        items = self.items()
        n = len(items)
        if k == "up":
            self.cur = max(0, self.cur - 1)
        elif k == "down":
            self.cur = min(max(0, n - 1), self.cur + 1)
        elif k == "pgup":
            self.cur = max(0, self.cur - 6)
        elif k == "pgdn":
            self.cur = min(max(0, n - 1), self.cur + 6)
        elif k == "space":
            if items:
                self.sel ^= {items[self.cur].name}
        elif k == "backspace":
            self.q = self.q[:-1]
        elif k == "esc":
            app.back()
        elif k == "enter":
            app.data["software"] = [s.name for s in core.SOFTWARE if s.name in self.sel]
            app.next()
        elif len(k) == 1 and k.isprintable() and len(self.q) < 20:
            self.q += k
            self.cur = self.top = 0


class AurHelper(Screen):
    title = "AUR-помощник"

    def enter(self, app, t):
        self.cur = 0

    def hints(self, app):
        return [("↑/↓", "выбор"), ("Enter", "выбрать"), ("Esc", "назад")]

    def draw(self, g, r, t, app):
        y = r.cy
        for l in wrap("Для программ из AUR нужен помощник. Какой установить?", r.cw):
            g.put(r.cx, y, l, ACCENT, bold=True)
            y += 1
        y += 1
        for i, (n, _, _, _) in enumerate(core.AUR_HELPERS):
            sel = i == self.cur
            g.put(r.cx, y, "(•)" if sel else "( )", ACCENT if sel else DIM)
            g.put(r.cx + 4, y, n, ACCENT if sel else TEXT, bold=sel)
            y += 1
        y += 1
        _, _, short, desc = core.AUR_HELPERS[self.cur]
        for l in wrap(short, r.cw):
            g.put(r.cx, y, l, ACCENT2, bold=True)
            y += 1
        for l in wrap(desc, r.cw):
            g.put(r.cx, y, l)
            y += 1
        for l in wrap("AUR — пользовательские пакеты без проверки Arch. Помощник нужен и для программ из AUR, "
                      "которые вы выбрали.", r.cw):
            if y < r.cy + r.ch:
                g.put(r.cx, y + 1, l, DIM)
                y += 1

    def key(self, app, k):
        n = len(core.AUR_HELPERS)
        if k == "up":
            self.cur = (self.cur - 1) % n
        elif k in ("down", "tab"):
            self.cur = (self.cur + 1) % n
        elif k == "esc":
            app.back()
        elif k == "enter":
            app.data["aur"] = core.AUR_HELPERS[self.cur][0]
            app.next()


class Summary(Screen):
    title = "Итог"

    def enter(self, app, t):
        self.sel = 0

    def hints(self, app):
        return [("←/→", "выбор"), ("Enter", "подтвердить"), ("Esc", "назад")]

    def draw(self, g, r, t, app):
        d = app.data
        y = r.cy
        g.put(r.cx, y, "Всё готово! Небольшой итог:" if app.sys.system else "Мы полностью готовы к установке! Небольшой итог:", ACCENT, bold=True)
        y += 2
        sw = d.get("software", [])
        rows = [] if app.sys.system else [
            ("Разметка дисков", d.get("disk", "—")),
            ("Загрузчик", d.get("boot", "—")),
            ("Пользователи", ", ".join(["root"] + d.get("users", []))),
        ]
        rows += [
            ("Рабочий стол", d.get("comp", "—") + ("" if d.get("qs") else " (со своим интерфейсом)")),
            ("Шелл", d.get("shell", "—") if d.get("qs") else "не нужен"),
            ("AUR-помощник", d.get("aur", "—")),
            ("Часовой пояс", app.sys.tz) if not app.sys.system else ("Пользователь", core.real_user()),
            ("Софт", "%d шт.: %s" % (len(sw), ", ".join(sw[:4]) + (" …" if len(sw) > 4 else ""))),
        ]
        for k, v in rows:
            g.put(r.cx, y, "• %s:" % k, ACCENT2, bold=True)
            for l in wrap(v, r.cw - len(k) - 5):
                if y < r.cy + r.ch - 2:
                    g.put(r.cx + len(k) + 4, y, l, TEXT)
                    y += 1
        draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1, ["Отмена", "Начать"], self.sel)

    def key(self, app, k):
        if toggle_key(k):
            self.sel = 1 - self.sel
        elif k == "esc":
            app.back()
        elif k == "enter":
            if self.sel == 1:
                app.next()
            else:
                app.quit("Установка отменена.")


class Run(Screen):
    """Общий экран выполнения шагов (этапы 9 и 10)."""
    kind = "base"

    def enter(self, app, t):
        self.t_done = None
        self.sel = 1
        self.w = app.start_worker(self.kind)

    def can_retry(self):
        # повторять безопасно только ошибку первого шага (проверки): диск ещё не тронут
        return bool(self.w.error) and self.w.cur == 0

    def hints(self, app):
        if self.can_retry():
            return [("←/→", "выбор"), ("Enter", "подтвердить")]
        if self.w.error:
            return [("Enter", "выйти")]
        return [("Ctrl+C", "прервать (опасно)")]

    def draw(self, g, r, t, app):
        w = self.w
        n = len(w.steps)
        done = sum(1 for s in w.status if s in ("ok", "fail"))
        y = r.cy
        if w.error:
            g.put(r.cx, y, "✗ Установка прервалась", ERR, bold=True)
        elif w.finished:
            g.put(r.cx, y, "✓ Готово", OK, bold=True)
        else:
            g.put(r.cx, y, spinner(t), ACCENT)
            g.put(r.cx + 2, y, w.steps[min(w.cur, n - 1)].title, TEXT, bold=True)
        g.put(r.cx + r.cw - 12, y, "шаг %d/%d" % (min(n, done + (0 if w.finished else 1)), n), DIM)
        draw_progress(g, r.cx, y + 2, r.cw, (done + (0 if w.finished else 0.4)) / n)
        if w.error:
            yy = y + 4
            for l in wrap(w.error, r.cw)[:7]:
                g.put(r.cx, yy, l, ERR)
                yy += 1
            g.put(r.cx, yy + 1, "Журнал: %s" % core.LOG_PATH, DIM)
            if self.can_retry():
                draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 5, ["Выйти", "Повторить"], self.sel)
        else:
            room = r.ch - 8
            top = max(0, min(w.cur - room // 2, n - room))
            for i in range(top, min(n, top + room)):
                yy = y + 4 + i - top
                st = w.status[i]
                mark, col = {"ok": ("✓", OK), "fail": ("✗", ERR), "run": (spinner(t), ACCENT),
                             "wait": ("·", DIM)}[st]
                g.put(r.cx, yy, mark, col)
                g.put(r.cx + 2, yy, w.steps[i].title[:r.cw - 3], TEXT if st != "wait" else DIM, bold=st == "run")
        for j, (lvl, s) in enumerate(list(w.lines)[-3:]):
            col = {"err": ERR, "warn": WARN, "ok": OK, "run": DIM}.get(lvl, DIM)
            g.put(r.cx, r.cy + r.ch - 3 + j, ("> " + s)[:r.cw], col)
        if w.finished and not w.error:
            if self.t_done is None:
                self.t_done = t
            elif t - self.t_done > 1.2:
                app.next()

    def key(self, app, k):
        if not self.w.error:
            return
        if self.can_retry():
            if toggle_key(k):
                self.sel = 1 - self.sel
            elif k == "enter":
                if self.sel == 1:
                    self.t_done = None
                    self.w = app.start_worker(self.kind)
                else:
                    app.quit("Установка прервалась. Журнал: %s" % core.LOG_PATH)
        elif k == "enter":
            app.quit("Установка прервалась. Журнал: %s" % core.LOG_PATH)


class Install(Run):
    title = "Установка"
    kind = "base"

    def skip(self, app):
        return app.sys.system


class PostInstall(Run):
    title = "Настройка системы"
    kind = "post"


class Finish(Screen):
    title = "Готово"

    def enter(self, app, t):
        self.sel = 1

    def hints(self, app):
        return [("←/→", "выбор"), ("Enter", "подтвердить")]

    def draw(self, g, r, t, app):
        d = app.data
        y = r.cy
        g.put(r.cx, y, "Готово!" if app.sys.system else "Aster установлен!", ACCENT, bold=True)
        y += 2
        if app.sys.system and d.get("update"):
            txt = ("Aster обновлён. Quickshell сам перечитывает файлы шелла; если что-то выглядит странно — "
                   "перезапустите: pkill quickshell; qs -c aster")
        elif app.sys.system:
            comp = next((c for c in core.COMPOSITORS if c.name == d.get("comp")), None)
            txt = ("Пакеты установлены. Менеджер входа я не включал — чтобы запускать рабочий стол при загрузке: "
                   "sudo systemctl enable %s. Либо запустите композитор из TTY командой, например, Hyprland." %
                   (comp.dm if comp and comp.dm else "ваш_менеджер_входа"))
        else:
            txt = ("Извлеките установочный носитель и перезагрузитесь, чтобы войти в новую систему. "
                   "Вход — с пользователем %s." % (d.get("users") or ["—"])[0])
        for l in wrap(txt, r.cw):
            g.put(r.cx, y, l)
            y += 1
        y += 1
        if d.get("shrunk") and not app.sys.system:
            g.put(r.cx, y, "• Windows при первой загрузке может запустить проверку диска — это нормально.", WARN)
            y += 1
        if d.get("dual") and not app.sys.system:
            g.put(r.cx, y, "• В меню загрузки появятся Arch Linux и Windows.", OK)
            y += 1
        if not d.get("update"):
            g.put(r.cx, y, "• Рабочий стол: %s" % d.get("comp", "—"), TEXT)
            y += 1
        failed = app.ctx.failed if app.ctx else []
        if failed:
            for l in wrap("! Не поставились: %s. Команды лежат в ~/aster-retry.sh" % ", ".join(f[0] for f in failed), r.cw):
                g.put(r.cx, y, l, WARN)
                y += 1
        if app.sys.mode != "demo":
            g.put(r.cx, y, "Журнал: %s" % (core.LOG_PATH if app.sys.system else "/var/log/aster-install.log"), DIM)
        draw_buttons(g, r.cx + r.cw // 2, r.cy + r.ch - 1,
                     ["Выйти", "Перезагрузить"] if app.sys.system else ["Остаться в live-системе", "Перезагрузить"], self.sel)

    def key(self, app, k):
        if toggle_key(k):
            self.sel = 1 - self.sel
        elif k == "enter":
            if self.sel == 1:
                app.reboot = app.sys.mode == "real"
                app.quit("" if app.reboot else "(%s) Здесь система бы перезагрузилась." % app.sys.mode)
            else:
                app.quit("Готово." if app.sys.system else "Вы остались в live-системе.")


# ── приложение ───────────────────────────────────────────────────────
MODE_TAG = {"demo": "ДЕМО · система не затрагивается", "dry": "DRY-RUN · команды только печатаются", "real": ""}


class App:
    def __init__(self, opts, mode="demo"):
        self.opts = opts
        self.data, self.secrets = {}, {}
        self.sys = Sys(mode, getattr(opts, "windows", True), getattr(opts, "system", False),
                       getattr(opts, "free", True))
        self.screens = [Welcome(), Users(), Disks(), Compositor(), ShellPick(), Software(), AurHelper(),
                        Summary(), Install(), PostInstall(), Finish()]
        self.idx, self.done, self.msg, self.t = 0, False, "", 0.0
        self.canvases = {}
        self.external, self.reboot = None, False
        self.ctx = self.cfg = self.steps = None
        self.workers = {}
        self.screens[0].enter(self, 0.0)

    def quit(self, msg=""):
        self.done, self.msg = True, msg

    def _go(self, i):
        self.idx = i
        self.screens[i].enter(self, self.t)

    def next(self):
        i = self.idx + 1
        while i < len(self.screens) and self.screens[i].skip(self):
            i += 1
        if i >= len(self.screens):
            self.quit()
        else:
            self._go(i)

    def back(self):
        i = self.idx - 1
        while i >= 0 and self.screens[i].skip(self):
            i -= 1
        if i >= 0 and self.idx < 8:
            self._go(i)

    def key(self, k):
        self.screens[self.idx].key(self, k)

    def after_external(self):
        scr = self.screens[self.idx]
        if hasattr(scr, "after_external"):
            scr.after_external(self)

    # настоящая работа: конфигурация → шаги → фоновый поток
    def build(self):
        d = self.data
        comp = next(c for c in core.COMPOSITORS if c.name == d["comp"])
        soft = [s for s in core.SOFTWARE if s.name in d.get("software", [])]
        if self.sys.system:
            self.cfg = core.Config(None, [(core.real_user(), "")], "", comp, d.get("shell", ""), soft,
                                   d.get("aur", "yay"), "UTC", system=True, update=bool(d.get("update")))
        else:
            users = [(n, self.secrets[n]) for n in d["users"]]
            self.cfg = core.Config(d["plan"], users, self.secrets["root"], comp, d.get("shell", ""), soft,
                                   d.get("aur", "yay"), self.sys.tz)
        runner = core.Runner(self.sys.mode)
        self.ctx = core.Ctx(runner, self.cfg)
        self.steps = core.build_steps(self.cfg)

    def start_update(self):
        """Быстрый пункт: только обновить Aster (git pull + install.sh), минуя все вопросы."""
        self.data.update(comp="Hyprland", qs=True, shell="Aster Shell [BETA]", software=[], aur="yay", update=True)
        self.build()
        self._go(next(i for i, sc in enumerate(self.screens) if isinstance(sc, PostInstall)))

    def start_worker(self, kind):
        if self.ctx is None:
            self.build()
        steps = self.steps[0] if kind == "base" else self.steps[1]
        w = core.Worker(steps, self.ctx)
        self.workers[kind] = w
        w.start()
        return w

    def header(self, g, cols, hf, t):
        if hf <= 1:
            s = "* Aster"
            g.put((cols - len(s)) // 2, 1, s, ACCENT, bold=True)
            return
        fw = hf * 2 + 2
        cv = self.canvases.get((fw, hf))
        if cv is None:
            cv = self.canvases[(fw, hf)] = intro.Canvas(fw, hf)
        cv.clear()
        intro.draw_flower(cv, t, 1.0, 1.0)
        total = fw + 3 + 29
        x0 = (cols - total) // 2
        for y in range(hf):
            for x in range(fw):
                if cv.ch[y][x] != " " and cv.co[y][x]:
                    g.put(x0 + x, 1 + y, cv.ch[y][x], cv.co[y][x])
        ty = 1 + (hf - 7) // 2
        cur = x0 + fw + 3
        for k, chx in enumerate("Aster"):
            col = intro.mix((255, 95, 175), (255, 190, 225), k / 4)
            for ry, row in enumerate(BIG[chx]):
                for cx, c in enumerate(row):
                    if c == "#":
                        g.put(cur + cx, ty + ry, "#", col)
            cur += 6
        if hf >= 9:
            g.put(x0 + fw + 3, ty + 7, "установщик Archlinux", DIM)

    def render(self, cols, rows, t):
        self.t = t
        g = Grid(cols, rows)
        g.fill(0, 0, cols, rows, BG)
        if cols < 70 or rows < 24:
            msg = "Увеличьте окно терминала (нужно минимум 70x24, сейчас %dx%d)" % (cols, rows)
            g.put(max(0, (cols - len(msg)) // 2), rows // 2, msg, WARN)
            return g
        hf = 11 if rows >= 42 else 9 if rows >= 36 else 7 if rows >= 32 else 1
        ww = min(78, cols - 2)
        wx = (cols - ww) // 2
        wy = 1 + hf + 1
        hw = min(22, rows - wy - 2)
        self.header(g, cols, hf, t)
        scr = self.screens[self.idx]
        hidden = [i for i, sc in enumerate(self.screens) if self.sys.system and isinstance(sc, (Users, Disks, Install))]
        stage = self.idx + 1 - sum(1 for i in hidden if i < self.idx)
        tag = MODE_TAG[self.sys.mode] or ("из установленной системы" if self.sys.system else "")
        draw_window(g, wx, wy, ww, hw, scr.title, "Этап %d из %d" % (stage, len(self.screens) - len(hidden)), tag)
        r = SimpleNamespace(x=wx, y=wy, w=ww, h=hw, cx=wx + 3, cy=wy + 2, cw=ww - 6, ch=hw - 4)
        scr.draw(g, r, t, self)
        draw_hints(g, cols, rows - 1, scr.hints(self))
        return g


# ── ввод/вывод ───────────────────────────────────────────────────────
SEQ = {"\x1b[A": "up", "\x1b[B": "down", "\x1b[C": "right", "\x1b[D": "left", "\x1b[Z": "btab",
       "\x1bOA": "up", "\x1bOB": "down", "\x1bOC": "right", "\x1bOD": "left",
       "\x1b[5~": "pgup", "\x1b[6~": "pgdn", "\x1b[3~": "backspace",
       "\x1b[H": "home", "\x1b[F": "end"}
SINGLE = {"\r": "enter", "\n": "enter", "\t": "tab", "\x7f": "backspace", "\x08": "backspace", " ": "space"}


def parse_keys(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\x1b":
            for seq, name in SEQ.items():
                if s.startswith(seq, i):
                    out.append(name)
                    i += len(seq)
                    break
            else:
                if i == len(s) - 1:
                    out.append("esc")
                    i += 1
                else:  # незнакомая последовательность — пропускаем целиком
                    j = i + 1
                    if s[j] in "[O":
                        j += 1
                        while j < len(s) and not (s[j].isalpha() or s[j] == "~"):
                            j += 1
                        j += 1
                    i = max(j, i + 1)
            continue
        out.append(SINGLE.get(c, c))
        i += 1
    return out


def run_tui(app, fps=20):
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    w = sys.stdout.write
    prev, size = None, None
    try:
        tty.setcbreak(fd)
        w("\x1b[?1049h\x1b[?25l\x1b[2J")
        start = time.perf_counter()
        while not app.done:
            if app.external:                       # например cfdisk: отдаём терминал и возвращаем обратно
                cmd, app.external = app.external, None
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
                w("\x1b[0m\x1b[?25h\x1b[?1049l\x1b[2J\x1b[H")
                sys.stdout.flush()
                try:
                    subprocess.run(cmd)
                except OSError as e:
                    print("Не удалось запустить %s: %s" % (cmd[0], e))
                    time.sleep(2)
                tty.setcbreak(fd)
                w("\x1b[?1049h\x1b[?25l\x1b[2J")
                prev = None
                app.after_external()
            cols, rows = shutil.get_terminal_size((80, 24))
            if (cols, rows) != size:
                size, prev = (cols, rows), None
                w("\x1b[0m\x1b[2J")
            g = app.render(cols, rows, time.perf_counter() - start)
            w(g.diff(prev))
            sys.stdout.flush()
            prev = g.cells
            if select.select([fd], [], [], 1.0 / fps)[0]:
                data = os.read(fd, 64).decode("utf-8", "ignore")
                for k in parse_keys(data):
                    app.key(k)
    except KeyboardInterrupt:
        app.msg = "Прервано."
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        w("\x1b[0m\x1b[?25h\x1b[?1049l" + ("\x1b[2J\x1b[H" if TTY else ""))
        sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser(description="Aster installer — установщик Arch Linux")
    ap.add_argument("--demo", action="store_true", help="показать интерфейс, ничего не читая и не меняя")
    ap.add_argument("--dry-run", action="store_true", help="настоящие диски, но команды только в лог")
    ap.add_argument("--no-free", action="store_true", help="demo: диск без свободного места (проверить сжатие Windows)")
    ap.add_argument("--system", action="store_true", help="режим «из системы»: поставить композитор/шелл/софт без разметки дисков")
    ap.add_argument("--no-intro", action="store_true", help="пропустить интро-анимацию")
    ap.add_argument("--no-windows", dest="windows", action="store_false", help="демо-диск без Windows")
    ap.add_argument("--tty", action="store_true", help="режим Linux-консоли (16 цветов, простые символы)")
    opts = ap.parse_args()
    global TTY
    TTY = TTY or opts.tty
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("Нужен интерактивный терминал.")
    on_iso = core.is_live_iso()
    opts.free = not opts.no_free
    opts.system = (opts.system or not on_iso) and not opts.demo
    if opts.demo:
        mode = "demo"
    elif opts.dry_run:
        mode = "dry"
    elif on_iso and not opts.system:
        mode = "real"
    else:
        mode = "real"      # режим «из системы»: настоящая установка пакетов
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            print("\x1b[33mРежим «из системы»: нужны права root, запрашиваю sudo…\x1b[0m")
            os.execvp("sudo", ["sudo", "-E", sys.executable, os.path.abspath(__file__)] +
                      [a for a in sys.argv[1:] if a != "--no-intro"] + ["--no-intro"])
    if not opts.no_intro and mode == "demo":
        intro.play(argparse.Namespace(loop=False, speed=1.6, fps=30))
    app = App(opts, mode)
    run_tui(app)
    if app.msg:
        print("\x1b[38;2;255;156;208m%s\x1b[0m" % app.msg)
    if app.reboot:
        subprocess.run(["systemctl", "reboot"])


if __name__ == "__main__":
    main()
