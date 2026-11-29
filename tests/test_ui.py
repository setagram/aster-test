"""Сквозной прогон интерфейса (demo-режим): проходит все 11 этапов клавишами, как пользователь."""
import os
import sys
import time
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["ASTER_LOG"] = "/tmp/aster-test-ui.log"
import aster_installer as ai  # noqa: E402


class Flow(unittest.TestCase):
    def drive(self, windows=True, cols=100, rows=40):
        app = ai.App(types.SimpleNamespace(windows=windows), "demo")
        self.t0 = time.perf_counter()
        self.app, self.cols, self.rows = app, cols, rows
        self.seen = []
        return app

    def frame(self):
        g = self.app.render(self.cols, self.rows, time.perf_counter() - self.t0)
        d = g.diff(None)
        assert "38;2" in d or ai.TTY
        return g.plain()

    def key(self, *ks):
        for k in ks:
            self.frame()
            self.app.key(k)

    def typ(self, s):
        for ch in s:
            self.key("space" if ch == " " else ch)

    def wait_for(self, text, timeout=15):
        end = time.time() + timeout
        while time.time() < end:
            if text in self.frame():
                return
            time.sleep(0.05)
        self.fail("не дождались %r на экране:\n%s" % (text, self.frame()))

    def run_flow(self, windows):
        self.drive(windows)
        self.wait_for("Добро пожаловать")
        self.key("enter")
        self.typ("secret12"); self.key("enter"); self.typ("secret12"); self.key("enter")
        self.typ("alice"); self.key("enter")
        self.typ("pass1234"); self.key("enter"); self.typ("pass1234"); self.key("enter")
        self.key("enter")                         # «Нет» — второго пользователя нет
        self.wait_for("режим разметки")
        self.key("enter")                         # автоматически
        if windows:
            self.wait_for("Найден Windows")
            self.key("enter")                     # Да, dualboot
        self.wait_for("Выберите загрузчик")
        self.key("enter")
        self.wait_for("Вот что получится")
        self.key("enter")                         # Продолжить (кнопка по умолчанию)
        self.wait_for("Применить эту разметку")
        self.key("right", "enter")                # c1: да (sel 0 -> toggle -> 1)
        self.wait_for("Точно?")
        self.key("right", "enter")
        self.wait_for("yes")
        self.typ("yes"); self.key("enter")
        self.key("enter")                         # Hyprland
        self.wait_for("теперь задайте внешний вид")
        self.key("enter")                         # шелл
        self.wait_for("Поиск")
        self.key("down", "space", "enter")        # + ещё одна программа
        self.wait_for("Какой установить")
        self.key("enter")                         # yay
        self.wait_for("Мы полностью готовы")
        self.key("right", "enter")                # Начать
        self.wait_for("Aster установлен", timeout=60)
        return self.frame()

    def test_full_flow_with_windows(self):
        out = self.run_flow(True)
        self.assertIn("Windows", out)
        d = self.app.data
        self.assertEqual(d["plan"].mode, "free")
        self.assertEqual(d["users"], ["alice"])
        self.assertEqual(self.app.secrets["alice"], "pass1234")
        self.assertTrue(all(s == "ok" for s in self.app.workers["post"].status))

    def test_full_flow_no_windows(self):
        self.run_flow(False)
        self.assertEqual(self.app.data["plan"].mode, "wipe")

    def test_retry_after_preflight_error(self):
        """Ошибка первого шага (проверка сети) → кнопки «Выйти / Повторить»; повтор запускает шаги заново."""
        import aster_core as core
        calls = []
        orig = core.s_preflight

        def flaky(c):
            calls.append(1)
            if len(calls) == 1:
                raise core.StepError("нет доступа в интернет")
            return orig(c)
        core.s_preflight = flaky
        try:
            self.drive(True)
            self.wait_for("Добро пожаловать")
            app = self.app
            app.data.update(plan=core.plan_wipe(core.fake_disks(True)[0], "grub"), users=["alice"],
                            comp="Hyprland", qs=True, shell="Без шелла", software=[], aur="yay")
            app.secrets = {"root": "r", "alice": "a"}
            app.idx = 8
            app.screens[8].enter(app, 0.0)
            self.wait_for("Повторить")
            self.assertIn("Выйти", self.frame())
            self.key("enter")                         # по умолчанию выбрано «Повторить»
            end = time.time() + 30
            while time.time() < end and self.app.idx == 8:
                self.frame()
                time.sleep(0.05)
            self.assertGreaterEqual(len(calls), 2)
            self.assertGreater(self.app.idx, 8)
        finally:
            core.s_preflight = orig

    def test_shrink_windows_flow(self):
        """Нет свободного места: схема → чек-лист → автосжатие → подтверждение yes → план без лишних вопросов."""
        app = ai.App(types.SimpleNamespace(windows=True, free=False), "demo")
        self.t0 = time.perf_counter()
        self.app, self.cols, self.rows = app, 100, 40
        self.wait_for("Добро пожаловать")
        self.key("enter")
        self.typ("secret12"); self.key("enter"); self.typ("secret12"); self.key("enter")
        self.typ("alice"); self.key("enter")
        self.typ("pass1234"); self.key("enter"); self.typ("pass1234"); self.key("enter")
        self.key("enter")
        self.wait_for("режим разметки")
        self.key("enter")
        self.wait_for("нельзя")
        self.key("right", "enter")                # «Освободить место»
        self.wait_for("Сколько места отдать")
        before = self.frame()
        self.key("right", "right")                # +10 GB
        self.assertNotEqual(before, self.frame())
        self.key("enter")
        self.wait_for("Проверка перед сжатием")
        self.assertIn("✓", self.frame())
        self.key("enter")                         # ничего не отмечено → авто недоступно
        self.wait_for("Как освободим место")
        self.assertIn("— недоступно", self.frame())
        self.key("up", "enter")                   # попытка выбрать недоступное
        self.assertIn("Автоматическое сжатие недоступно", self.frame())
        self.key("esc", "space", "down", "space", "enter")   # назад к чек-листу, отметить оба пункта
        self.wait_for("Как освободим место")
        self.assertIn("Пробный прогон", self.frame())
        self.key("enter")
        self.wait_for("Последнее предупреждение")
        self.typ("yes"); self.key("enter")
        self.wait_for("Выберите загрузчик")
        self.key("enter")
        self.wait_for("Вот что получится")
        self.assertIn("Сначала будет сжат Windows", self.frame())
        self.key("enter")                         # без c1..c3
        self.wait_for("рабочий стол")
        self.assertIsNotNone(app.data["plan"].shrink)
        self.assertTrue(app.data["shrunk"])

    def test_shrink_manual_instructions(self):
        app = ai.App(types.SimpleNamespace(windows=True, free=False), "demo")
        self.t0 = time.perf_counter()
        self.app, self.cols, self.rows = app, 100, 40
        self.wait_for("Добро пожаловать")
        self.key("enter")
        self.typ("secret12"); self.key("enter"); self.typ("secret12"); self.key("enter")
        self.typ("alice"); self.key("enter")
        self.typ("pass1234"); self.key("enter"); self.typ("pass1234"); self.key("enter")
        self.key("enter")
        self.wait_for("режим разметки")
        self.key("enter")
        self.wait_for("нельзя")
        self.key("right", "enter")
        self.wait_for("Сколько места отдать")
        self.key("enter")
        self.wait_for("Проверка перед сжатием")
        self.key("enter")
        self.wait_for("Как освободим место")
        self.key("enter")                         # по умолчанию выделено «Сожму сам в Windows»
        self.wait_for("powercfg")
        self.assertIn("diskmgmt.msc", self.frame())

    def test_system_mode_flow(self):
        """Режим «из системы» (dry): нет этапов диска/пользователей, ставится Aster Shell, диск не трогается."""
        log = "/tmp/aster-test-ui.log"
        open(log, "w").close()
        app = ai.App(types.SimpleNamespace(windows=True, system=True), "dry")
        self.t0 = time.perf_counter()
        self.app, self.cols, self.rows = app, 100, 40
        self.wait_for("режим «из системы»")
        self.key("enter")                         # Да
        self.wait_for("Hyprland")
        self.key("enter")                         # Hyprland
        self.wait_for("теперь задайте внешний вид")
        self.key("down", "enter")                 # Aster Shell
        self.wait_for("Поиск")
        self.key("down", "space", "enter")
        self.wait_for("Какой установить")
        self.key("enter")                         # yay
        self.wait_for("Всё готово")
        self.assertNotIn("Разметка дисков", self.frame())
        self.key("right", "enter")                # Начать
        self.wait_for("Готово!", timeout=60)
        text = open(log, encoding="utf-8").read()
        self.assertEqual(self.app.cfg.shell, "Aster Shell [BETA]")
        self.assertIn("install.sh --link", text)
        self.assertIn("--needed", text)
        self.assertNotIn("-Syu", text)
        for bad in ("sgdisk", "arch-chroot", "mkfs", "pacstrap", "useradd", "grub"):
            self.assertNotIn(bad, text)

    def test_update_aster_quick_item(self):
        """Если есть обновление Aster — на приветствии третья кнопка; она сразу запускает только git pull + install.sh."""
        import aster_core as core
        log = "/tmp/aster-test-ui.log"
        open(log, "w").close()
        orig = core.aster_update_status
        core.aster_update_status = lambda: "available"
        try:
            app = ai.App(types.SimpleNamespace(windows=True, system=True), "dry")
            self.t0 = time.perf_counter()
            self.app, self.cols, self.rows = app, 100, 40
            self.wait_for("Обновить Aster")
            self.assertIn("доступно обновление", self.frame())
            self.key("left", "enter")                 # выбрать «Обновить Aster»
            self.wait_for("Aster обновлён", timeout=30)
        finally:
            core.aster_update_status = orig
        with open(log, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("pull --ff-only", text)
        self.assertIn("install.sh --link", text)
        self.assertNotIn("pacman", text)

    def test_no_update_button_when_current(self):
        import aster_core as core
        orig = core.aster_update_status
        core.aster_update_status = lambda: "current"
        try:
            app = ai.App(types.SimpleNamespace(windows=True, system=True), "dry")
            self.t0 = time.perf_counter()
            self.app, self.cols, self.rows = app, 100, 40
            self.wait_for("режим «из системы»")
            time.sleep(0.3)
            self.assertNotIn("Обновить Aster", self.frame())
        finally:
            core.aster_update_status = orig

    def test_small_terminal(self):
        self.drive(True, 80, 24)
        self.wait_for("Добро пожаловать")


if __name__ == "__main__":
    unittest.main()
