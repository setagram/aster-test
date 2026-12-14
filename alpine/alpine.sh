#!/bin/sh
# Alpine dualboot installer (UEFI).
#   sh alpine.sh -i /dev/ESP /dev/ROOT   live system, after setup-alpine
#   sh alpine.sh -d USERNAME             installed system, as root
#   sh alpine.sh -c                      as your normal user
set -eu

die() { echo "ERROR: $*" >&2; exit 1; }
usage() {
    echo "usage: sh alpine.sh -i /dev/ESP /dev/ROOT | -d USERNAME | -c" >&2
    exit 1
}
SELF=$(readlink -f "$0")

install_system() {
[ "$(id -u)" = 0 ] || die "run as root"
[ $# = 2 ] || usage
[ -d /sys/firmware/efi ] || die "not booted in UEFI mode"
ESP=$1
ROOT=$2

[ "$ESP" != "$ROOT" ] || die "ESP and ROOT are the same"
for p in "$ESP" "$ROOT"; do
    [ -b "$p" ] || die "$p is not a block device"
    [ -f "/sys/class/block/${p##*/}/partition" ] || die "$p is not a partition"
    if grep -q "^$p " /proc/mounts /proc/swaps; then die "$p is in use"; fi
done
if grep -q " /mnt " /proc/mounts; then die "/mnt is busy, umount it first"; fi

setup-apkrepos -c -1
apk update
apk add blkid lsblk e2fsprogs dosfstools efibootmgr

[ "$(blkid -s TYPE -o value "$ESP")" = vfat ] || die "$ESP is not FAT32, wrong ESP?"

echo
lsblk -o NAME,SIZE,FSTYPE,LABEL
echo
echo "ESP  (kept):      $ESP"
echo "ROOT (FORMATTED): $ROOT  $(blkid "$ROOT" || true)"
echo "Everything on $ROOT will be erased."
printf 'Type %s to continue: ' "$ROOT"
read -r answer
[ "$answer" = "$ROOT" ] || die "aborted"

mkfs.ext4 -F "$ROOT"
modprobe ext4
mount "$ROOT" /mnt
mkdir -p /mnt/boot/efi /mnt/root
mount "$ESP" /mnt/boot/efi

# backup of the existing ESP
if [ -d /mnt/boot/efi/EFI ]; then
    cp -r /mnt/boot/efi/EFI /mnt/root/esp-backup
fi

BOOTLOADER=grub USE_EFI=1 setup-disk -m sys /mnt

# keep the previous fallback loader (other OS may rely on it)
if [ -f /mnt/root/esp-backup/BOOT/BOOTX64.EFI ]; then
    cp /mnt/root/esp-backup/BOOT/BOOTX64.EFI /mnt/boot/efi/EFI/BOOT/BOOTX64.EFI
    echo "Restored previous EFI/BOOT/BOOTX64.EFI"
fi

[ -f /mnt/boot/efi/EFI/alpine/grubx64.efi ] || die "grubx64.efi not found on ESP"

# NVRAM entry, existing boot order stays first
grep -q " /sys/firmware/efi/efivars " /proc/mounts ||
    mount -t efivarfs efivarfs /sys/firmware/efi/efivars
name=${ESP##*/}
partnum=$(cat "/sys/class/block/$name/partition")
disk=$(basename "$(readlink -f "/sys/class/block/$name/..")")

if efibootmgr | grep -Eq '^Boot[0-9A-Fa-f]{4}\*? Alpine'; then
    echo "An 'Alpine' boot entry already exists, check it: efibootmgr -v"
else
    old=$(efibootmgr | sed -n 's/^BootOrder: //p')
    efibootmgr --create --disk "/dev/$disk" --part "$partnum" \
        --label Alpine --loader '\EFI\alpine\grubx64.efi' >/dev/null
    # some firmwares list entries in BootOrder that do not exist: drop them
    have=$(efibootmgr | sed -n 's/^Boot\([0-9A-Fa-f]\{4\}\).*/\1/p')
    new=$(efibootmgr | sed -n 's/^Boot\([0-9A-Fa-f]\{4\}\)\*\{0,1\} Alpine.*/\1/p' | head -n 1)
    order=
    for n in $(echo "$old" | tr ',' ' '); do
        if echo "$have" | grep -qx "$n"; then order="$order$n,"; fi
    done
    efibootmgr -o "$order$new" >/dev/null ||
        echo "WARNING: boot order not changed, check: efibootmgr"
fi

cp "$SELF" /mnt/root/alpine.sh

echo
echo "Done. Reboot, pick 'Alpine' in the firmware boot menu,"
echo "log in as root and run: sh /root/alpine.sh -d USERNAME"
}

install_desktop() {
[ "$(id -u)" = 0 ] || die "run as root"
[ $# = 1 ] || usage
U=$1
[ "$U" != root ] || die "use a normal user, not root"
if grep -Eq '^[^ ]+ / (tmpfs|overlay) ' /proc/mounts; then
    die "this is the live system, reboot into installed Alpine first"
fi

ping -c 1 -W 5 alpinelinux.org >/dev/null 2>&1 ||
    die "no network, see: rc-service wpa_supplicant start; rc-service networking restart"

setup-apkrepos -c -1
apk update
apk upgrade
setup-xorg-base
apk add bspwm sxhkd xterm dmenu xsetroot setxkbmap font-terminus \
    dbus dbus-x11 elogind polkit-elogind

rc-update add dbus
rc-update add elogind

id "$U" >/dev/null 2>&1 || adduser "$U"
home=$(awk -F: -v u="$U" '$1 == u { print $6 }' /etc/passwd)
group=$(id -gn "$U")
if [ ! -d "$home" ]; then
    mkdir -p "$home"
    chown "$U:$group" "$home"
fi
adduser "$U" video
adduser "$U" input

cp "$SELF" "$home/alpine.sh"
chown "$U:$group" "$home/alpine.sh"

echo
echo "Done. Reboot, log in as $U and run: sh ~/alpine.sh -c"
}

write_config() {
[ "$(id -u)" != 0 ] || die "run as a normal user"
[ $# = 0 ] || usage

backup() {
    if [ -f "$1" ] && [ ! -f "$1.bak" ]; then cp "$1" "$1.bak"; fi
}

mkdir -p "$HOME/.config/bspwm" "$HOME/.config/sxhkd"
backup "$HOME/.config/bspwm/bspwmrc"
backup "$HOME/.config/sxhkd/sxhkdrc"
backup "$HOME/.xinitrc"

cat > "$HOME/.config/bspwm/bspwmrc" <<'EOF'
#!/bin/sh
pgrep -x sxhkd >/dev/null || sxhkd &
bspc monitor -d 1 2 3 4 5
bspc config border_width 2
bspc config window_gap 4
bspc config focused_border_color "#000080"
xsetroot -solid "#008080"
setxkbmap -layout us,ru -option grp:win_space_toggle
EOF
chmod +x "$HOME/.config/bspwm/bspwmrc"

cat > "$HOME/.config/sxhkd/sxhkdrc" <<'EOF'
super + Return
    xterm
super + d
    dmenu_run
super + q
    bspc node -c
super + {_,shift + }{h,j,k,l}
    bspc node -{f,s} {west,south,north,east}
super + {_,shift + }{1-5}
    bspc {desktop -f,node -d} '^{1-5}'
super + f
    bspc node -t '~fullscreen'
super + t
    bspc node -t '~floating'
super + shift + r
    bspc wm -r
super + shift + e
    bspc quit
EOF

echo 'exec dbus-launch --exit-with-session bspwm' > "$HOME/.xinitrc"

echo "Done. Start the desktop with: startx"
}

[ $# -ge 1 ] || usage
flag=$1
shift
case $flag in
    -i) install_system "$@" ;;
    -d) install_desktop "$@" ;;
    -c) write_config "$@" ;;
    *) usage ;;
esac
