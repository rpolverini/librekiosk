import socket
from collections import namedtuple
import pytest
from remote.discovery import network
from remote.discovery.qr import qr_matrix

A = namedtuple("A", "family address")
S = namedtuple("S", "isup")


@pytest.fixture
def sysfs(tmp_path):
    for name, kind in {"enp1s0": "device", "wlp2s0": "wireless", "docker0": None, "lo": None, "veth1": None, "eth9": "device"}.items():
        d = tmp_path / name
        d.mkdir()
        if kind:
            (d / kind).mkdir()
    return str(tmp_path)


def test_interface_kind(sysfs):
    k = lambda n: network.interface_kind(n, sysfs)
    assert (k("enp1s0"), k("wlp2s0"), k("docker0"), k("lo"), k("eth9")) == ("ethernet", "wifi", None, None, "ethernet")


def addrs():
    ip = lambda a: [A(socket.AF_INET, a), A(socket.AF_INET6, "fe80::1")]
    return {"enp1s0": ip("192.168.1.10"), "wlp2s0": ip("10.0.0.5"), "docker0": ip("172.17.0.1"),
            "lo": ip("127.0.0.1"), "eth9": ip("169.254.3.3")}


def test_lists_private_physical_addresses_ethernet_first(sysfs):
    stats = {n: S(True) for n in addrs()}
    got = network.local_addresses(sys_net=sysfs, addrs=addrs(), stats=stats)
    assert [(g["interface"], g["ip"]) for g in got] == [("enp1s0", "192.168.1.10"), ("wlp2s0", "10.0.0.5")]


def test_down_interface_and_type_filters(sysfs):
    stats = {n: S(n != "enp1s0") for n in addrs()}
    assert [g["kind"] for g in network.local_addresses(sys_net=sysfs, addrs=addrs(), stats=stats)] == ["wifi"]
    stats = {n: S(True) for n in addrs()}
    assert [g["kind"] for g in network.local_addresses(wifi=False, sys_net=sysfs, addrs=addrs(), stats=stats)] == ["ethernet"]


def test_ip_change_is_picked_up(sysfs):
    stats = {n: S(True) for n in addrs()}
    a = addrs()
    first = network.local_addresses(sys_net=sysfs, addrs=a, stats=stats)
    a["wlp2s0"] = [A(socket.AF_INET, "192.168.50.9")]
    assert network.local_addresses(sys_net=sysfs, addrs=a, stats=stats) != first


def test_lan_address_check():
    assert network.is_lan_address("192.168.0.4") and network.is_lan_address("127.0.0.1") and network.is_lan_address("::1")
    assert not network.is_lan_address("8.8.8.8") and not network.is_lan_address("testclient")


def test_mdns_name(monkeypatch):
    monkeypatch.setattr(socket, "gethostname", lambda: "LibreKiosk-A1.lan")
    assert network.mdns_name() == "librekiosk-a1.local"


def test_qr_matrix_is_square_and_has_modules():
    m = qr_matrix("http://192.168.1.10:8080/?pair=abc")
    assert len(m) == len(m[0]) >= 21 and any(any(r) for r in m)
