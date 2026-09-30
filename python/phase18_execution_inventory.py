from pathlib import Path

FILES = (
    "python/execution_simulator.py",
    "python/paper_trading.py",
    "run_bot.py",
)

def inventory() -> dict:
    result = {"simulation_only": True, "files": {}}
    for name in FILES:
        path = Path(name)
        text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        result["files"][name] = {
            "exists": path.exists(),
            "simulate_execution": "simulate_execution" in text,
            "execution_v1": "execution_v1" in text,
            "wallet_terms": any(term in text.lower() for term in ("private_key", "seed_phrase")),
        }
    return result