# Aster в Hyprland

1. `exec-once = qs -c aster` — автозапуск.
2. Бинды (`SUPER+SPACE` — лаунчер, `SUPER+A` — хаб):
   `qs -c aster ipc call aster launcher` / `... hub`.
3. Размытие: layer rule для namespace `aster-dock`, `aster-hub`, `aster-toasts` (blur + ignore_alpha ~0.3,
   иначе заблюрится весь прозрачный оверлей).

Готовый вариант для `hyprland.conf` лежит в `aster.conf`. Если у тебя конфиг на Lua (Hyprland 0.5x+),
синтаксис другой — напиши, какой у тебя формат, и я подгоню файл.

Mako/dunst нужно отключить: Aster сам принимает уведомления.
