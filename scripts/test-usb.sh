#!/usr/bin/env bash
# Destructive capacity/integrity test of a USB stick before writing it. ERASES the stick.
#   scripts/test-usb.sh /dev/sdX   test that device
#   scripts/test-usb.sh            guided: plug a stick, it is detected, test it, remove it
# Uses f3probe, which detects fake/counterfeit capacity and failing sticks without hanging on them.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(uname)" = Linux ] && [ "$(id -u)" = 0 ] || { echo "needs Linux and root (make test-usb DEV=/dev/sdX)" >&2; exit 1; }
command -v f3probe >/dev/null || { echo "f3probe is missing: install it with 'sudo apt install f3'" >&2; exit 1; }

usb_disks() { lsblk -dnpo NAME,TYPE,RM,TRAN | awk '$2=="disk" && ($3==1 || $4=="usb"){print $1}'; }
describe() { lsblk -dpno NAME,SIZE,VENDOR,MODEL "$1"; }
unmount_all() { local p; for p in $(lsblk -nrpo NAME "$1" | tail -n +2); do umount "$p" 2>/dev/null || true; done; }
wait_gone() { while usb_disks | grep -qx "$1"; do sleep 1; done; }
# Guided mode: use whichever USB disk is plugged in. We do not compare against a "before" list by name:
# unplugging one stick and plugging another often reuses the same /dev/sdX, which made it look like no change.
wait_any() {
	local d
	echo "$1" >&2
	while :; do
		d=$(usb_disks | head -1 || true)
		[ -n "$d" ] && break
		sleep 1
	done
	udevadm settle; sleep 2
	echo "$d"
}

test_dev() {
	local dev=$1 a
	[ -b "$dev" ] || { echo "$dev is not a block device" >&2; return 1; }
	[ "$(lsblk -dno TYPE "$dev")" = disk ] || { echo "$dev must be a whole disk, not a partition" >&2; return 1; }
	[ "$(lsblk -dno RM,TRAN "$dev" | tr -s ' ' | grep -cE '^1 |usb')" -gt 0 ] || { echo "$dev is not a removable/USB disk: refusing" >&2; return 1; }
	lsblk -nro MOUNTPOINT "$dev" | grep -qx / && { echo "$dev holds the running system: refusing" >&2; return 1; }
	echo "Found: $(describe "$dev")"
	read -rp "ERASE $dev and test its real capacity? [Enter = yes, s = skip] " a
	[ "$a" = s ] && return 2
	unmount_all "$dev"
	echo "Testing $dev (writes and reads the whole stick; a fake/failing one can make this slow)..."
	if f3probe --destructive --time-ops "$dev"; then
		echo "OK: $dev passed the capacity/integrity test."
	else
		echo "FAIL: $dev is fake or failing. Do not use it for LibreKiosk." >&2
		return 1
	fi
}

dev=${1:-}
if [ -n "$dev" ]; then
	rc=0; test_dev "$dev" || rc=$?
	exit "$rc"
fi

n=0; ok=0
trap 'echo; echo "Finished: $ok stick(s) passed, $n tested."; exit 0' INT
echo "Every stick you plug in is ERASED (after you confirm). Remove any other USB disk first. Ctrl+C to finish."
while :; do
	dev=$(wait_any "[$n tested] Plug in the next stick to test ...")
	rc=0; test_dev "$dev" || rc=$?
	[ "$rc" -eq 0 ] && ok=$((ok + 1))
	n=$((n + 1))
	echo "Remove the stick now ..."; wait_gone "$dev"
done
