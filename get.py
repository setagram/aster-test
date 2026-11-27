#!/usr/bin/env python3
"""Aster installer — загрузчик.

Запуск:  curl -fsSL <ссылка> | python3
Что делает: меняет шрифт консоли (кириллица), скачивает маленькую анимацию и
запускает её; пока идёт анимация — в фоне проверяет сеть, качает и распаковывает
установщик в кэш. Если подготовка не успела, финальный текст анимации
переливается, пока она не закончится. Только стандартная библиотека.
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request

# ── настройки (поменять на свой репозиторий) ─────────────────────────
OWNER, REPO, BRANCH = "setagram", "aster-test", "main"
RAW = "https://raw.githubusercontent.com/%s/%s/%s" % (OWNER, REPO, BRANCH)
ARCHIVE = "https://codeload.github.com/%s/%s/tar.gz/refs/heads/%s" % (OWNER, REPO, BRANCH)
SHA256 = ""                       # sha256 архива; пусто = не проверять (демо)
CACHE = os.environ.get("ASTER_CACHE", "/tmp/aster")
SRC = os.environ.get("ASTER_SRC")  # локальная папка вместо сети (для проверки)
SPEED = float(os.environ.get("ASTER_SPEED", "1.6"))


# ── состояние фоновой подготовки ─────────────────────────────────────
class Prep:
    def __init__(self):
        self.line = "подготовка…"
        self.done = False
        self.error = None

    def say(self, msg):
        self.line = msg


prep = Prep()


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "aster-get"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_file(name):
    if SRC:
        time.sleep(0.3)
        with open(os.path.join(SRC, name), "rb") as f:
            return f.read()
    return fetch(RAW + "/" + name)


# ── шрифт консоли ────────────────────────────────────────────────────
def fb_width():
    try:
        with open("/sys/class/graphics/fb0/virtual_size") as f:
            return int(f.read().split(",")[0])
    except (OSError, ValueError):
        return 0


def set_font():
    """Только для Linux-консоли. Возвращает имя применённого шрифта или None."""
    if os.environ.get("TERM") != "linux" or not shutil.which("setfont"):
        return None
    big = fb_width() >= 2000
    for name in (["ter-v32n", "ter-v16n"] if big else ["ter-v16n", "cyr-sun16"]) + ["cyr-sun16"]:
        r = subprocess.run(["setfont", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode == 0:
            return name
    return None


# ── подготовка (идёт в фоне, пока играет анимация) ───────────────────
def prepare():
    try:
        prep.say("проверка сети…")
        if SRC:
            time.sleep(0.8)
        else:
            fetch(RAW + "/aster_intro.py", timeout=8)
        prep.say("скачивание установщика в кэш…")
        if SRC:
            time.sleep(2.0)
            data = None
        else:
            data = fetch(ARCHIVE, timeout=60)
        if data is not None:
            prep.say("проверка контрольной суммы…")
            if SHA256 and hashlib.sha256(data).hexdigest() != SHA256:
                raise RuntimeError("контрольная сумма не совпала")
            prep.say("распаковка…")
            with tarfile.open(fileobj=io.BytesIO(data)) as tf:
                for m in tf.getmembers():
                    # без абсолютных путей и «..» — защита от подложенного архива
                    if m.name.startswith("/") or ".." in m.name.split("/"):
                        raise RuntimeError("подозрительный архив")
                    parts = m.name.split("/", 1)          # убираем верхнюю папку архива
                    if len(parts) < 2 or not parts[1] or not m.isfile():
                        continue
                    dst = os.path.join(CACHE, parts[1])
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as f:
                        f.write(tf.extractfile(m).read())
        else:
            prep.say("распаковка…")
            time.sleep(1.2)
            for n in ("aster_installer.py", "aster_core.py", "aster_intro.py"):
                shutil.copy(os.path.join(SRC, n), os.path.join(CACHE, n))
        prep.say("готово — запускаю установщик")
        time.sleep(0.4)
    except Exception as e:                         # noqa: BLE001 — показываем любую причину
        prep.error = "%s: %s" % (type(e).__name__, e)
        prep.say("ошибка: " + prep.error)
    finally:
        prep.done = True


def retry_menu(msg):
    """Показать ошибку и спросить: повторить или выйти. True — повторить."""
    print("\n\x1b[31m%s\x1b[0m" % msg)
    while True:
        try:
            ans = input("[Enter] повторить попытку   [q] выйти: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        if ans in ("", "r", "к", "y", "д"):
            return True
        if ans in ("q", "й", "n", "н", "exit", "выход"):
            return False


def reattach_tty():
    """При `curl | python3` stdin — это пайп со скриптом; возвращаем клавиатуру."""
    if not sys.stdin.isatty():
        fd = os.open("/dev/tty", os.O_RDWR)
        os.dup2(fd, 0)
        sys.stdin = os.fdopen(0, "r", closefd=False)


def main():
    if os.name != "posix":
        sys.exit("Нужен Linux.")
    try:
        reattach_tty()
    except OSError:
        sys.exit("Нет терминала (/dev/tty). Запусти из консоли.")
    font = set_font()
    os.makedirs(CACHE, exist_ok=True)
    sys.path.insert(0, CACHE)
    print("шрифт: %s" % (font or "без изменений"))
    while True:
        err = None
        for attempt in range(3):                       # сеть при загрузке ISO бывает капризной
            try:
                with open(os.path.join(CACHE, "aster_intro.py"), "wb") as f:
                    f.write(get_file("aster_intro.py"))
                err = None
                break
            except Exception as e:                     # noqa: BLE001
                err = e
                time.sleep(1.5)
        if err is None:
            break
        if not retry_menu("Не удалось скачать анимацию: %s\nПроверьте интернет (например: ping 1.1.1.1; "
                          "ping google.com)." % err):
            sys.exit(1)

    threading.Thread(target=prepare, daemon=True).start()
    import argparse
    import aster_intro
    try:
        aster_intro.play(argparse.Namespace(loop=False, speed=SPEED, fps=30),
                         ready=lambda: prep.done, status=lambda: prep.line)
    except SystemExit as e:                        # терминал мал и т.п.
        print(e)
    while True:
        while not prep.done:                           # анимацию пропустили Ctrl+C — ждём подготовку
            print("\r\x1b[2K  > " + prep.line, end="", flush=True)
            time.sleep(0.2)
        print("\r\x1b[2K", end="")
        if not prep.error:
            break
        if not retry_menu("Подготовка не удалась: %s" % prep.error):
            sys.exit(1)
        prep.error, prep.done = None, False
        prep.say("подготовка…")
        threading.Thread(target=prepare, daemon=True).start()

    sys.argv = ["aster_installer.py", "--no-intro"] + sys.argv[1:]
    import aster_installer
    aster_installer.main()


if __name__ == "__main__":
    main()
