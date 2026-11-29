"""Проверки ядра на поддельных данных lsblk/parted. Запуск: python3 -m unittest -v tests/test_core.py"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import aster_core as core  # noqa: E402

G = 1 << 30
M = 1 << 20

LSBLK = json.dumps({"blockdevices": [
    {"name": "/dev/nvme0n1", "size": 512 * G, "type": "disk", "model": "Samsung SSD", "rm": False, "ro": False,
     "pttype": "gpt", "mountpoints": [None], "children": [
         {"name": "/dev/nvme0n1p1", "size": 260 * M, "type": "part", "fstype": "vfat", "parttype": core.PT_ESP,
          "mountpoints": [None]},
         {"name": "/dev/nvme0n1p2", "size": 16 * M, "type": "part", "fstype": None, "parttype": core.PT_MSR,
          "mountpoints": [None]},
         {"name": "/dev/nvme0n1p3", "size": 238 * G, "type": "part", "fstype": "ntfs", "label": "Windows",
          "parttype": core.PT_BASIC, "mountpoints": [None]},
         {"name": "/dev/nvme0n1p4", "size": 1 * G, "type": "part", "fstype": "ntfs", "parttype": core.PT_WINRE,
          "mountpoints": [None]}]},
    {"name": "/dev/sda", "size": 16 * G, "type": "disk", "model": "USB", "rm": True, "ro": False, "pttype": "dos",
     "mountpoints": [None], "children": [
         {"name": "/dev/sda1", "size": 1 * G, "type": "part", "fstype": "iso9660",
          "mountpoints": ["/run/archiso/bootmnt"]}]},
    {"name": "/dev/loop0", "size": 1 * G, "type": "loop", "mountpoints": ["/run/archiso/airootfs"]},
]})

NVME_PARTED = """BYT;
/dev/nvme0n1:549755813888B:nvme:512:512:gpt:Samsung SSD:;
1:1048576B:273678335B:272629760B:fat32:EFI system partition:boot, esp;
2:273678336B:290455551B:16777216B::Microsoft reserved partition:msftres;
3:290455552B:256000000000B:255709544448B:ntfs:Basic data partition:msftdata;
4:256000000001B:257073741823B:1073741823B:ntfs::hidden, diag;
1:257073741824B:549754765823B:292681023999B:free;
"""
SDA_PARTED = """BYT;
/dev/sda:17179869184B:scsi:512:512:msdos:USB:;
1:1048576B:1073741823B:1072693248B:::;
"""


def parted_for(dev):
    return {"/dev/nvme0n1": NVME_PARTED, "/dev/sda": SDA_PARTED}[dev]


class Scan(unittest.TestCase):
    def setUp(self):
        self.disks = core.scan_disks(LSBLK, parted_for)

    def test_loop_skipped_and_live_marked(self):
        self.assertEqual([d.dev for d in self.disks], ["nvme0n1", "sda"])
        self.assertTrue(self.disks[1].live)
        self.assertFalse(self.disks[0].live)

    def test_windows_detected(self):
        d = self.disks[0]
        self.assertEqual([p.kind for p in d.parts], ["esp", "msr", "win", "rec", "free"])
        self.assertTrue(d.has_windows)
        self.assertEqual(d.pt, "gpt")
        self.assertGreater(d.free_usable().size, 200 * G)

    def test_ventoy_style_nested_mount_marks_live(self):
        n = {"name": "/dev/sdb", "size": 64 * G, "type": "disk", "mountpoints": [None], "children": [
            {"name": "/dev/sdb1", "size": 60 * G, "type": "part", "fstype": "exfat", "mountpoints": [None],
             "children": [{"name": "/dev/mapper/ventoy", "type": "dm", "mountpoints": ["/run/archiso/bootmnt"]}]}]}
        self.assertTrue(core.build_disk(n, None).live)

    def test_blank_disk(self):
        blank = {"name": "/dev/vda", "size": 64 * G, "type": "disk", "mountpoints": [None]}
        d = core.build_disk(blank, None)
        self.assertEqual([p.kind for p in d.parts], ["free"])


class Plans(unittest.TestCase):
    def setUp(self):
        self.d = core.scan_disks(LSBLK, parted_for)[0]

    def test_free_plan_picks_next_number(self):
        p = core.plan_free(self.d, "grub")
        self.assertEqual(p.new_num, 5)
        self.assertEqual(p.root, "/dev/nvme0n1p5")
        self.assertEqual(p.esp, "/dev/nvme0n1p1")
        rows = p.after_rows()
        self.assertEqual(sum(r["new"] for r in rows), 1)

    def test_free_needs_space(self):
        self.d.parts[-1].size = 5 * G
        with self.assertRaises(ValueError):
            core.plan_free(self.d, "grub")

    def test_wipe_paths(self):
        p = core.plan_wipe(self.d, "systemd-boot")
        self.assertEqual((p.esp, p.root), ("/dev/nvme0n1p1", "/dev/nvme0n1p2"))
        self.assertEqual(core.part_path("/dev/sda", 2), "/dev/sda2")


def make_cfg(plan, comp="Hyprland", soft=("Firefox", "Steam", "Docker", "AyuGram (fork Telegram)", "Happ Proxy")):
    c = next(x for x in core.COMPOSITORS if x.name == comp)
    return core.Config(plan, [("alice", "p@ss:word")], "rootpw!", c, "Aster Shell [BETA]",
                       [s for s in core.SOFTWARE if s.name in soft], "paru", "Asia/Vladivostok")


class DryRun(unittest.TestCase):
    def run_all(self, plan, **kw):
        fd, path = tempfile.mkstemp()
        os.close(fd)
        r = core.Runner("dry", log_path=path)
        cfg = make_cfg(plan, **kw)
        ctx = core.Ctx(r, cfg)
        base, post = core.build_steps(cfg)
        w = core.Worker(base + post, ctx)
        w.run()
        with open(path) as f:
            log = f.read()
        os.unlink(path)
        return w, log

    def test_free_grub_flow(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        w, log = self.run_all(core.plan_free(d, "grub"))
        self.assertIsNone(w.error, log)
        self.assertEqual(set(w.status), {"ok"})
        self.assertIn("sgdisk -n 5:0:0 -t 5:8300", log)
        self.assertNotIn("zap-all", log)                 # Windows не трогаем
        self.assertNotIn("mkfs.fat", log)                # EFI Windows не форматируем
        self.assertIn("mkfs.ext4 -F -L Aster /dev/nvme0n1p5", log)
        self.assertIn("mount --mkdir /dev/nvme0n1p1 /mnt/boot/efi", log)
        self.assertIn("os-prober", log)
        self.assertIn("grub-install --target=x86_64-efi", log)
        self.assertIn("paru -S --noconfirm --needed ayugram-desktop-bin", log)
        self.assertIn("/etc/pacman.conf", log)           # multilib для Steam

    def test_wipe_sdboot_flow(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        w, log = self.run_all(core.plan_wipe(d, "systemd-boot"), comp="KDE Plasma")
        self.assertIsNone(w.error, log)
        self.assertIn("sgdisk --zap-all /dev/nvme0n1", log)
        self.assertIn("mkfs.fat -F32 -n EFI /dev/nvme0n1p1", log)
        self.assertIn("mount --mkdir /dev/nvme0n1p1 /mnt/boot", log)
        self.assertIn("bootctl install", log)
        self.assertIn("systemctl enable sddm", log)

    def test_passwords_never_logged(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        _, log = self.run_all(core.plan_wipe(d, "grub"))
        self.assertNotIn("rootpw!", log)
        self.assertNotIn("p@ss:word", log)

    def test_mango_needs_aur(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        w, log = self.run_all(core.plan_wipe(d, "grub"), comp="Mango (MangoWC)")
        self.assertIn("mangowc-git", log)

    def test_tty_has_no_dm(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        w, log = self.run_all(core.plan_wipe(d, "grub"), comp="Без GUI (TTY)")
        self.assertNotIn("sddm", log)
        self.assertNotIn("00-keyboard.conf", log)


class Retry(unittest.TestCase):
    def test_retries_until_success(self):
        flag = tempfile.mktemp()
        r = core.Runner("real", log_path=os.devnull)
        r.retry_delay = 0
        cmd = ["sh", "-c", "if [ -f %s ]; then exit 0; else touch %s; exit 1; fi" % (flag, flag)]
        try:
            self.assertEqual(r.run(cmd, retries=3)[0], 0)
        finally:
            os.path.exists(flag) and os.unlink(flag)

    def test_gives_up(self):
        r = core.Runner("real", log_path=os.devnull)
        r.retry_delay = 0
        with self.assertRaises(core.StepError):
            r.run(["false"], retries=2)

    def test_missing_command_not_retried(self):
        r = core.Runner("real", log_path=os.devnull)
        r.retry_delay = 0
        seen = []
        r.on_line = lambda lvl, s: seen.append(lvl)
        with self.assertRaises(core.StepError):
            r.run(["definitely-not-a-command"], retries=3)
        self.assertNotIn("warn", seen)


class Parsing(unittest.TestCase):
    def test_package_list_unique(self):
        d = core.scan_disks(LSBLK, parted_for)[0]
        pk = core.base_packages(make_cfg(core.plan_free(d, "grub")))
        self.assertEqual(len(pk), len(set(pk)))
        self.assertIn("os-prober", pk)
        self.assertIn("ntfs-3g", pk)

    def test_catalog_sane(self):
        names = [s.name for s in core.SOFTWARE]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(s.cat in core.CATS for s in core.SOFTWARE))

    def test_system_mode_installs_only_missing(self):
        """Режим «из системы»: уже установленное пропускается, -Syu не вызывается."""
        import stat, tempfile
        d = tempfile.mkdtemp()
        fake = os.path.join(d, "pacman")
        with open(fake, "w") as f:      # «установлены» hyprland и kitty; -T печатает недостающие
            f.write('#!/bin/sh\n[ "$1" = "-T" ] || exit 0\nshift\nfor p in "$@"; do case $p in hyprland|kitty) ;; '
                    '*) echo $p;; esac; done\nexit 0\n')
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        old = os.environ["PATH"]
        os.environ["PATH"] = d + ":" + old
        try:
            comp = next(c for c in core.COMPOSITORS if c.name == "Hyprland")
            cfg = core.Config(None, [("u", "")], "", comp, "", [], "yay", "UTC", system=True)
            lines = []
            r = core.Runner("dry", on_line=lambda lvl, t: lines.append(t), log_path=os.devnull)
            c = core.Ctx(r, cfg)
            core.pacman_install(c, ["hyprland", "kitty", "wofi"])
            self.assertTrue(any(l.startswith("$ pacman -S --noconfirm --needed wofi") for l in lines), lines)
            self.assertFalse(any("-Syu" in l for l in lines))
            lines.clear()
            core.s_sys_comp(c)               # hyprland уже стоит — всё пропускается
            self.assertFalse(any(l.startswith("$ pacman -S") for l in lines), lines)
            self.assertTrue(any("уже установлен" in l for l in lines))
        finally:
            os.environ["PATH"] = old

    def test_shrink_commands_dry(self):
        """Порядок и параметры команд сжатия: проба → пробный прогон → ntfsresize → sgdisk с тем же началом/типом."""
        d = core.fake_disks(True, False)[0]
        w = core.windows_part(d)
        d2, sp = core.project_shrink(d, w, 60 * core.GiB)
        self.assertEqual(sp.new_size % core.MiB, 0)
        plan = core.plan_free(d2, "grub", sp)
        cfg = core.Config(plan, [("u", "p")], "r", core.COMPOSITORS[0], "", [], "yay", "UTC")
        lines = []
        r = core.Runner("dry", on_line=lambda lvl, t: lines.append(t), log_path=os.devnull)
        core.s_shrink(core.Ctx(r, cfg))
        cmds = [l for l in lines if l.startswith("$ ")]
        names = [c.split()[1] for c in cmds]
        self.assertEqual(names[:1], ["sgdisk"])        # сначала копия таблицы
        i_probe = next(i for i, c in enumerate(cmds) if "ntfs-3g.probe" in c)
        i_sim = next(i for i, c in enumerate(cmds) if "ntfsresize --no-action" in c)
        i_real = next(i for i, c in enumerate(cmds) if "ntfsresize --no-progress-bar --size" in c)
        i_tab = next(i for i, c in enumerate(cmds) if "sgdisk -d 3 -n 3:" in c)
        self.assertTrue(i_probe < i_sim < i_real < i_tab, cmds)
        self.assertIn("-t 3:", cmds[i_tab])
        self.assertIn("-u 3:", cmds[i_tab])
        # раздел Arch создаётся ровно с начала освободившегося места, а не «с наибольшего свободного»
        part_cmds = []
        r2 = core.Runner("dry", on_line=lambda lvl, t: part_cmds.append(t), log_path=os.devnull)
        core.s_partition(core.Ctx(r2, cfg))
        self.assertTrue(any(("-n 5:%d:0" % (plan.start_b // d.ss)) in c for c in part_cmds), part_cmds)

    def test_shrink_steps_order(self):
        d = core.fake_disks(True, False)[0]
        w = core.windows_part(d)
        d2, sp = core.project_shrink(d, w, 40 * core.GiB)
        cfg = core.Config(core.plan_free(d2, "grub", sp), [("u", "p")], "r", core.COMPOSITORS[0], "", [], "yay", "UTC")
        names = [s.title for s in core.build_steps(cfg)[0]]
        self.assertEqual(names[:3], ["Проверка системы", "Сжатие раздела Windows", "Разметка диска"])

    def test_no_shrink_without_request(self):
        d = core.fake_disks(True, True)[0]
        cfg = core.Config(core.plan_free(d, "grub"), [("u", "p")], "r", core.COMPOSITORS[0], "", [], "yay", "UTC")
        self.assertNotIn("Сжатие раздела Windows", [s.title for s in core.build_steps(cfg)[0]])


if __name__ == "__main__":
    unittest.main()
