from python.drawdown_loss_stress import (
    evaluate_drawdown_stress,
)


def test_drawdown_and_loss_budget():
    result = evaluate_drawdown_stress(
        [
            1000,
            1100,
            900,
            850,
        ],
        starting_equity_usd=1000,
        max_loss_budget_usd=100,
    )

    assert result.max_drawdown_usd == 250
    assert result.loss_budget_breached is True
