# Aster shell (v0.1)

Минимальная оболочка для Hyprland на [Quickshell](https://quickshell.org). Дизайн: Fluent 2 + Material Design 3,
цвета — только matugen из обоев. Вдохновлено [serpantinum](https://github.com/ilyamiro/serpantinum) (ilyamiro, AGPL-3.0).

> **Статус: первая версия, на живом Quickshell ещё не запускалась.** Логика поиска/калькулятора покрыта тестами
> (`node tests/test_search.js`), QML написан по документации, но не проверен. Ошибки вида «файл:строка» присылай.

## Что есть
- **Док**: плавающий, полупрозрачный, с обводкой. Закреплённые приложения (точка — приложение запущено), трей в меню «^»,
  раскладка, часы. Размер, радиус, прозрачность, отступы — в `config.json`.
- **Кнопка Aster** (цветок) открывает **хаб**: слева плитки (часы, CPU/RAM, ярлыки), справа поиск, уведомления и
  мини-панель пользователя (аватар из `~/.face.icon`, Lock / Sleep / Reboot / Off; Reboot и Off просят второй клик).
- **Лаунчер** (клик по поиску, просто начать печатать в хабе или `SUPER+SPACE`):
  приложения, поиск в любой раскладке (`срщьшгь` найдёт Chromium), калькулятор (`2+2*3`, `sqrt(16)`, `50%*200`),
  команды после `>` с автодополнением (`Tab`), `Ctrl+Enter` — команда в терминале.
- **Блокировка** (`SUPER+L` или кнопка Lock): свой экран на `WlSessionLock` + PAM (сервис `login`), подход как у serpantinum.
  Esc экран не разблокирует. Аварийный выход из TTY — в `hypr/README.md`.
- **Уведомления**: Aster сам принимает их (mako/dunst выключи), тосты над доком.

## Установка
Через установщик: на установленной Arch запусти его (`curl -fsSL is.gd/asterinstall | python3`), он сам перейдёт
в режим «из системы» → Hyprland → Aster Shell. Либо вручную:

Нужно: `quickshell`. Желательно: `matugen`, `wl-clipboard`, `swww` (обои).

```
cd shell
./install.sh          # или ./install.sh --link, чтобы шелл брался прямо из репозитория
qs -c aster
```
Автозапуск, бинды и размытие (Lua-конфиг Hyprland): [hypr/README.md](hypr/README.md).
Тема из обоев: `aster-theme ~/Pictures/wall.png` (без matugen работает запасная палитра).

## Конфиг
`~/.config/aster/config.json` (перечитывается на лету). Ключи: `dock.*` (в т.ч. `dock.items`), `hub.tiles`, `commands.*` — см.
`config.default.json`. Плитки хаба: `clock`, `system`, `app:<desktop-id>`. Содержимое дока — `dock.items`: `app:<id>`, `tray`, `layout`, `clock`, `sep` (id — из `.desktop`: `firefox`, `kitty`,
`org.telegram.desktop`; если файла нет, ячейка скрывается). Старый ключ `dock.pinned` больше не используется.

## Настройки
Кнопка ⚙ в хабе или `qs -c aster ipc call aster settings`: размеры/прозрачность дока и хаба, **перетаскивание виджетов**
между «Доступно», «Док» и «Хаб» (порядок меняется перетаскиванием, × — убрать, «+ приложение» — добавить), тема из обоев, команды.

## Пока нет
Папки и погода/питомец в хабе, значки вместо подписей на кнопках питания.

## Не проверено
- Флаги matugen (`matugen image … -m dark -c …`) и синтаксис шаблона `{{colors.primary.default.hex}}` — по памяти.
- Опция `misc.allow_session_lock_restore` в `aster.lua` (не нашёл в документации) и `hl.layer_rule` (взят из сторонней Lua-документации).
- Lock целиком: PAM-сервис `login` и поведение `WlSessionLock` в Hyprland. **Тестируй в виртуалке.**
- `PopupWindow.anchor.item` / `HyprlandFocusGrab` в трее нужны свежего Quickshell.

## Лицензия
AGPL-3.0 (как у serpantinum).
