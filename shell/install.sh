#!/usr/bin/env bash
# Установка Aster shell: ./install.sh [--link]
#   --link  симлинк вместо копии (удобно при разработке: git pull и сразу обновилось)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
qs_dir="$HOME/.config/quickshell/aster"
cfg_dir="$HOME/.config/aster"

for c in quickshell; do command -v "$c" >/dev/null || { echo "нет $c: sudo pacman -S quickshell"; exit 1; }; done
for c in hyprlock matugen wl-copy hyprctl; do
  command -v "$c" >/dev/null || echo "советую поставить: $c (lock / тема / копирование результата калькулятора / раскладка)"
done

mkdir -p "$HOME/.config/quickshell" "$cfg_dir/matugen" "$HOME/.cache/aster"
rm -rf "$qs_dir"
if [[ "${1:-}" == "--link" ]]; then ln -s "$here" "$qs_dir"; else cp -r "$here" "$qs_dir"; fi

[[ -f "$cfg_dir/config.json" ]] || cp "$here/config.default.json" "$cfg_dir/config.json"
cp "$here/matugen/config.toml" "$here/matugen/colors.template.json" "$cfg_dir/matugen/"
install -Dm755 "$here/bin/aster-theme" "$HOME/.local/bin/aster-theme"

echo "Готово. Запуск:  qs -c aster"
echo "Автозапуск и бинды Hyprland: см. $here/hypr/README.md"
echo "Тема из обоев:   aster-theme ~/Pictures/wall.png"
