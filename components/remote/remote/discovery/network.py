"""Find the address(es) a phone can use right now. Independent of the control code: it only reads the network."""
from __future__ import annotations
import ipaddress
import os
import socket
import psutil

SYS_NET = "/sys/class/net"


def interface_kind(name: str, sys_net: str = SYS_NET) -> str | None:
    """'wifi', 'ethernet' or None (loopback, docker/veth/bridge/VPN). Uses sysfs, not interface names."""
    base = os.path.join(sys_net, name)
    if os.path.isdir(os.path.join(base, "wireless")):
        return "wifi"
    if os.path.exists(os.path.join(base, "device")):   # virtual interfaces have no backing device
        return "ethernet"
    return None


def local_addresses(ethernet=True, wifi=True, sys_net=SYS_NET, addrs=None, stats=None) -> list[dict]:
    """Private IPv4 addresses of up interfaces, Ethernet first. Recomputed on every call (DHCP changes, hot-plug)."""
    addrs = psutil.net_if_addrs() if addrs is None else addrs
    stats = psutil.net_if_stats() if stats is None else stats
    found, seen = [], set()
    for iface, entries in sorted(addrs.items()):
        kind = interface_kind(iface, sys_net)
        if kind is None or not (ethernet if kind == "ethernet" else wifi) or not stats.get(iface) or not stats[iface].isup:
            continue
        for a in entries:
            if a.family != socket.AF_INET:
                continue
            try:
                ip = ipaddress.ip_address(a.address)
            except ValueError:
                continue
            if ip.is_private and not (ip.is_loopback or ip.is_link_local) and a.address not in seen:
                seen.add(a.address)
                found.append({"interface": iface, "kind": kind, "ip": a.address})
    return sorted(found, key=lambda x: x["kind"] != "ethernet")


def mdns_name() -> str:
    """Avahi publishes the system hostname (system.hostname in librekiosk.yml) as <hostname>.local."""
    return socket.gethostname().split(".")[0].lower() + ".local"


def is_lan_address(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local
