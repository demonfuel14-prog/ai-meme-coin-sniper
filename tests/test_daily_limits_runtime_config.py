import json
from datetime import datetime

import pytest

from python import daily_limits


def configure_paths(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(
        daily_limits,
        "STATE_FILE",
        tmp_path
        / "daily_limit_state.json",
    )

    monkeypatch.setattr(
        daily_limits,
        "CONFIG_FILE",
        tmp_path
        / "daily_limit_config.json",
    )


def test_defaults_remain_compatible(
    monkeypatch,
    tmp_path,
):
    configure_paths(
        monkeypatch,
        tmp_path,
    )

    limits = (
        daily_limits.get_daily_limits()
    )

    assert limits["take_profit"] > 0
    assert limits["stop_loss"] < 0


def test_runtime_limits_persist(
    monkeypatch,
    tmp_path,
):
    configure_paths(
        monkeypatch,
        tmp_path,
    )

    saved = (
        daily_limits.update_daily_limits(
            take_profit=325.0,
            stop_loss=-85.0,
        )
    )

    assert saved == {
        "take_profit": 325.0,
        "stop_loss": -85.0,
    }

    assert (
        daily_limits.get_daily_limits()
        == saved
    )

    payload = json.loads(
        daily_limits.CONFIG_FILE.read_text(
            encoding="utf-8"
        )
    )

    assert (
        payload["take_profit"]
        == 325.0
    )

    assert (
        payload["stop_loss"]
        == -85.0
    )


def test_daily_limit_check_uses_runtime_values(
    monkeypatch,
    tmp_path,
):
    configure_paths(
        monkeypatch,
        tmp_path,
    )

    daily_limits.update_daily_limits(
        take_profit=50.0,
        stop_loss=-40.0,
    )

    now = datetime.now(
        daily_limits.TRADING_TIMEZONE
    ).isoformat()

    assert (
        daily_limits.check_daily_limit([
            {
                "closed_at": now,
                "realized_pnl_usd": 55.0,
            }
        ])
        == "take_profit"
    )

    assert (
        daily_limits.check_daily_limit([
            {
                "closed_at": now,
                "realized_pnl_usd": -45.0,
            }
        ])
        == "stop_loss"
    )

    assert (
        daily_limits.check_daily_limit([
            {
                "closed_at": now,
                "realized_pnl_usd": 10.0,
            }
        ])
        is None
    )


@pytest.mark.parametrize(
    "take_profit,stop_loss",
    [
        (0, -50),
        (-1, -50),
        (100, 0),
        (100, 50),
        ("bad", -50),
        (100, "bad"),
    ],
)
def test_invalid_runtime_limits_rejected(
    monkeypatch,
    tmp_path,
    take_profit,
    stop_loss,
):
    configure_paths(
        monkeypatch,
        tmp_path,
    )

    with pytest.raises(ValueError):
        daily_limits.update_daily_limits(
            take_profit=take_profit,
            stop_loss=stop_loss,
        )


def test_notification_state_stays_separate_from_config(
    monkeypatch,
    tmp_path,
):
    configure_paths(
        monkeypatch,
        tmp_path,
    )

    daily_limits.update_daily_limits(
        take_profit=250.0,
        stop_loss=-75.0,
    )

    monkeypatch.setattr(
        daily_limits,
        "send_daily_limit_alert",
        lambda limit_type, daily_pnl: True,
    )

    assert (
        daily_limits.notify_daily_limit_once(
            "stop_loss",
            -80.0,
        )
        is True
    )

    state = json.loads(
        daily_limits.STATE_FILE.read_text(
            encoding="utf-8"
        )
    )

    assert (
        state["limit_type"]
        == "stop_loss"
    )

    assert (
        state["limit_value"]
        == -75.0
    )

    assert (
        daily_limits.get_daily_limits()
        == {
            "take_profit": 250.0,
            "stop_loss": -75.0,
        }
    )
