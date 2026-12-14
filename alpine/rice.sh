#!/bin/sh
# Retro look for bspwm on Alpine. Run as your normal user: sh rice.sh
# Wallpaper (optional): put your picture at ~/pictures/wallpaper.jpg
set -eu

[ "$(id -u)" != 0 ] || { echo "ERROR: run as a normal user" >&2; exit 1; }
RC=$HOME/.config/bspwm/bspwmrc
KEYS=$HOME/.config/sxhkd/sxhkdrc
[ -f "$RC" ] && [ -f "$KEYS" ] || { echo "ERROR: run 'sh alpine.sh -c' first" >&2; exit 1; }

doas apk add librewolf tint2 rofi feh pcmanfm xrdb \
    adwaita-icon-theme font-dejavu font-terminus

backup() {
    if [ -f "$1" ] && [ ! -f "$1.bak" ]; then cp "$1" "$1.bak"; fi
}
mkdir -p "$HOME/pictures" "$HOME/.config/tint2" "$HOME/.config/rofi" "$HOME/.config/gtk-3.0"
for f in "$RC" "$KEYS" "$HOME/.Xresources" "$HOME/.config/tint2/tint2rc" \
    "$HOME/.config/rofi/config.rasi" "$HOME/.config/gtk-3.0/gtk.css"; do
    backup "$f"
done

# terminal: font size is pixelsize
cat > "$HOME/.Xresources" <<'EOF'
XTerm*faceName: Terminus:pixelsize=22
XTerm*background: #efe6bf
XTerm*foreground: #3b3320
XTerm*cursorColor: #6b5f2e
XTerm*internalBorder: 6
XTerm*scrollBar: false
XTerm*saveLines: 5000
EOF

cat > "$HOME/.config/tint2/tint2rc" <<'EOF'
rounded = 0
border_width = 2
background_color = #d8cfa8 100
border_color = #8a7f55 100

rounded = 0
border_width = 1
background_color = #efe6bf 100
border_color = #6b5f2e 100

panel_items = LTC
panel_size = 100% 34
panel_position = bottom center horizontal
panel_background_id = 1
panel_padding = 4 2 4
strut_policy = follow_size

launcher_padding = 2 2 4
launcher_icon_size = 24
launcher_icon_theme = Adwaita
launcher_item_app = /usr/share/applications/librewolf.desktop
launcher_item_app = /usr/share/applications/pcmanfm.desktop
launcher_item_app = /usr/share/applications/xterm.desktop

taskbar_mode = multi_desktop
taskbar_name = 1
taskbar_name_font = DejaVu Sans Bold 10
taskbar_name_font_color = #3b3320 100
taskbar_name_active_font_color = #3b3320 100

task_maximum_size = 180 30
task_font = DejaVu Sans 10
task_font_color = #3b3320 100
task_background_id = 0
task_active_background_id = 2

time1_format = %H:%M
time1_font = DejaVu Sans Bold 11
clock_font_color = #3b3320 100
clock_padding = 8 0
EOF

cat > "$HOME/.config/rofi/config.rasi" <<'EOF'
configuration {
    show-icons: true;
    font: "DejaVu Sans 13";
}
@theme "~/.config/rofi/retro.rasi"
EOF

cat > "$HOME/.config/rofi/retro.rasi" <<'EOF'
* { background-color: #d8cfa8; text-color: #3b3320; border-radius: 0; }
window { width: 30%; border: 2px; border-color: #8a7f55; }
inputbar { padding: 8px; spacing: 8px; background-color: #efe6bf; children: [ prompt, entry ]; }
prompt, entry { background-color: inherit; }
listview { lines: 10; padding: 4px; }
element { padding: 4px; spacing: 8px; }
element selected.normal, element selected.active, element selected.urgent {
    background-color: #6b5f2e; text-color: #efe6bf;
}
element-icon, element-text { background-color: inherit; text-color: inherit; }
element-icon { size: 22px; }
EOF

cat > "$HOME/.config/gtk-3.0/gtk.css" <<'EOF'
* { border-radius: 0; box-shadow: none; }
window, .background, headerbar, toolbar, menubar, menu { background: #d8cfa8; color: #3b3320; }
.view, entry { background-color: #efe6bf; color: #3b3320; }
.view:selected, menuitem:hover { background-color: #6b5f2e; color: #efe6bf; }
EOF

sed -i '/^# retro$/,$d' "$RC"
cat >> "$RC" <<'EOF'

# retro
xrdb -merge "$HOME/.Xresources"
bspc config window_gap 0
bspc config normal_border_color "#b5aa7c"
bspc config focused_border_color "#6b5f2e"
if [ -f "$HOME/pictures/wallpaper.jpg" ]; then
    feh --bg-fill "$HOME/pictures/wallpaper.jpg"
else
    xsetroot -solid "#8a8160"
fi
pgrep -x tint2 >/dev/null || tint2 &
EOF

# keys: super+q terminal, super+c close
sed -i '/^super + q$/{
N
s/^super + q\(\n *bspc node -c\)$/super + c\1/
}' "$KEYS"
sed -i 's/^super + Return$/super + q/' "$KEYS"
sed -i 's/dmenu_run/rofi -show drun/; s/firefox-esr/librewolf/' "$KEYS"
if ! grep -q 'librewolf' "$KEYS"; then
    printf 'super + b\n    librewolf\n' >> "$KEYS"
fi
if ! grep -q 'pcmanfm' "$KEYS"; then
    printf 'super + e\n    pcmanfm\n' >> "$KEYS"
fi

echo "Done. Press Super+Shift+E, then run: startx"
