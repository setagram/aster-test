# Aster в Hyprland (Lua-конфиг)

1. Скопируй `aster.lua` в `~/.config/hypr/` и добавь в `hyprland.lua`: `require("aster")`
   (если твой `hyprland.lua` лежит в другом месте, положи файл рядом).
2. Что даёт: автозапуск `qs -c aster`, `SUPER+SPACE` лаунчер, `SUPER+A` хаб, `SUPER+L` блокировка,
   размытие для `aster-dock`, `aster-hub`, `aster-toasts`.
3. Mako/dunst выключи: Aster сам принимает уведомления.

## Если застрял на экране блокировки
Пока `lock.testMode` включён в `~/.config/aster/config.json`, экран сам разблокируется через 20 секунд.
Если Aster упал во время блокировки (красный экран Hyprland): `Ctrl+Alt+F3`, войди и выполни

    hyprctl --instance 0 'keyword misc:allow_session_lock_restore 1'
    hyprctl --instance 0 dispatch exec 'qs -c aster'

Пароль проверяет PAM-сервис `login`. Esc экран не разблокирует — только очищает поле.
