from pathlib import Path

FILES = (
    "python/production_runtime_hardening.py",
    "python/phase16_monitoring.py",
    "python/phase17_security.py",
    "python/phase18_execution_interface.py",
    "python/paper_trading.py",
    "python/execution_simulator.py",
    "run_bot.py",
)


def inventory() -> dict:
    result = {"simulation_only": True, "files": {}}
    for name in FILES:
        path = Path(name)
        text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        result["files"][name] = {
            "exists": path.exists(),
            "phase15_health": '/phase15/health' in text,
            "phase16_monitoring": '/phase16/monitoring' in text,
            "phase17_security": '/phase17/security' in text,
            "phase18_execution": '/phase18/execution' in text,
            "real_execution_true": 'real_money_execution_allowed\": True' in text,
        }
    return result