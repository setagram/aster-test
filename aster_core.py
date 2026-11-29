"""aster_core — логика установщика Aster (без интерфейса).

Режимы Runner:
  real  — команды выполняются по-настоящему (только на live-ISO Arch, от root, UEFI);
  dry   — команды только печатаются в лог, но диски читаются по-настоящему;
  demo  — всё поддельное, ничего не читается и не пишется.
"""
import getpass
import json
import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
import copy
from dataclasses import dataclass, field, replace

MNT = "/mnt"
MiB = 1 << 20
GiB = 1 << 30
MIN_ROOT = 15 * GiB          # меньше — Arch с рабочим столом не влезет
ESP_NEW = 1 * GiB            # размер нового EFI-раздела при «весь диск»
ESP_SD_MIN = 200 * MiB       # systemd-boot кладёт ядра в EFI: нужно место
LOG_PATH = os.environ.get("ASTER_LOG", "/tmp/aster-install.log")

PT_ESP = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
PT_BASIC = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
PT_MSR = "e3c9e316-0b5c-4db8-817d-f92df00215ae"
PT_WINRE = "de94bba4-06d1-4d40-a16a-bfd50179d6ac"

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


# ══════════════════════════════════════════════════════════════════════
#  Каталоги: композиторы, шеллы, софт
# ══════════════════════════════════════════════════════════════════════
@dataclass
class Comp:
    name: str
    tag: str                 # WM / DE / TTY
    short: str
    desc: str
    compat: str              # строка «Совместимость: …» (пусто — не показывать)
    qs: bool                 # можно ставить шеллы
    pkgs: list = field(default_factory=list)
    aur: list = field(default_factory=list)
    dm: str = ""             # сервис экранного менеджера


COMPOSITORS = [
    Comp("Hyprland", "WM", "Лёгкий композитор, где окна сами делят экран между собой",
         "Самый популярный вариант. К нему нужно привыкнуть: окна располагаются автоматически сеткой, "
         "а управление строится почти полностью с клавиатуры.",
         "Aster Shell, Serpantinum, Noctalia, Caelestia", True,
         ["hyprland", "kitty", "wofi", "xdg-desktop-portal-hyprland", "xdg-desktop-portal-gtk", "polkit",
          "qt5-wayland", "qt6-wayland", "sddm"], [], "sddm"),
    Comp("Niri", "WM", "Композитор, где окна выстраиваются друг за другом в бесконечную ленту",
         "Окна не сжимаются в мелкие квадраты при открытии новых программ, а просто прокручиваются вбок, "
         "как карточки.", "Serpantinum, Noctalia, DMS", True,
         ["niri", "alacritty", "fuzzel", "xdg-desktop-portal-gnome", "xdg-desktop-portal-gtk", "polkit",
          "sddm"], [], "sddm"),
    Comp("Mango (MangoWC)", "WM", "Очень быстрый и лёгкий композитор на базе dwl (Wayland)",
         "Подойдёт, если нужен максимум скорости и минимум нагрузки на систему. Поддерживает разные "
         "раскладки окон, но многое придётся настраивать вручную.", "Serpantinum, Noctalia", True,
         ["foot", "wmenu", "polkit", "sddm"], ["mangowc-git"], "sddm"),
    Comp("KDE Plasma", "DE", "Полноценный рабочий стол. Всё знакомо по Windows, но с огромными возможностями",
         "Не нужно лезть в текстовые конфиги, почти всё настраивается мышкой через меню.", "", False,
         ["plasma-meta", "konsole", "dolphin", "kate", "sddm"], [], "sddm"),
    Comp("Cinnamon", "DE", "Максимально похож на Windows 10",
         "Прост в освоении и предсказуем, но выглядит более консервативно.", "", False,
         ["cinnamon", "gnome-terminal", "nemo", "lightdm", "lightdm-gtk-greeter"], [], "lightdm"),
    Comp("GNOME", "DE", "Современный рабочий стол со своей логикой, похожей на macOS или планшет",
         "Минимум настроек «из коробки» (кастомизируется расширениями) и выше требования к ОЗУ, но "
         "работает очень плавно и не отвлекает от задач.", "", False,
         ["gnome", "gdm"], [], "gdm"),
    Comp("Без GUI (TTY)", "TTY", "Только командная строка",
         "Подойдёт для серверов или ручной сборки системы с нуля.", "", False, [], [], ""),
]

WM_HELP = ("WM — оконный менеджер: только расположение окон, без панелей, лёгкий и гибкий. "
           "DE — полноценный рабочий стол: панели, настройки и программы «из коробки».")


@dataclass
class Shell:
    name: str
    short: str
    desc: str
    wms: set = None          # None — подходит всем


SHELLS = [
    Shell("Serpantinum", "Лёгкий и эстетичный shell с модульной архитектурой",
          "Потребляет мало оперативной памяти, не ломает базовые конфиги композитора и гибко "
          "настраивается под себя. Автор — ilyamiro.", {"Hyprland", "Niri", "Mango (MangoWC)"}),
    Shell("Aster Shell [BETA]", "Очень лёгкий shell в привычном стиле Windows",
          "Подойдёт тем, кто переходит с Windows и хочет знакомую панель задач и меню «Пуск» поверх тайлинга.",
          {"Hyprland"}),
    Shell("Noctalia Shell", "Минималистичный, «тихий» и быстрый shell без визуального шума",
          "Сфокусирован на работе и аккуратной эстетике. Имеет удобную встроенную панель настроек и минимум "
          "лишних анимаций.", {"Hyprland", "Niri", "Mango (MangoWC)"}),
    Shell("Caelestia", "Яркий shell в стиле Material You с плавными анимациями",
          "Автоматически подстраивает цвета интерфейса под ваши обои, имеет встроенный лаунчер и глубокую "
          "интеграцию с композитором, но он довольно раздут.", {"Hyprland"}),
    Shell("Без шелла", "Просто окна и обои", "Оставляет чистый композитор.", None),
]


@dataclass
class Soft:
    name: str
    cat: str
    src: str                 # pacman | aur | flatpak | github
    pkg: str
    short: str
    desc: str = ""
    on: bool = False


CATS = ["Браузеры", "Мессенджеры", "Игры", "Музыка", "Программирование", "VPN", "Другое"]

HAPP_URL = "https://github.com/Happ-proxy/happ-desktop/releases/latest/download/Happ.linux.x64.pkg.tar.zst"

SOFTWARE = [
    Soft("Firefox", "Браузеры", "pacman", "firefox", "Независимый браузер с открытым кодом и упором на приватность",
         "Отлично интегрируется в Linux и Wayland, не зависит от монополии Google и поддерживает полноценные "
         "блокировщики рекламы (uBlock Origin), но некоторые сайты оптимизированы лучше под Chromium.", True),
    Soft("Chromium", "Браузеры", "pacman", "chromium", "Быстрый браузер с открытым кодом (на его базе Chrome, Edge)",
         "Максимальная совместимость со всеми современными сайтами и сервисами без слежки Google, но может "
         "потреблять много ресурсов."),
    Soft("AyuGram (fork Telegram)", "Мессенджеры", "aur", "ayugram-desktop-bin",
         "Модифицированный клиент Telegram с расширенной приватностью",
         "Telegram, но с режимом призрака и возможностью читать удалённые и изменённые сообщения."),
    Soft("Telegram", "Мессенджеры", "pacman", "telegram-desktop", "Официальный десктопный клиент мессенджера",
         "Быстрый, стабильный и привычный клиент со всеми стандартными функциями."),
    Soft("KotatoGram (fork Telegram)", "Мессенджеры", "aur", "kotatogram-desktop-bin",
         "Лёгкий и минималистичный форк Telegram с улучшениями интерфейса",
         "Фокусируется на удобстве навигации, компактных списках чатов и тонкой настройке внешнего вида."),
    Soft("Discord", "Мессенджеры", "flatpak", "com.discordapp.Discord",
         "Официальный клиент главного голосового и текстового мессенджера для геймеров",
         "Изолированная версия в формате Flatpak со всеми нужными библиотеками внутри."),
    Soft("Vesktop (fork Discord)", "Мессенджеры", "aur", "vesktop-bin",
         "Альтернативный клиент Discord на базе Vencord, сделан для Linux и Wayland",
         "Корректно захватывает экран со звуком в Wayland и уже включает плагины Vencord."),
    Soft("Signal", "Мессенджеры", "pacman", "signal-desktop", "Максимально защищённый мессенджер",
         "Сквозное шифрование по умолчанию. Выбор для тех, кому важна конфиденциальность переписки и звонков."),
    Soft("Zapzap (WhatsApp)", "Мессенджеры", "aur", "zapzap", "Нативный клиент WhatsApp для Linux на Qt",
         "Выглядит как полноценная системная программа, отлично вписывается в Wayland-окружения."),
    Soft("Steam", "Игры", "pacman", "steam", "Главный игровой магазин и лаунчер со слоем совместимости Proton",
         "Позволяет запускать тысячи Windows-игр на Linux в один клик. Лучшая поддержка игр на Linux. "
         "Автоматически включается репозиторий multilib."),
    Soft("Minecraft (PolyMC)", "Игры", "flatpak", "org.polymc.PolyMC",
         "Открытый лаунчер для Minecraft с удобным управлением сборками и модами",
         "Позволяет легко устанавливать моды, шейдеры и управлять несколькими версиями игры."),
    Soft("Roblox (Sober)", "Игры", "flatpak", "org.vinegarhq.Sober", "Способ запускать Roblox на Linux",
         "Запускает Android-версию Roblox в изолированном окружении нативно для Linux."),
    Soft("Yume Nikki", "Игры", "aur", "yume-nikki", "Культовая сюрреалистическая инди-игра об исследовании снов",
         "Бесплатная классика на RPG Maker 2003, где героиня путешествует по странным мирам своих снов."),
    Soft("Spotify", "Музыка", "flatpak", "com.spotify.Client", "Самый популярный музыкальный стриминг",
         "Умные рекомендации. Приходится менять регион каждые ~2 недели из-за недоступности в России."),
    Soft("Amberol", "Музыка", "pacman", "amberol", "Минималистичный и красивый плеер для локальной музыки",
         "Для тех, кто хранит музыку на диске (FLAC, MP3, OGG). Плюсы: размытый фон под обложку, мгновенный "
         "запуск. Минусы: нет эквалайзера и онлайн-радио."),
    Soft("Яндекс Музыка", "Музыка", "aur", "yandex-music", "Яндекс Музыка для Linux",
         "Не советую: потребляет много ресурсов и постоянно лезет с обновлениями. Переносит веб-версию в "
         "отдельное окно с треем и горячими клавишами."),
    Soft("VS Codium", "Программирование", "aur", "vscodium-bin", "Полностью открытая сборка VS Code без телеметрии",
         "Тот же редактор по виду и скорости, но собранный из открытых исходников."),
    Soft("VS Code", "Программирование", "pacman", "code", "Официальный редактор кода (Code - OSS в репозиториях Arch)",
         "Стандарт индустрии для веб-разработки, Python, C++ и работы с конфигами."),
    Soft("Node.js", "Программирование", "pacman", "nodejs npm", "Интерпретатор JavaScript (вместе с npm)"),
    Soft("Happ Proxy", "VPN", "github", HAPP_URL, "Кроссплатформенный прокси-клиент: VLESS, VMess, Trojan, Hysteria",
         "Удобен для импорта подписок по ссылке или QR-коду без ручного редактирования JSON-конфигов."),
    Soft("JustRay", "VPN", "aur", "justray", "Лёгкий TUI-клиент на ядре Xray для VLESS/VMess/Reality",
         "Подойдёт для быстрого подключения по готовым ключам и подпискам без громоздких настроек."),
    Soft("OBS Studio", "Другое", "pacman", "obs-studio", "Запись экрана и стриминг",
         "Самая популярная программа для записи видео с экрана и трансляций."),
    Soft("qBittorrent", "Другое", "pacman", "qbittorrent", "Торрент-клиент",
         "Простой клиент с поиском и удобным интерфейсом."),
    Soft("Transmission", "Другое", "pacman", "transmission-gtk", "Лёгкий торрент-клиент",
         "Минималистичный клиент с низким потреблением ресурсов."),
    Soft("Docker", "Другое", "pacman", "docker docker-compose", "Контейнеры для разработки и серверов",
         "Служба включается автоматически, пользователь добавляется в группу docker."),
    Soft("pip", "Программирование", "pacman", "python-pip", "Установщик пакетов Python"),
]
PREINSTALLED = "git, curl, wget, flatpak, neovim, vim, nano, python, fastfetch"

AUR_HELPERS = [
    ("yay", "yay-bin", "Самый популярный помощник для AUR",
     "Плюсы: привычный синтаксис, как у pacman; быстро ставится (готовый бинарник); огромная аудитория, "
     "легко найти ответы. Минусы: PKGBUILD не показывает по умолчанию — читайте сами."),
    ("paru", "paru-bin", "Помощник для AUR на Rust, ближе к безопасности",
     "Плюсы: по умолчанию показывает PKGBUILD перед сборкой, удобный поиск и обновления. "
     "Минусы: аудитория меньше; на нестандартные случаи ответов найти сложнее."),
]


def pkg_for_software(sel):
    return [s for s in SOFTWARE if s.name in sel]


# ══════════════════════════════════════════════════════════════════════
#  Диски
# ══════════════════════════════════════════════════════════════════════
@dataclass
class Part:
    path: str = ""
    num: int = 0
    start: int = 0
    end: int = 0
    size: int = 0
    fs: str = ""
    label: str = ""
    ptype: str = ""
    kind: str = "other"      # esp win rec msr linux free root other
    new: bool = False

    @property
    def dev(self):
        return os.path.basename(self.path)

    def row(self):
        names = {"esp": "EFI", "win": self.label or "NTFS", "rec": "Recovery", "msr": "MSR", "free": "Свободно",
                 "root": "Arch root", "linux": self.label or "Linux", "other": self.label or "—"}
        fs = {"vfat": "FAT32", "ntfs": "NTFS", "ext4": "ext4", "BitLocker": "BitLocker"}.get(self.fs, self.fs)
        return dict(dev=self.dev, name=names.get(self.kind, "—"), fs=fs, size=self.size / GiB,
                    kind=self.kind, new=self.new)


@dataclass
class Disk:
    path: str
    model: str = ""
    size: int = 0
    pt: str = ""             # gpt / dos / ""
    parts: list = field(default_factory=list)
    live: bool = False       # с него загружена live-система или он смонтирован
    free_unknown: bool = False
    removable: bool = False
    ss: int = 512            # размер логического сектора

    @property
    def dev(self):
        return os.path.basename(self.path)

    @property
    def esp(self):
        return next((p for p in self.parts if p.kind == "esp"), None)

    @property
    def has_windows(self):
        return any(p.kind == "win" for p in self.parts) and self.esp is not None

    @property
    def bitlocker(self):
        return any(p.fs == "BitLocker" for p in self.parts)

    def biggest_free(self):
        fr = [p for p in self.parts if p.kind == "free"]
        return max(fr, key=lambda p: p.size) if fr else None

    def free_usable(self):
        f = self.biggest_free()
        return f if f and f.size >= MIN_ROOT else None

    def title(self):
        return "%s  %.0f GB  %s" % (self.dev, self.size / GiB, self.model or "")

    def rows(self):
        return [p.row() for p in self.parts]


def part_path(disk, n):
    return disk + ("p" if disk[-1].isdigit() else "") + str(n)


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _classify(p):
    t = (p.ptype or "").lower()
    if t == PT_ESP:
        return "esp"
    if t == PT_WINRE:
        return "rec"
    if t == PT_MSR:
        return "msr"
    if p.fs in ("ntfs", "BitLocker") and t in (PT_BASIC, ""):
        return "win"
    if p.fs in ("ext4", "btrfs", "xfs", "f2fs", "swap", "ext3", "ext2", "crypto_LUKS"):
        return "linux"
    return "other"


def parse_parted(text):
    """`parted -m -s DEV unit B print free` -> (pt, sector, [dict(num,start,end,size,fs,name,flags)])"""
    pt, sector, rows = "", 512, []
    for ln in text.strip().splitlines():
        ln = ln.rstrip(";").strip()
        if not ln or ln == "BYT":
            continue
        f = ln.split(":")
        if f[0].startswith("/dev"):
            sector = _int(f[3]) or 512
            pt = f[5] if len(f) > 5 else ""
            continue
        if len(f) < 5:
            continue
        rows.append(dict(num=_int(f[0]), start=_int(f[1].rstrip("B")), end=_int(f[2].rstrip("B")),
                         size=_int(f[3].rstrip("B")), fs=f[4], name=f[5] if len(f) > 5 else "",
                         flags=f[6] if len(f) > 6 else ""))
    return pt, sector, rows


def _all_mounts(node):
    """Точки монтирования узла и всех потомков (флешка с Ventoy монтируется через dm-устройство)."""
    out = [m for m in (node.get("mountpoints") or []) if m]
    for c in node.get("children") or []:
        out += _all_mounts(c)
    return out


def build_disk(blk, parted_text):
    """blk — узел lsblk (dict) для диска; parted_text — вывод parted или None."""
    d = Disk(path=blk["name"], model=(blk.get("model") or "").strip(), size=_int(blk.get("size")),
             removable=bool(_int(blk.get("rm"))))
    kids = {}
    for c in blk.get("children") or []:
        m = re.search(r"(\d+)$", c["name"])
        if m and c.get("type") == "part":
            kids[int(m.group(1))] = c
    mps = _all_mounts(blk)
    d.live = any(m.startswith("/run/archiso") or m in ("/", "/boot", "/mnt") for m in mps)
    pt, ss, rows = parse_parted(parted_text) if parted_text else ("", 512, [])
    d.ss = ss or 512
    d.pt = pt or (blk.get("pttype") or "")
    if not rows and kids:                       # parted недоступен (нет root): только то, что знает lsblk
        for n, c in sorted(kids.items()):
            q = Part(path=c["name"], num=n, size=_int(c.get("size")), fs=c.get("fstype") or "",
                     label=c.get("label") or c.get("partlabel") or "", ptype=(c.get("parttype") or ""))
            q.kind = _classify(q)
            d.parts.append(q)
        d.free_unknown = True
        return d
    if not rows:
        d.parts = [Part(kind="free", start=1 * MiB, end=d.size, size=d.size - MiB)] if d.size else []
        return d
    for r in rows:
        if r["fs"] == "free":
            if r["size"] >= 16 * MiB:
                d.parts.append(Part(kind="free", start=r["start"], end=r["end"], size=r["size"]))
            continue
        c = kids.get(r["num"], {})
        p = Part(path=c.get("name") or part_path(d.path, r["num"]), num=r["num"], start=r["start"], end=r["end"],
                 size=r["size"], fs=c.get("fstype") or r["fs"] or "", label=(c.get("label") or c.get("partlabel") or ""),
                 ptype=(c.get("parttype") or ""))
        p.kind = _classify(p)
        d.parts.append(p)
    d.parts.sort(key=lambda p: p.start)
    return d


def scan_disks(lsblk_json=None, parted_for=None):
    """Возвращает список Disk. Параметры нужны для тестов."""
    cols = "NAME,SIZE,TYPE,FSTYPE,PARTTYPE,PARTLABEL,LABEL,MOUNTPOINTS,MODEL,RM,RO,PTTYPE"
    if lsblk_json is None:
        lsblk_json = subprocess.run(["lsblk", "-J", "-b", "-p", "-o", cols], capture_output=True,
                                    text=True, check=True).stdout
    if parted_for is None:
        def parted_for(dev):
            r = subprocess.run(["parted", "-m", "-s", dev, "unit", "B", "print", "free"],
                               capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
    out = []
    for n in json.loads(lsblk_json).get("blockdevices", []):
        if n.get("type") != "disk" or _int(n.get("ro")) or _int(n.get("size")) < 8 * GiB:
            continue
        if re.search(r"/(loop|sr|zram|ram)\d*$", n["name"]):
            continue
        out.append(build_disk(n, parted_for(n["name"])))
    return out


# ══════════════════════════════════════════════════════════════════════
#  Планы разметки
# ══════════════════════════════════════════════════════════════════════
@dataclass
class DiskPlan:
    mode: str                    # wipe | free | manual
    disk: Disk
    boot: str = "grub"           # grub | systemd-boot
    root: str = ""               # путь к корневому разделу (после разметки)
    esp: str = ""                # путь к EFI-разделу
    format_esp: bool = False
    new_num: int = 0             # для free: номер создаваемого раздела
    windows: bool = False        # рядом остаётся Windows
    shrink: object = None        # ShrinkPlan: сначала сжать раздел Windows
    start_b: int = 0             # начало нового раздела (байты), если известно точно

    def after_rows(self):
        d = self.disk
        if self.mode == "wipe":
            return [Part(path=part_path(d.path, 1), kind="esp", fs="vfat", size=ESP_NEW, new=True).row(),
                    Part(path=part_path(d.path, 2), kind="root", fs="ext4",
                         size=d.size - ESP_NEW - 2 * MiB, new=True).row()]
        if self.mode == "free":
            fr = d.biggest_free()
            rows = []
            for p in d.parts:
                if p is fr:
                    rows.append(Part(path=part_path(d.path, self.new_num), kind="root", fs="ext4",
                                     size=p.size, new=True).row())
                else:
                    rows.append(p.row())
            return rows
        rows = []
        for p in d.parts:
            if p.path == self.root:
                q = Part(**{**p.__dict__, "kind": "root", "fs": "ext4", "new": True})
                rows.append(q.row())
            else:
                rows.append(p.row())
        return rows

    def describe(self):
        d = self.disk
        if self.mode == "wipe":
            return "весь диск %s будет очищен (EFI 1 GB + корень)" % d.dev
        if self.mode == "free" and self.shrink:
            return "dualboot: Windows (%s) будет сжат на %.0f GB, Arch — в освободившееся место на %s" % (
                os.path.basename(self.shrink.part_path), self.shrink.give / GiB, d.dev)
        if self.mode == "free":
            f = d.biggest_free()
            return "dualboot: Arch в свободное место на %s (%.0f GB), Windows не затрагивается" % (d.dev, f.size / GiB)
        return "вручную: корень %s (будет отформатирован), EFI %s" % (os.path.basename(self.root),
                                                                     os.path.basename(self.esp))


# ══════════════════════════════════════════════════════════════════════
#  Сжатие раздела Windows (NTFS)
# ══════════════════════════════════════════════════════════════════════
@dataclass
class ShrinkPlan:
    disk_path: str
    part_path: str
    part_num: int
    start: int          # начало раздела, байты
    old_size: int
    new_size: int       # байты, кратно 1 MiB
    ss: int = 512       # логический сектор диска

    @property
    def give(self):
        return self.old_size - self.new_size


@dataclass
class Check:
    label: str
    state: str          # ok | bad | warn | info
    detail: str = ""
    blocking: bool = False


@dataclass
class ShrinkInfo:
    part: object = None
    min_size: int = 0           # меньше этого NTFS сжать нельзя (занято + служебное)
    max_give: int = 0           # сколько можно отдать Linux с запасом
    checks: list = field(default_factory=list)

    @property
    def blocked(self):
        return any(c.blocking and c.state == "bad" for c in self.checks)


def windows_part(disk):
    wins = [p for p in disk.parts if p.kind == "win" and p.path]
    return max(wins, key=lambda p: p.size) if wins else None


def _cap(cmd, timeout=90):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def shrink_margin(vol):
    """Запас внутри Windows после сжатия: ей нужно место для обновлений, файла подкачки и т.п."""
    return max(8 * GiB, vol // 10)


def shrink_probe(disk, part, mode):
    """Проверки перед сжатием NTFS. Только чтение. mode: real | dry | demo."""
    info = ShrinkInfo(part=part)
    vol = part.size
    ck = info.checks
    if mode == "demo":
        time.sleep(1.2)
        info.min_size = int(vol * 0.38)
        ck += [Check("Раздел не зашифрован BitLocker", "ok"),
               Check("Windows выключен полностью (не гибернация / быстрый запуск)", "ok"),
               Check("Файловая система NTFS целая", "ok"),
               Check("Есть что отдать: свободно в Windows ~%.0f GB" % ((vol - info.min_size) / GiB), "ok")]
        info.max_give = max(0, (vol - info.min_size - shrink_margin(vol)) // GiB * GiB)
        return info

    if part.fs == "BitLocker":
        ck.append(Check("Раздел зашифрован BitLocker", "bad",
                        "Автоматически сжать нельзя. Снимите шифрование в Windows (Управление BitLocker → Отключить) "
                        "или сожмите раздел там.", True))
        return info
    ck.append(Check("Раздел не зашифрован BitLocker", "ok"))

    if not shutil.which("ntfsresize") and mode == "real":
        _cap(["pacman", "-Sy", "--noconfirm", "ntfs-3g"], timeout=300)
    if not shutil.which("ntfsresize") or not shutil.which("ntfs-3g.probe"):
        ck.append(Check("Утилиты ntfsresize / ntfs-3g.probe", "bad" if mode == "real" else "warn",
                        "Не найдены (пакет ntfs-3g) и не удалось поставить." if mode == "real" else
                        "Не найдены — в dry-run проверки пропущены.", mode == "real"))
        return info
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        ck.append(Check("Проверка раздела", "warn", "Нужен root — проверки пропущены.", mode == "real"))
        return info

    rc, out = _cap(["ntfs-3g.probe", "--readwrite", part.path])
    if rc == 0:
        ck.append(Check("Windows выключен полностью (не гибернация / быстрый запуск)", "ok"))
    else:
        ck.append(Check("Windows оставил раздел в небезопасном состоянии", "bad",
                        "Скорее всего включён быстрый запуск или Windows «спит». Загрузитесь в Windows, выполните в "
                        "командной строке от администратора: powercfg /h off, затем выключите ПК через «Завершение "
                        "работы» (Shift+Завершение работы). Либо нужна проверка диска: chkdsk C: /f. (код %d)" % rc,
                        True))
        return info

    rc, out = _cap(["ntfsresize", "--info", "--no-progress-bar", part.path])
    m = re.search(r"resize at (\d+) bytes", out)
    if rc != 0 or not m:
        ck.append(Check("Файловая система NTFS целая", "bad",
                        "ntfsresize не смог её прочитать: %s" % (out.strip().splitlines() or ["?"])[-1][:100], True))
        return info
    ck.append(Check("Файловая система NTFS целая", "ok"))
    info.min_size = int(m.group(1))
    info.max_give = max(0, (vol - info.min_size - shrink_margin(vol)) // GiB * GiB)
    if info.max_give < MIN_ROOT:
        ck.append(Check("Есть что отдать", "bad",
                        "В Windows занято почти всё: безопасно освободить можно только ~%.0f GB (нужно ≥ %d GB). "
                        "Удалите ненужное в Windows или сотрите диск целиком." % (info.max_give / GiB, MIN_ROOT // GiB),
                        True))
    else:
        ck.append(Check("Есть что отдать: свободно в Windows ~%.0f GB" % ((vol - info.min_size) / GiB), "ok"))
    return info


def project_shrink(disk, part, give):
    """Что получится после сжатия: (новый Disk, ShrinkPlan). Исходный disk не меняется."""
    new_size = (part.size - give) // MiB * MiB
    d2 = copy.deepcopy(disk)
    parts = []
    for p in d2.parts:
        parts.append(p)
        if p.path == part.path:
            real_give = part.size - new_size
            p.size = new_size
            p.end = p.start + new_size
            parts.append(Part(kind="free", start=p.end, end=p.end + real_give, size=real_give))
    d2.parts = parts
    sp = ShrinkPlan(disk_path=disk.path, part_path=part.path, part_num=part.num, start=part.start,
                    old_size=part.size, new_size=new_size, ss=disk.ss)
    return d2, sp


def s_shrink(c):
    sp = c.cfg.plan.shrink
    dev, disk = sp.part_path, sp.disk_path
    c.r.say("warn", "сжимаю Windows (%s): %.0f → %.0f GB" % (os.path.basename(dev), sp.old_size / GiB,
                                                           sp.new_size / GiB))
    if c.r.mode == "real" and not shutil.which("ntfsresize"):
        c.sh("pacman", "-Sy", "--noconfirm", "ntfs-3g", retries=3)
    backup = "/tmp/aster-gpt-backup-%s.bin" % os.path.basename(disk)
    c.sh("sgdisk", "--backup=" + backup, disk)
    c.r.say("ok", "копия таблицы разделов: %s (восстановить: sgdisk --load-backup)" % backup)

    rc, _ = c.sh("ntfs-3g.probe", "--readwrite", dev, check=False)
    if rc != 0:
        raise StepError("Windows оставил раздел в небезопасном состоянии (быстрый запуск / гибернация / нужна проверка "
                        "диска). Загрузитесь в Windows, отключите быстрый запуск (powercfg /h off), выключите через "
                        "«Завершение работы» и запустите установщик снова. Ничего не изменено.")
    c.sh("ntfsresize", "--no-action", "--no-progress-bar", "--size", str(sp.new_size), dev)
    c.r.say("ok", "пробный прогон прошёл — сжимаю по-настоящему (это может занять несколько минут)")
    c.sh("ntfsresize", "--no-progress-bar", "--size", str(sp.new_size), dev, input="y\n")

    # таблица разделов: тот же раздел с тем же началом, типом, GUID и именем, но короче
    _, out = c.sh("sgdisk", "-i", str(sp.part_num), disk, capture=True, ro=True, check=False)

    def grab(rx, default):
        m = re.search(rx, out or "")
        return m.group(1).strip() if m else default
    if c.r.mode == "real" and not re.search(r"Partition unique GUID", out or ""):
        raise StepError("не удалось прочитать параметры раздела %s (файловая система уже сжата; ничего страшного, "
                        "Windows продолжит работать — повторите установку)" % dev)
    type_guid = grab(r"Partition GUID code: ([0-9A-Fa-f-]+)", "0700")
    uniq = grab(r"Partition unique GUID: ([0-9A-Fa-f-]+)", "UNIQUE-GUID")
    name = grab(r"Partition name: '(.*)'", "")
    flags = int(grab(r"Attribute flags: ([0-9A-Fa-f]+)", "0"), 16)
    first = sp.start // sp.ss
    last = first + sp.new_size // sp.ss - 1
    n = str(sp.part_num)
    cmd = ["sgdisk", "-d", n, "-n", "%s:%d:%d" % (n, first, last), "-t", "%s:%s" % (n, type_guid),
           "-u", "%s:%s" % (n, uniq), "-c", "%s:%s" % (n, name)]
    for bit in range(64):
        if flags >> bit & 1:
            cmd += ["-A", "%s:set:%d" % (n, bit)]
    c.sh(*cmd, disk)
    c.sh("partprobe", disk, check=False)
    c.sh("udevadm", "settle", check=False)
    c.r.say("ok", "Windows сжат, данные на месте. При первой загрузке Windows может предложить проверку диска — это нормально.")


def next_free_num(disk):
    used = {p.num for p in disk.parts if p.num}
    n = 1
    while n in used:
        n += 1
    return n


def plan_wipe(disk, boot):
    return DiskPlan("wipe", disk, boot, root=part_path(disk.path, 2), esp=part_path(disk.path, 1),
                    format_esp=True)


def plan_free(disk, boot, shrink=None):
    if disk.pt != "gpt":
        raise ValueError("Нужна таблица разделов GPT (на диске %s)" % (disk.pt or "её нет"))
    if not disk.esp:
        raise ValueError("На диске нет EFI-раздела")
    if not disk.free_usable():
        raise ValueError("Свободного места меньше %d GB" % (MIN_ROOT // GiB))
    n = next_free_num(disk)
    return DiskPlan("free", disk, boot, root=part_path(disk.path, n), esp=disk.esp.path, new_num=n,
                    windows=disk.has_windows, shrink=shrink,
                    start_b=disk.biggest_free().start if shrink else 0)


def plan_manual(disk, boot, root, esp):
    ep = next((p for p in disk.parts if p.path == esp), None)
    return DiskPlan("manual", disk, boot, root=root, esp=esp, format_esp=bool(ep and not ep.fs),
                    windows=disk.has_windows)


# ══════════════════════════════════════════════════════════════════════
#  Runner
# ══════════════════════════════════════════════════════════════════════
class StepError(Exception):
    pass


class Runner:
    """mode: real | dry | demo. on_line(level, text) вызывается для каждой строки журнала."""

    def __init__(self, mode, on_line=None, log_path=LOG_PATH):
        self.mode = mode
        self.on_line = on_line or (lambda lvl, s: None)
        self.log = None
        self.tail = deque(maxlen=12)
        if mode != "demo":
            try:
                self.log = open(log_path, "a", encoding="utf-8")
            except OSError:
                self.log = None

    def say(self, level, text):
        if self.log:
            self.log.write("[%s] %s\n" % (level, text))
            self.log.flush()
        self.on_line(level, text)

    retry_delay = 5

    def run(self, cmd, input=None, check=True, capture=False, ro=False, env=None, retries=1):
        """retries — сколько раз пробовать (для сетевых команд: pacstrap, pacman, flatpak)."""
        for i in range(retries):
            try:
                return self._run_once(cmd, input, check, capture, ro, env)
            except StepError as e:
                if i == retries - 1 or getattr(e, "noretry", False):
                    raise
                self.say("warn", "попытка %d из %d не удалась — повторяю через %d с…" %
                         (i + 1, retries, self.retry_delay))
                if self.mode == "real":
                    time.sleep(self.retry_delay)
        return 1, ""

    def _run_once(self, cmd, input, check, capture, ro, env):
        """Выполнить команду. input никогда не попадает в журнал (пароли!). ro=True — безопасная
        команда только для чтения: выполняется и в dry-режиме."""
        self.say("run", "$ " + " ".join(cmd))
        if self.mode == "demo" or (self.mode == "dry" and not ro):
            self._fake(cmd)
            return 0, ("DRY-UUID" if capture else "")
        self.tail.clear()
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        except FileNotFoundError:
            self.say("err", "команда не найдена: %s" % cmd[0])
            if check:
                e = StepError("не найдена команда %s" % cmd[0])
                e.noretry = True
                raise e
            return 127, ""
        if input is not None:
            try:
                p.stdin.write(input.encode())
                p.stdin.close()
            except BrokenPipeError:
                pass
        buf, out = b"", []
        while True:
            chunk = os.read(p.stdout.fileno(), 4096)
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()
            for ln in parts:
                s = ANSI.sub("", ln.decode("utf-8", "ignore")).strip()
                if s:
                    out.append(s)
                    self.tail.append(s)
                    if not capture:
                        self.say("out", s)
        s = ANSI.sub("", buf.decode("utf-8", "ignore")).strip()
        if s:
            out.append(s)
            self.tail.append(s)
            if not capture:
                self.say("out", s)
        rc = p.wait()
        if rc != 0 and check:
            raise StepError("%s завершилась с кодом %d: %s" % (cmd[0], rc, " | ".join(list(self.tail)[-8:])))
        return rc, "\n".join(out)

    def _fake(self, cmd):
        if self.mode == "demo":
            time.sleep(0.12)
            if cmd[0] == "pacstrap" or "pacman" in cmd[:3] or cmd[0] in ("yay", "paru"):
                pk = [a for a in cmd if not a.startswith("-") and "/" not in a and a not in
                      ("pacstrap", "pacman", "yay", "paru", "arch-chroot", "sudo", "user")][:40]
                for i, a in enumerate(pk):
                    time.sleep(0.05)
                    self.say("out", "(%d/%d) installing %s" % (i + 1, len(pk), a))

    def write(self, path, text, mode=0o644, append=False, secret=False):
        self.say("run", "write %s%s" % (path, " (append)" if append else ""))
        if self.mode != "real":
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a" if append else "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, mode)


# ══════════════════════════════════════════════════════════════════════
#  Конфигурация установки и шаги
# ══════════════════════════════════════════════════════════════════════
@dataclass
class Config:
    plan: DiskPlan
    users: list                  # [(name, password)]
    root_pw: str
    comp: Comp
    shell: str = ""              # название или "" / "Без шелла"
    software: list = field(default_factory=list)   # [Soft]
    aur_helper: str = "yay"
    tz: str = "UTC"
    hostname: str = "archlinux"
    lang: str = "ru_RU.UTF-8"
    update: bool = False         # только обновить Aster (git pull + install.sh)
    system: bool = False         # режим «из установленной системы»: без диска/пользователей/загрузчика


@dataclass
class Step:
    title: str
    fn: object
    fatal: bool = True


def real_user():
    """Пользователь, для которого ставим (при запуске через sudo — тот, кто вызвал sudo)."""
    return os.environ.get("SUDO_USER") or getpass.getuser()


class Ctx:
    def __init__(self, runner, cfg):
        self.r, self.cfg = runner, cfg
        self.failed = []         # [(название, команда для ручного запуска)]
        self.uuid = ""

    @property
    def system(self):
        return self.cfg.system

    @property
    def user(self):
        return real_user() if self.system else self.cfg.users[0][0]

    @property
    def home(self):
        return "/home/" + self.user if self.user != "root" else "/root"

    def path(self, p):
        """Путь в целевой системе: при установке с нуля — внутри /mnt, в режиме «из системы» — как есть."""
        return p if self.system else MNT + p

    def sh(self, *cmd, **kw):
        return self.r.run(list(cmd), **kw)

    def chroot(self, *cmd, **kw):
        """Команда от root в целевой системе (в режиме «из системы» — на хосте)."""
        if self.system:
            return self.r.run(list(cmd), **kw)
        return self.r.run(["arch-chroot", MNT] + list(cmd), **kw)

    def as_user(self, *cmd, **kw):
        if self.system and not (hasattr(os, "geteuid") and os.geteuid() == 0):
            return self.r.run(list(cmd), **kw)
        return self.chroot("sudo", "-u", self.user, "-H", *cmd, **kw)

    def write(self, path, text, **kw):
        self.r.write(self.path(path), text, **kw)


def cpu_ucode():
    try:
        with open("/proc/cpuinfo") as f:
            t = f.read()
        if "GenuineIntel" in t:
            return "intel-ucode"
        if "AuthenticAMD" in t:
            return "amd-ucode"
    except OSError:
        pass
    return ""


def gpu_pkgs():
    try:
        out = subprocess.run(["lspci"], capture_output=True, text=True).stdout.lower()
    except (OSError, ValueError):
        return ["mesa"]
    pk = ["mesa"]
    if "amd" in out and ("vga" in out or "display" in out):
        pk.append("vulkan-radeon")
    if "intel" in out and "vga" in out:
        pk.append("vulkan-intel")
    return pk


def base_packages(cfg):
    pk = ["base", "linux", "linux-firmware", "base-devel", "sudo", "networkmanager", "nano", "vim", "neovim",
          "git", "curl", "wget", "flatpak", "python", "fastfetch", "pipewire", "pipewire-pulse", "pipewire-alsa",
          "wireplumber", "zram-generator", "noto-fonts", "noto-fonts-emoji", "ttf-jetbrains-mono",
          "bash-completion", "terminus-font", "kbd"]
    uc = cpu_ucode()
    if uc:
        pk.append(uc)
    pk += gpu_pkgs()
    if cfg.plan.boot == "grub":
        pk += ["grub", "efibootmgr"]
        if cfg.plan.windows:
            pk += ["os-prober", "ntfs-3g"]
    else:
        pk += ["efibootmgr"]
    pk += cfg.comp.pkgs
    seen, out = set(), []
    for x in pk:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


TOOLS = ["lsblk", "sgdisk", "parted", "partprobe", "mkfs.fat", "mkfs.ext4", "mount", "umount", "pacstrap",
         "genfstab", "arch-chroot", "blkid", "wipefs", "udevadm"]


def problems(mode, system=False):
    """Список (блокирует?, текст) — что мешает реальной установке."""
    if mode != "real":
        return []
    res = []
    if system:
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            res.append((True, "нужны права root: запустите через sudo"))
        if not shutil.which("pacman"):
            res.append((True, "не найден pacman: режим «из системы» работает только на Arch Linux"))
        return res
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        res.append((True, "нужны права root (на live-ISO вы уже root)"))
    if not os.path.isdir("/sys/firmware/efi"):
        res.append((True, "система загружена не в режиме UEFI — в v1 поддерживается только UEFI"))
    try:
        with open("/proc/meminfo") as f:
            kb = int(next(l for l in f if l.startswith("MemTotal")).split()[1])
        if kb < 1500 * 1024:
            res.append((False, "мало ОЗУ (%d MB): рекомендуется ≥ 2 GB, иначе установка может упасть" % (kb // 1024)))
    except (OSError, StopIteration, ValueError):
        pass
    miss = [t for t in TOOLS if not shutil.which(t)]
    if miss:
        res.append((True, "нет утилит: " + ", ".join(miss)))
    return res


# ── шаги ─────────────────────────────────────────────────────────────
def s_preflight(c):
    p = c.cfg.plan
    c.r.say("run", "режим: %s · загрузчик: %s" % (p.mode, p.boot))
    if c.r.mode == "real":
        c.sh("sh", "-c", "mountpoint -q %s && umount -R %s || true" % (MNT, MNT), check=False)
        if p.mode != "wipe" and p.boot == "systemd-boot":
            tmp = "/tmp/aster-esp"
            c.sh("mkdir", "-p", tmp)
            c.sh("mount", "-o", "ro", p.esp, tmp)
            try:
                free = shutil.disk_usage(tmp).free
            finally:
                c.sh("umount", tmp, check=False)
            c.r.say("ok", "свободно в EFI-разделе: %d MB" % (free // MiB))
            if free < ESP_SD_MIN:
                raise StepError("в EFI-разделе всего %d MB свободно — для systemd-boot нужно ≥ %d MB. "
                                "Вернитесь и выберите GRUB (он хранит ядра на корневом разделе)."
                                % (free // MiB, ESP_SD_MIN // MiB))
        c.sh("timedatectl", "set-ntp", "true", check=False)
        # archlinux.org бывает недоступен из отдельных сетей, хотя зеркала работают — достаточно любого узла
        hosts = ["https://geo.mirror.pkgbuild.com", "https://archlinux.org", "https://github.com"]
        for h in hosts:
            r, _ = c.sh("curl", "-fsSI", "--max-time", "8", h, check=False)
            if r == 0:
                c.r.say("ok", "сеть работает (%s)" % h.split("//")[1])
                break
        else:
            raise StepError("нет доступа в интернет (проверено: %s). Проверьте кабель/Wi-Fi (iwctl) и DNS."
                            % ", ".join(x.split("//")[1] for x in hosts))
        try:
            t = open("/etc/pacman.conf").read()
            t2 = re.sub(r"(?m)^#?ParallelDownloads.*$", "ParallelDownloads = 5", t)
            if "ParallelDownloads" not in t2:
                t2 = t2.replace("[options]\n", "[options]\nParallelDownloads = 5\n", 1)
            if not re.search(r"(?m)^DisableDownloadTimeout", t2):   # медленные зеркала не должны обрывать установку
                t2 = t2.replace("[options]\n", "[options]\nDisableDownloadTimeout\n", 1)
            if t2 != t:
                c.r.write("/etc/pacman.conf", t2)
        except OSError:
            pass
    c.r.say("ok", "проверки пройдены")


def s_partition(c):
    p = c.cfg.plan
    d = p.disk.path
    if p.mode == "wipe":
        c.r.say("warn", "очистка таблицы разделов %s" % d)
        c.sh("sgdisk", "--zap-all", d)
        c.sh("wipefs", "-a", "-f", d)
        c.sh("sgdisk", "-n", "1:0:+1G", "-t", "1:ef00", "-c", "1:EFI", d)
        c.sh("sgdisk", "-n", "2:0:0", "-t", "2:8300", "-c", "2:Aster-root", d)
    elif p.mode == "free":
        n = p.new_num
        start = "%d" % (p.start_b // p.disk.ss) if p.start_b else "0"
        c.sh("sgdisk", "-n", "%d:%s:0" % (n, start), "-t", "%d:8300" % n, "-c", "%d:Aster-root" % n, d)
        c.r.say("ok", "Windows и его разделы не затронуты")
    else:
        c.r.say("ok", "разметка выполнена вручную — используем %s" % p.root)
        return
    c.sh("partprobe", d, check=False)
    c.sh("udevadm", "settle", check=False)
    if c.r.mode == "real":
        for _ in range(50):
            if os.path.exists(p.root):
                break
            time.sleep(0.1)
        else:
            raise StepError("раздел %s не появился" % p.root)


def s_format(c):
    p = c.cfg.plan
    if p.format_esp:
        c.sh("mkfs.fat", "-F32", "-n", "EFI", p.esp)
    c.sh("mkfs.ext4", "-F", "-L", "Aster", p.root)


def s_mount(c):
    p = c.cfg.plan
    c.sh("mount", p.root, MNT)
    boot = MNT + ("/boot/efi" if p.boot == "grub" else "/boot")
    c.sh("mount", "--mkdir", p.esp, boot)
    _, c.uuid = c.sh("blkid", "-s", "UUID", "-o", "value", p.root, capture=True)
    c.r.say("ok", "разделы смонтированы в %s (UUID корня: %s)" % (MNT, c.uuid))


def s_pacstrap(c):
    pk = base_packages(c.cfg)
    c.r.say("run", "пакетов: %d" % len(pk))
    c.sh("pacstrap", "-K", MNT, *pk, retries=3)


def s_fstab(c):
    _, out = c.sh("genfstab", "-U", MNT, capture=True)
    c.r.write(MNT + "/etc/fstab", (out + "\n") if c.r.mode == "real" else "# dry\n")
    c.r.say("ok", "fstab создан")


def s_locale(c):
    cfg = c.cfg
    c.chroot("ln", "-sf", "/usr/share/zoneinfo/" + cfg.tz, "/etc/localtime")
    c.chroot("hwclock", "--systohc", check=False)
    c.write("/etc/locale.gen", "en_US.UTF-8 UTF-8\nru_RU.UTF-8 UTF-8\n")
    c.chroot("locale-gen")
    c.write("/etc/locale.conf", "LANG=%s\n" % cfg.lang)
    c.write("/etc/vconsole.conf", "KEYMAP=us\nFONT=cyr-sun16\n")
    c.write("/etc/hostname", cfg.hostname + "\n")
    c.write("/etc/hosts", "127.0.0.1 localhost\n::1 localhost\n127.0.1.1 %s\n" % cfg.hostname)
    if cfg.comp.tag != "TTY":
        c.write("/etc/X11/xorg.conf.d/00-keyboard.conf",
                'Section "InputClass"\n    Identifier "keyboard"\n    MatchIsKeyboard "on"\n'
                '    Option "XkbLayout" "us,ru"\n    Option "XkbOptions" "grp:alt_shift_toggle"\nEndSection\n')
    c.write("/etc/systemd/zram-generator.conf", "[zram0]\nzram-size = ram / 2\ncompression-algorithm = zstd\n")
    c.chroot("mkinitcpio", "-P")


def s_users(c):
    cfg = c.cfg
    c.chroot("chpasswd", input="root:%s\n" % cfg.root_pw)
    for i, (name, pw) in enumerate(cfg.users):
        c.chroot("useradd", "-m", "-G", "wheel", "-s", "/bin/bash", name)
        c.chroot("chpasswd", input="%s:%s\n" % (name, pw))
    c.write("/etc/sudoers.d/10-wheel", "%wheel ALL=(ALL:ALL) ALL\n", mode=0o440)
    c.r.say("ok", "пользователи: root, " + ", ".join(n for n, _ in cfg.users))


def s_bootloader(c):
    p = c.cfg.plan
    if p.boot == "grub":
        c.chroot("grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi",
                 "--bootloader-id=Aster", "--recheck")
        if p.windows:
            c.write("/etc/default/grub", "\nGRUB_DISABLE_OS_PROBER=false\n", append=True)
        c.chroot("grub-mkconfig", "-o", "/boot/grub/grub.cfg")
        if p.windows:
            c.r.say("ok", "os-prober ищет Windows (если не нашёлся — см. README, раздел «Windows не в меню»)")
    else:
        rc, _ = c.chroot("bootctl", "install", check=False)
        if rc != 0:
            c.chroot("bootctl", "install", "--no-variables")
        uc = cpu_ucode()
        c.write("/boot/loader/loader.conf", "default aster.conf\ntimeout 4\nconsole-mode max\neditor no\n")
        ent = "title   Arch Linux (Aster)\nlinux   /vmlinuz-linux\n"
        if uc:
            ent += "initrd  /%s.img\n" % uc
        ent += "initrd  /initramfs-linux.img\noptions root=UUID=%s rw quiet\n" % (c.uuid or "DRY-UUID")
        c.write("/boot/loader/entries/aster.conf", ent)
        c.chroot("bootctl", "update", check=False)
        c.r.say("ok", "systemd-boot установлен (Windows подхватывается автоматически, если EFI общий)")


def s_services(c):
    en = ["NetworkManager", "systemd-timesyncd", "fstrim.timer"]
    if c.cfg.comp.dm:
        en.append(c.cfg.comp.dm)
    for s in en:
        c.chroot("systemctl", "enable", s)


# ── пост-установка ───────────────────────────────────────────────────
TMP_SUDO = "/etc/sudoers.d/99-aster-tmp"


def s_post_prepare(c):
    c.chroot("sed", "-i", "0,/^\\[options\\]/s//[options]\\nDisableDownloadTimeout/", "/etc/pacman.conf", check=False)
    c.write(TMP_SUDO, "%s ALL=(ALL) NOPASSWD: ALL\n" % c.user, mode=0o440)
    if any(s.name == "Steam" for s in c.cfg.software):
        c.chroot("sed", "-i", r"/^#\[multilib\]/,/^#Include/ s/^#//", "/etc/pacman.conf")
        c.chroot("pacman", "-Sy", "--noconfirm")
    c.chroot("flatpak", "remote-add", "--if-not-exists", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo",
             check=False)


def s_aur_helper(c):
    name, pkg = next((h[0], h[1]) for h in AUR_HELPERS if h[0] == c.cfg.aur_helper)
    script = ("cd /tmp && rm -rf %s && git clone https://aur.archlinux.org/%s.git && cd %s && "
              "makepkg -si --noconfirm") % (pkg, pkg, pkg)
    c.as_user("bash", "-c", script)


def retry_cmd(c, s):
    h = c.cfg.aur_helper
    if s.src == "pacman":
        return "sudo pacman -S --needed " + s.pkg
    if s.src == "aur":
        return "%s -S --needed %s" % (h, s.pkg)
    if s.src == "flatpak":
        return "flatpak install flathub " + s.pkg
    return "# скачать вручную: " + s.pkg


def make_item_step(s):
    def fn(c):
        try:
            if s.src == "pacman":
                c.chroot("pacman", "-S", "--noconfirm", "--needed", *s.pkg.split(), retries=3)
            elif s.src == "aur":
                c.as_user(c.cfg.aur_helper, "-S", "--noconfirm", "--needed", s.pkg)
            elif s.src == "flatpak":
                c.chroot("flatpak", "install", "-y", "--noninteractive", "flathub", s.pkg, retries=2)
            elif s.src == "github":
                c.sh("curl", "-fL", s.pkg, "-o", c.path("/tmp/aster-dl.pkg.tar.zst"), retries=3)
                c.chroot("pacman", "-U", "--noconfirm", "/tmp/aster-dl.pkg.tar.zst")
            if s.name == "Docker":
                c.chroot("systemctl", "enable", "docker")
                c.chroot("usermod", "-aG", "docker", c.user)
        except StepError as e:
            c.failed.append((s.name, retry_cmd(c, s)))
            raise e
    return fn


def s_comp_aur(c):
    try:
        c.as_user(c.cfg.aur_helper, "-S", "--noconfirm", "--needed", *c.cfg.comp.aur)
    except StepError:
        c.failed.append((c.cfg.comp.name, "%s -S %s" % (c.cfg.aur_helper, " ".join(c.cfg.comp.aur))))
        raise



# ── шаги режима «из системы» ────────────────────────────────────────
ASTER_REPO = "https://github.com/setagram/aster-test"


def aster_dir():
    return "/home/%s/.local/share/aster" % real_user() if real_user() != "root" else "/root/.local/share/aster"


def _git_as_user(*args, timeout=25):
    cmd = ["git", "-C", aster_dir()] + list(args)
    if hasattr(os, "geteuid") and os.geteuid() == 0 and real_user() != "root":
        cmd = ["sudo", "-u", real_user(), "-H"] + cmd
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def aster_update_status():
    """'none' — Aster не установлен, 'current' — актуальная версия, 'available' — есть обновление, 'unknown' — не удалось проверить."""
    if not os.path.isdir(aster_dir() + "/.git"):
        return "none"
    try:
        if _git_as_user("fetch", "--quiet", "origin").returncode != 0:
            return "unknown"
        a = _git_as_user("rev-parse", "HEAD").stdout.strip()
        b = _git_as_user("rev-parse", "@{u}").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return "available" if a and b and a != b else "current"



def pacman_missing(c, pkgs):
    """Каких пакетов (из pkgs) нет в системе. pacman -T только читает, поэтому работает и в dry-run."""
    if c.r.mode == "demo" or not shutil.which("pacman"):
        return list(pkgs)
    _, out = c.r.run(["pacman", "-T"] + list(pkgs), check=False, capture=True, ro=True)
    return [l.strip() for l in (out or "").splitlines() if l.strip()]


def pacman_install(c, pkgs):
    """Ставит только недостающее, без -y и без полного обновления системы (быстро).
    Если пакеты не скачались (устаревшие базы) — повторяет с -Syu."""
    miss = pacman_missing(c, pkgs)
    if not miss:
        c.r.say("ok", "уже установлено: " + " ".join(pkgs[:6]) + (" …" if len(pkgs) > 6 else ""))
        return
    c.r.say("run", "нужно поставить: " + " ".join(miss))
    try:
        c.chroot("pacman", "-S", "--noconfirm", "--needed", *miss)
    except StepError:
        c.r.say("warn", "не вышло — обновляю базы пакетов и пробую ещё раз")
        c.chroot("pacman", "-Syu", "--noconfirm", "--needed", *miss, retries=2)


def s_sys_prepare(c):
    """Временный sudo без пароля (для AUR-помощника и flatpak), multilib для Steam, базовые утилиты."""
    c.write(TMP_SUDO, "%s ALL=(ALL) NOPASSWD: ALL\n" % c.user, mode=0o440)
    names = {s.name for s in c.cfg.software}
    need_aur = bool(c.cfg.comp.aur) or any(s.src == "aur" for s in c.cfg.software) or c.cfg.shell in AUR_SHELLS
    base = []
    if need_aur:
        base += ["base-devel", "git"]
    if c.cfg.shell.startswith("Aster"):
        base += ["git"]
    if any(s.src == "flatpak" for s in c.cfg.software):
        base += ["flatpak"]
    if "Steam" in names:
        try:
            with open("/etc/pacman.conf", encoding="utf-8") as f:
                has = re.search(r"^\[multilib\]", f.read(), re.M) is not None
        except OSError:
            has = False
        if not has:
            c.r.say("warn", "включаю multilib в /etc/pacman.conf (нужен для Steam)")
            c.chroot("sed", "-i", r"/^#\[multilib\]/,/^#Include/ s/^#//", "/etc/pacman.conf")
    if base:
        pacman_install(c, sorted(set(base)))
    if any(s.src == "flatpak" for s in c.cfg.software):
        c.chroot("flatpak", "remote-add", "--if-not-exists", "flathub",
                 "https://dl.flathub.org/repo/flathub.flatpakrepo", check=False)


def s_sys_comp(c):
    """Пакеты композитора/рабочего стола. -Syu, чтобы не получить частичное обновление."""
    pk = c.cfg.comp.pkgs
    if pacman_missing(c, pk[:1]) == []:
        c.r.say("ok", "%s уже установлен — пропускаю (ваши настройки не трогаю)" % c.cfg.comp.name)
        return
    try:
        pacman_install(c, pk)
    except StepError:
        c.failed.append((c.cfg.comp.name, "sudo pacman -S --needed " + " ".join(pk)))
        raise


def s_sys_aur_helper(c):
    if shutil.which(c.cfg.aur_helper):
        c.r.say("ok", "%s уже установлен" % c.cfg.aur_helper)
        return
    s_aur_helper(c)


def s_aster_shell(c):
    try:
        pacman_install(c, ["quickshell", "wl-clipboard", "git"])
        if pacman_missing(c, ["matugen"]):
            c.chroot("pacman", "-S", "--noconfirm", "--needed", "matugen", check=False)   # тема из обоев: необязательно
        dest = c.home + "/.local/share/aster"
        c.as_user("bash", "-c",
                  "set -e; if [ -d %(d)s/.git ]; then git -C %(d)s pull --ff-only; "
                  "else mkdir -p $(dirname %(d)s) && git clone --depth 1 %(r)s %(d)s; fi; "
                  "bash %(d)s/shell/install.sh --link" % {"d": dest, "r": ASTER_REPO})
        if c.cfg.comp.name == "Hyprland":
            c.as_user("bash", "-c",
                      'set -e; d="$HOME/.config/hypr"; mkdir -p "$d"; '
                      'cp "$HOME/.local/share/aster/shell/hypr/aster.lua" "$d/aster.lua"; '
                      'if [ -f "$d/hyprland.lua" ] && ! grep -q \'require("aster")\' "$d/hyprland.lua"; then '
                      'cp "$d/hyprland.lua" "$d/hyprland.lua.aster-bak"; printf \'\\nrequire("aster")\\n\' >> "$d/hyprland.lua"; fi')
            c.r.say("ok", "aster.lua положен в ~/.config/hypr (если был hyprland.lua — подключён, копия .aster-bak)")
    except StepError:
        c.failed.append(("Aster Shell", "bash ~/.local/share/aster/shell/install.sh --link"))
        raise


def s_aster_update(c):
    try:
        c.as_user("bash", "-c", "set -e; git -C %(d)s pull --ff-only; bash %(d)s/shell/install.sh --link" % {"d": c.home + "/.local/share/aster"})
    except StepError:
        c.failed.append(("Обновление Aster", "git -C ~/.local/share/aster pull && bash ~/.local/share/aster/shell/install.sh --link"))
        raise


# Шеллы из AUR: пакеты и команда автозапуска (по документации проектов; на реальной системе не проверено)
AUR_SHELLS = {
    "Noctalia Shell": (["noctalia-shell"], "qs -c noctalia-shell", "noctalia"),
    "Caelestia": (["caelestia-shell", "caelestia-cli"], "caelestia shell -d", "caelestia"),
}


def s_shell_stub(c):
    """Noctalia / Caelestia — через AUR; Serpantinum — клонирование и памятка (у него свой интерактивный установщик)."""
    name = c.cfg.shell
    try:
        if name == "Serpantinum":
            pacman_install(c, ["git", "quickshell"])
            c.as_user("bash", "-c",
                      "set -e; d=$HOME/serpantinum; [ -d $d/.git ] || git clone --depth 1 "
                      "https://github.com/ilyamiro/serpantinum $d")
            c.r.write(c.path(c.home + "/aster-first-run.sh"),
                      "#!/bin/bash\n# Serpantinum склонирован в ~/serpantinum. У него свой интерактивный установщик —\n"
                      "# запустите его из этой папки и следуйте README (там же выбор телеметрии: по умолчанию она включена).\n"
                      "cd ~/serpantinum && ls && less README.md\n")
            c.chroot("chown", "%s:%s" % (c.user, c.user), c.home + "/aster-first-run.sh", check=False)
            c.r.say("warn", "Serpantinum склонирован в ~/serpantinum — запустите его установщик сами (см. ~/aster-first-run.sh)")
            return
        pk, cmd, mod = AUR_SHELLS[name]
        c.as_user(c.cfg.aur_helper, "-S", "--noconfirm", "--needed", *pk)
        if c.cfg.comp.name == "Hyprland":
            lua = ('hl.on("hyprland.start", function() hl.exec_cmd("%s") end)\n' % cmd)
            c.r.write(c.path(c.home + "/.config/hypr/%s.lua" % mod), lua)
            c.as_user("bash", "-c",
                      'd="$HOME/.config/hypr"; chown -R $(id -u):$(id -g) "$d"; '
                      'if [ -f "$d/hyprland.lua" ] && ! grep -q \'require("%(m)s")\' "$d/hyprland.lua"; then '
                      'cp "$d/hyprland.lua" "$d/hyprland.lua.%(m)s-bak"; printf \'\\nrequire("%(m)s")\\n\' >> "$d/hyprland.lua"; fi' % {"m": mod})
            c.r.say("ok", "автозапуск добавлен: %s (копия hyprland.lua.%s-bak)" % (cmd, mod))
        else:
            c.r.say("warn", "добавьте в автозапуск композитора вручную: %s" % cmd)
    except StepError:
        c.failed.append((name, "%s -S %s" % (c.cfg.aur_helper, " ".join(AUR_SHELLS.get(name, ([name],))[0]))))
        raise


def s_finish(c):
    c.sh("rm", "-f", c.path(TMP_SUDO), check=False)
    if c.failed:
        lines = ["#!/bin/bash", "# Эти программы не поставились при установке. Запустите: bash ~/aster-retry.sh", ""]
        lines += ["# %s\n%s\n" % f for f in c.failed]
        path = "%s/aster-retry.sh" % c.home
        c.r.write(c.path(path), "\n".join(lines))
        c.chroot("chown", "%s:%s" % (c.user, c.user), path, check=False)
        c.r.say("warn", "не поставилось: %s — команды в ~/aster-retry.sh" % ", ".join(f[0] for f in c.failed))
    if c.system:
        c.r.say("ok", "готово")
        return
    if c.r.mode == "real" and os.path.exists(LOG_PATH):
        try:
            shutil.copy(LOG_PATH, MNT + "/var/log/aster-install.log")
        except OSError:
            pass
    if c.r.mode == "real":
        for f in os.listdir("/tmp"):
            if f.startswith("aster-gpt-backup-"):
                try:
                    shutil.copy("/tmp/" + f, MNT + "/root/" + f)
                except OSError:
                    pass
    c.sh("sync", check=False)
    c.sh("umount", "-R", MNT, check=False)
    c.r.say("ok", "система размонтирована, можно перезагружаться")


def build_system_steps(cfg):
    """Режим «из системы»: только пакеты и шелл, диск/пользователи/загрузчик не трогаем."""
    post = [Step("Подготовка (sudo, flatpak, multilib)", s_sys_prepare)]
    if cfg.comp.pkgs:
        post.append(Step("Окружение: %s" % cfg.comp.name, s_sys_comp, fatal=False))
    if cfg.comp.aur or any(s.src == "aur" for s in cfg.software) or cfg.shell in AUR_SHELLS:
        post.append(Step("AUR-помощник: %s" % cfg.aur_helper, s_sys_aur_helper, fatal=False))
    if cfg.comp.aur:
        post.append(Step("Окружение: %s (AUR)" % cfg.comp.name, s_comp_aur, fatal=False))
    if cfg.shell and cfg.shell != "Без шелла" and cfg.comp.qs:
        fn = s_aster_shell if cfg.shell.startswith("Aster") else s_shell_stub
        post.append(Step("Шелл: %s" % cfg.shell, fn, fatal=False))
    for s in cfg.software:
        post.append(Step("Программа: %s" % s.name, make_item_step(s), fatal=False))
    post.append(Step("Завершение", s_finish, fatal=False))
    return [], post


def build_update_steps(cfg):
    return [], [Step("Обновление Aster", s_aster_update), Step("Завершение", s_finish, fatal=False)]


def build_steps(cfg):
    """(base_steps, post_steps)"""
    if getattr(cfg, "update", False):
        return build_update_steps(cfg)
    if cfg.system:
        return build_system_steps(cfg)
    p = cfg.plan
    base = [
        Step("Проверка системы", s_preflight),
    ] + ([Step("Сжатие раздела Windows", s_shrink)] if p.shrink else []) + [
        Step("Разметка диска", s_partition),
        Step("Файловые системы", s_format),
        Step("Монтирование", s_mount),
        Step("Установка базовой системы", s_pacstrap),
        Step("Таблица fstab", s_fstab),
        Step("Язык, время, имя компьютера", s_locale),
        Step("Пользователи", s_users),
        Step("Загрузчик (%s)" % ("GRUB" if p.boot == "grub" else "systemd-boot"), s_bootloader),
        Step("Службы", s_services),
    ]
    post = [Step("Подготовка (flatpak, sudo)", s_post_prepare)]
    post.append(Step("AUR-помощник: %s" % cfg.aur_helper, s_aur_helper, fatal=False))
    if cfg.comp.aur:
        post.append(Step("Окружение: %s (AUR)" % cfg.comp.name, s_comp_aur, fatal=False))
    if cfg.shell and cfg.shell != "Без шелла" and cfg.comp.qs:
        post.append(Step("Шелл: %s" % cfg.shell, s_aster_shell if cfg.shell.startswith("Aster") else s_shell_stub, fatal=False))
    for s in cfg.software:
        post.append(Step("Программа: %s" % s.name, make_item_step(s), fatal=False))
    post.append(Step("Завершение", s_finish, fatal=False))
    return base, post


# ── фоновое выполнение ───────────────────────────────────────────────
class Worker(threading.Thread):
    def __init__(self, steps, ctx):
        super().__init__(daemon=True)
        self.steps, self.ctx = steps, ctx
        self.status = ["wait"] * len(steps)   # wait run ok fail
        self.cur = 0
        self.error = None
        self.finished = False
        self.lines = deque(maxlen=300)
        ctx.r.on_line = lambda lvl, s: self.lines.append((lvl, s))

    def run(self):
        for i, st in enumerate(self.steps):
            self.cur = i
            self.status[i] = "run"
            try:
                st.fn(self.ctx)
                self.status[i] = "ok"
            except Exception as e:      # noqa: BLE001 — любая причина должна дойти до экрана
                self.status[i] = "fail"
                self.ctx.r.say("err", "%s: %s" % (st.title, e))
                if st.fatal:
                    self.error = "%s: %s" % (st.title, e)
                    break
        else:
            self.cur = len(self.steps)
        self.finished = True


# ── прочее ───────────────────────────────────────────────────────────
def detect_tz():
    tz = os.environ.get("ASTER_TZ")
    if tz:
        return tz
    try:
        import urllib.request
        with urllib.request.urlopen("https://ipapi.co/timezone/", timeout=3) as r:
            t = r.read().decode().strip()
        if re.fullmatch(r"[A-Za-z_]+/[A-Za-z_+\-0-9/]+", t):
            return t
    except Exception:                    # noqa: BLE001 — сеть может быть недоступна
        pass
    return "UTC"


def is_live_iso():
    return os.path.isdir("/run/archiso")


def fake_disks(windows=True, free=True):
    d = Disk("/dev/nvme0n1", "Demo NVMe 512GB", 512 * GiB, "gpt")
    if windows:
        def seq(specs):
            pos, out = 1 * MiB, []
            for path, num, size, fs, label, pt, kind in specs:
                out.append(Part(path, num, pos, pos + size, size, fs, label, pt, kind))
                pos += size
            return out, pos
        specs = [("/dev/nvme0n1p1", 1, int(0.26 * GiB), "vfat", "", PT_ESP, "esp"),
                 ("/dev/nvme0n1p2", 2, int(0.016 * GiB), "", "", PT_MSR, "msr"),
                 ("/dev/nvme0n1p3", 3, (238 if free else 510) * GiB, "ntfs", "Windows", PT_BASIC, "win"),
                 ("/dev/nvme0n1p4", 4, 1 * GiB, "ntfs", "", PT_WINRE, "rec")]
        d.parts, pos = seq(specs)
        if free:
            d.parts.append(Part("", 0, pos, d.size, int(272.7 * GiB), "", "", "", "free"))
    else:
        d.parts = [Part("", 0, 0, 0, 511 * GiB, "", "", "", "free")]
    return [d]
