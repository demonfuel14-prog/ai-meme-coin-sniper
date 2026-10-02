from pathlib import Path
from dashboard import app


def rendered_dashboard():
    response = app.test_client().get("/")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_dashboard_has_six_page_navigation():
    html = rendered_dashboard()

    assert 'id="dashboardPageNav"' in html

    for target in (
        "overview",
        "trading",
        "legacy",
        "strategy",
        "champion",
        "history",
    ):
        assert f'data-page-target="{target}"' in html

    assert "Overview" in html
    assert "Live Trading" in html
    assert "Legacy Research" in html
    assert "Strategy HQ" in html
    assert "Champion &amp; Validation" in html
    assert "Learning &amp; History" in html

    assert "function initDashboardPages()" in html
    assert "function showDashboardPage(" in html


def test_dashboard_keeps_critical_existing_surfaces():
    html = rendered_dashboard()

    for marker in (
        'id="pnlChart"',
        'id="tokenTable"',
        'id="positionTable"',
        'id="closedTable"',
        'id="phase23EvolutionPanel"',
        'id="phase23Leaderboard"',
        'id="phase21ResearchPanel"',
        'id="phase4ExperimentPanel"',
        'id="phase5ChampionVersion"',
        "Learning Engine",
        "Experiment Database",
        "PROMOTE TO BOT",
    ):
        assert marker in html


def test_phase23_metrics_show_sample_context():
    html = rendered_dashboard()

    assert "Observed WR" in html
    assert "winRateDisplay" in html
    assert "No losses yet" in html
    assert "wilson_lower_95" in html

    # PF=999 remains an internal research sentinel if needed,
    # but must not be presented to the user as a real PF.
    assert (
        '!Number.isFinite(rawPf) || rawPf >= 999'
        in html
    )


def test_phase23_javascript_newlines_are_valid():
    html = rendered_dashboard()

    assert 'Champion?\\n\\n" +' in html
    assert 'Champion?\n\n" +' not in html


def test_dashboard_navigation_is_presentation_only():
    source = Path("dashboard.py").read_text(
        encoding="utf-8-sig"
    )

    assert "MULTI-PAGE DASHBOARD NAVIGATION" in source
    assert "dashboard-page-hidden" in source
    assert "dashboardPageForElement" in source



def test_phase23_promotion_requirements_and_lock_reasons():
    source = Path("dashboard.py").read_text(
        encoding="utf-8-sig"
    )

    assert 'id="phase23PromotionRequirements"' in source
    assert 'id="phase23ReqTrades"' in source

    assert "Promotion Requirements" in source
    assert "Top 5:" in source
    assert "MANUAL ONLY" in source
    assert "PASSWORD + CONFIRMATION" in source
    assert "RANKING EVIDENCE" in source

    assert (
        "const minimumTrades = Math.max("
        in source
    )

    assert (
        "const remainingTrades = Math.max("
        in source
    )

    assert (
        "row.promotion_eligible === true"
        in source
    )

    assert (
        "LOCKED ${trades}/${minimumTrades}"
        in source
    )

    assert (
        "needs ${remainingTrades} more closed research trade"
        in source
    )

    assert (
        ">${actionLabel}</button>"
        in source
    )

    assert (
        '"PROMOTE TO BOT"'
        in source
    )
