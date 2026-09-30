from pathlib import Path
from python.phase20_safety_review import final_safety_review, phase20_contract


def test_phase20_release_is_final_paper_only_boundary():
    run_bot = Path("run_bot.py").read_text(encoding="utf-8-sig")
    docs = Path("PHASE20_PRE_WALLET_SAFETY_REVIEW.md").read_text(encoding="utf-8-sig")
    contract = phase20_contract()
    report = final_safety_review(run_bot)
    assert report.ready is True and report.checks_failed == 0
    assert '@app.get("/phase20/safety")' in run_bot
    assert '@app.get("/phase19/acceptance")' in run_bot
    assert contract["simulation_only"] is True
    assert contract["wallet_integration_allowed"] is False
    assert contract["transaction_signing_allowed"] is False
    assert contract["funding_allowed"] is False
    assert contract["exchange_credentials_allowed"] is False
    assert contract["live_order_submission_allowed"] is False
    assert contract["real_money_execution_allowed"] is False
    assert contract["automatic_champion_promotion_allowed"] is False
    assert contract["production_state_mutation_allowed"] is False
    assert contract["live_transition_authorized"] is False
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in run_bot
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in run_bot
    assert "It does not authorize a live transition" in docs
    assert "No production paper history is reset" in docs