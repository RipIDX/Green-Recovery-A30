#!/bin/sh
set -eu
umask 022
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
mkdir -p /run/xkb /run/dbus /run/user/1000 /home/green /tmp/.X11-unix /tmp/.ICE-unix
chmod 1777 /run/xkb /tmp/.X11-unix /tmp/.ICE-unix
chmod 700 /run/user/1000 /home/green
chown 1000:1000 /run/user/1000 /home/green
dbus-uuidgen >/run/machine-id
dbus-daemon --system --fork --nopidfile
# No network login or display manager. Run the entire session as a local user.
exec /bin/busybox su -s /bin/sh -c "exec /bin/sh /opt/green/session.sh $1" green
