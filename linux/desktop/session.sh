#!/bin/sh
set -eu
exec 3>&1 4<&0 1>&2
export HOME=/home/green USER=green LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/1000
export DISPLAY=:0 XDG_SESSION_TYPE=x11 XDG_SESSION_CLASS=user
export XAUTHORITY="$XDG_RUNTIME_DIR/.Xauthority" LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=2
export GSK_RENDERER=cairo GTK_THEME=Adwaita:dark NO_AT_BRIDGE=1
export GDK_PIXBUF_MODULE_FILE="$XDG_RUNTIME_DIR/loaders.cache"
cd "$HOME"
umask 077
mkdir -p .config .cache Desktop Documents Downloads
gdk-pixbuf-query-loaders >"$GDK_PIXBUF_MODULE_FILE"
cookie=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
[ "${#cookie}" = 32 ]
touch "$XAUTHORITY"
xauth add :0 MIT-MAGIC-COOKIE-1 "$cookie"
unset cookie
Xvfb :0 -nolisten tcp -auth "$XAUTHORITY" -noreset -screen 0 540x1170x24 -dpi 108 -extension MIT-SHM -fbdir "$XDG_RUNTIME_DIR" &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
tries=0
until xdpyinfo >/dev/null 2>&1; do
    tries=$((tries+1))
    [ "$tries" -lt 100 ] || exit 10
    sleep 0.1
done
if [ "${GREEN_DISPLAY:-phone}" = usb ]; then
    /opt/green/bridge "$XDG_RUNTIME_DIR/Xvfb_screen0" --usb <&4 >&3 &
else
    /opt/green/bridge "$XDG_RUNTIME_DIR/Xvfb_screen0" &
fi
bridge=$!
sleep 0.3
kill -0 "$bridge" || { echo "Display unavailable. Try USB mode." >&2; exit 11; }
case "$1" in
 xfce)
    export XDG_CURRENT_DESKTOP=XFCE DESKTOP_SESSION=xfce
    [ -d .config/xfce4 ] || cp -R /opt/green/xfce4 .config/
    mkdir -p .config/autostart
    for name in localsearch-3 pulseaudio org.gnome.Evolution-alarm-notify; do
        printf "[Desktop Entry]\nType=Application\nHidden=true\n" >".config/autostart/$name.desktop"
    done
    set -- xfce4-session ;;
 gnome)
    export XDG_CURRENT_DESKTOP=GNOME DESKTOP_SESSION=gnome
    set -- gnome-session --session=gnome ;;
 openbox)
    export XDG_CURRENT_DESKTOP=Openbox DESKTOP_SESSION=openbox
    set -- sh -c 'xsetroot -solid "#39184e"; tint2 & xfce4-terminal --disable-server --geometry=44x18 & exec openbox' ;;
 *) exit 12;;
esac
dbus-run-session -- "$@" 3>&- 4<&- &
desktop=$!
while kill -0 "$bridge" 2>/dev/null && kill -0 "$desktop" 2>/dev/null; do sleep 1; done
kill "$bridge" "$desktop" 2>/dev/null || true
