SUDO := $(if $(filter 0,$(shell id -u)),,sudo)
# Accept both DEV= (documented) and dev=; a command-line DEV wins if both are given.
DEV ?= $(dev)

.PHONY: help clone-image clone-usb write-usb test-usb build-iso build-iso-docker build-iso-native-debian install configure doctor update clean install-remote update-remote uninstall-remote doctor-remote test-remote install-playlist
help:
	@echo "make build-iso   build dist/librekiosk-amd64.iso inside a Debian trixie container (needs Docker)"
	@echo "make build-iso-native-debian  same, directly on a Debian 13 host (root, no Docker)"
	@echo "make write-usb DEV=/dev/sdX  write the ISO + persistence partition to a USB stick (ERASES it)"
	@echo "make test-usb [DEV=/dev/sdX]  check a stick is real/healthy before writing (ERASES it; needs f3)"
	@echo "make clone-image            save the prepared master stick as dist/librekiosk-stick.img"
	@echo "make clone-usb              clone that image onto stick after stick (guided)"
	@echo "make install     turn this Debian install into LibreKiosk (idempotent)"
	@echo "make configure   validate and apply /etc/librekiosk/librekiosk.yml"
	@echo "make doctor      check the installation"
	@echo "make update      APT upgrade + re-apply LibreKiosk"
	@echo "make install-remote|update-remote|uninstall-remote|doctor-remote  manage the Remote component alone"
	@echo "make install-playlist  install/update the Playlist component (mpv + player script)"
	@echo "make test-remote run the Remote tests (needs pytest, fastapi, httpx, psutil, qrcode, pyyaml)"
	@echo "make clean       remove build/ and dist/"

# Default: build in Debian, so it works from Ubuntu, macOS or any host with Docker.
build-iso:
	docker run --rm --privileged -v "$(CURDIR)":/src -w /src debian:trixie bash -c \
	  'apt-get update && apt-get install -y live-build make xorriso && make build-iso-native-debian'
build-iso-docker: build-iso
# Direct build: faster, no Docker, but only on a Debian 13 host with live-build.
build-iso-native-debian:
	$(SUDO) scripts/build-iso.sh
write-usb:
	$(SUDO) scripts/write-usb.sh "$(DEV)"
test-usb:
	$(SUDO) scripts/test-usb.sh "$(DEV)"
clone-image:
	$(SUDO) scripts/clone-usb.sh image
clone-usb:
	$(SUDO) scripts/clone-usb.sh write
install:
	$(SUDO) installer/install.sh
configure:
	$(SUDO) installer/configure.sh
doctor:
	installer/doctor.sh
update:
	$(SUDO) scripts/update.sh
install-playlist:
	$(SUDO) scripts/components/install-playlist.sh
install-remote update-remote:
	$(SUDO) scripts/components/install-remote.sh
uninstall-remote:
	$(SUDO) scripts/components/uninstall-remote.sh
doctor-remote:
	scripts/components/doctor-remote.sh
test-remote:
	python3 -m pytest tests/remote -q
clean:
	$(SUDO) rm -rf build dist
