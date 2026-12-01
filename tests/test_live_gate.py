"""The live-account gate: demo is always fine; a live account needs every lock open."""
from types import SimpleNamespace

from tsys.exec.demo import LIVE_CONFIRM_PHRASE, account_ok


def S(mode="paper", live_trading=False, live_confirm=""):
    return SimpleNamespace(mode=mode, live_trading=live_trading, live_confirm=live_confirm)


OPEN = S("live", True, LIVE_CONFIRM_PHRASE)


def test_demo_always_allowed():
    assert account_ok({"demo": "1"}, S())[0]


def test_unknown_account_type_refused():
    assert not account_ok({}, OPEN)[0]
    assert not account_ok({"demo": "x"}, OPEN)[0]


def test_live_refused_by_default():
    ok, why = account_ok({"demo": "0", "live_allowed": "1"}, S())
    assert not ok and "LIVE" in why


def test_live_needs_every_python_switch():
    kv = {"demo": "0", "live_allowed": "1"}
    assert not account_ok(kv, S("live", True, ""))[0]
    assert not account_ok(kv, S("live", False, LIVE_CONFIRM_PHRASE))[0]
    assert not account_ok(kv, S("paper", True, LIVE_CONFIRM_PHRASE))[0]
    assert not account_ok(kv, S("live", True, "yes"))[0]


def test_live_needs_ea_allowlive():
    assert not account_ok({"demo": "0"}, OPEN)[0]
    assert not account_ok({"demo": "0", "live_allowed": "0"}, OPEN)[0]


def test_live_allowed_when_every_lock_open():
    assert account_ok({"demo": "0", "live_allowed": "1"}, OPEN)[0]
