import pytest
from remote import browser, input as inp


@pytest.mark.parametrize("fn,payload", [
    (inp.mouse_move, {"dx": 501, "dy": 0}), (inp.mouse_move, {"dx": 1.5, "dy": 0}), (inp.mouse_move, {"dx": True, "dy": 0}),
    (inp.mouse_move, {}), (inp.mouse_click, {"button": 4}), (inp.mouse_click, {"count": 3}),
    (inp.mouse_scroll, {"direction": "left"}), (inp.mouse_scroll, {"direction": "up", "amount": 99}),
    (inp.key, {"key": "ctrl+alt+Delete"}), (inp.key, {}), (inp.text, {"text": ""}), (inp.text, {"text": "x" * 2001}),
    (inp.text, {"text": 5}), (inp.volume, {"direction": "11"}),
])
def test_invalid_payloads_rejected(settings, calls, fn, payload):
    with pytest.raises(ValueError):
        fn(settings, payload)
    assert calls == []


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///etc/passwd", "http://", "ftp://x.org", None, 5,
                                 "http://a.com/" + "x" * 2100, "http://a.com/\n"])
def test_bad_urls_rejected(settings, calls, url):
    with pytest.raises(ValueError):
        browser.open_url(settings, {"url": url})
    assert calls == []


def test_valid_actions_build_fixed_argument_lists(settings, calls):
    inp.key(settings, {"key": "ENTER"})
    inp.mouse_scroll(settings, {"direction": "down", "amount": 3})
    inp.volume(settings, {"direction": "up"})
    browser.open_url(settings, {"url": "https://example.com/a?b=1"})
    assert calls[0] == ["xdotool", "key", "--clearmodifiers", "Return"]
    assert calls[1] == ["xdotool", "click", "--repeat", "3", "5"]
    assert calls[2][:2] == ["wpctl", "set-volume"]
    assert calls[2][3] == "1.00"   # default max_volume 100
    assert ["xclip", "-selection", "clipboard"] in calls
    assert all(isinstance(a, str) for c in calls for a in c)


def test_volume_up_honours_max_volume(settings, calls):
    from dataclasses import replace
    inp.volume(replace(settings, max_volume=150), {"direction": "up"})
    assert calls[0][3] == "1.50"
