from pathlib import Path
from flask import Flask, send_file, send_from_directory, jsonify

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent

TOP5 = [
    {"strategy_id":"FND-024-17","status":"VALIDATION","leaderboard_metrics":{"executed_trades":31,"win_rate_pct":61.4,"fees_paid_usd":4.82,"realized_pnl_usd":38.72,"profit_factor":1.42}},
    {"strategy_id":"FND-024-09","status":"SEALED_TESTING","leaderboard_metrics":{"executed_trades":27,"win_rate_pct":59.8,"fees_paid_usd":5.11,"realized_pnl_usd":31.44,"profit_factor":1.31}},
    {"strategy_id":"FND-024-31","status":"PROMISING","leaderboard_metrics":{"executed_trades":22,"win_rate_pct":57.2,"fees_paid_usd":3.92,"realized_pnl_usd":25.09,"profit_factor":1.26}},
    {"strategy_id":"FND-024-42","status":"QUALIFIED","leaderboard_metrics":{"executed_trades":36,"win_rate_pct":63.1,"fees_paid_usd":6.01,"realized_pnl_usd":43.81,"profit_factor":1.51}},
    {"strategy_id":"FND-024-05","status":"VALIDATION","leaderboard_metrics":{"executed_trades":19,"win_rate_pct":55.9,"fees_paid_usd":4.31,"realized_pnl_usd":19.33,"profit_factor":1.18}},
]

@app.get("/")
def index():
    return send_file(ROOT / "command_center" / "index.html")

@app.get("/command-center/assets/<path:filename>")\ndef command_center_asset(filename):\n    return send_from_directory(ROOT / "command_center" / "assets", filename)\n\n@app.get("/health")
def health():
    return jsonify({"status":"healthy","mode":"command_center_preview","simulation_only":True})

@app.get("/api/foundry/strategy-hq")
def strategy_hq():
    return jsonify({"status":"READY","research_only":True,"strategy_count":55,"evolvable_variable_count":55,
                    "lifecycle_counts":{"PROMISING":31,"VALIDATION":14,"SEALED_TESTING":8,"QUALIFIED":2},
                    "top_candidates":TOP5,"top_discoveries":[TOP5[3]],"automatic_champion_switching":False})

@app.get("/api/data")
def data():
    return jsonify({"scanner":{"status":"RUNNING","tokens_scanned":1842,"last_scan_success_at":"preview"},
                    "portfolio":{"starting_balance":3000,"virtual_balance":3064.21,"total_realized_pnl":64.21,"open_positions":3}})

@app.get("/api/execution-metrics")
def execution():
    return jsonify({"total_executions":148,"total_fees_usd":22.31,"realized_pnl_usd":64.21,"win_rate":58.7,"profit_factor":1.34})

@app.get("/api/multi-timeframe-momentum")
def momentum():
    return jsonify({"status":"READY","tracked_tokens":126,"bullish":41,"neutral":57,"bearish":28})

@app.get("/api/liquidity-quality")
def liquidity():
    return jsonify({"status":"READY","evaluated":126,"pass_count":79,"warn_count":31,"block_count":16})

@app.get("/api/market-regime-intelligence")
def regime():
    return jsonify({"status":"READY","regime":"RISK_ON","confidence":0.72})

@app.get("/api/token-risk-intelligence")
def token_risk():
    return jsonify({"status":"READY","tracked_tokens":126,"classification_counts":{"PASS":78,"WARN":32,"BLOCK":16}})

@app.get("/api/phase21-research")
def research():
    return jsonify({"status":"READY","observations":18420,"candidate_count":55,"research_cycles":24})

@app.get("/api/learning-engine")
def learning():
    return jsonify({"available":True,"evaluation_count":412,"result":"LEARNING","champion_version":"strategy_14"})

@app.get("/api/walk-forward-overfitting")
def walk_forward():
    return jsonify({"status":"READY","pass_rate":0.74,"windows":27})

@app.get("/api/experiment-database")
def experiments():
    return jsonify({"available":True,"status":"READ_ONLY","experiment_revision_count":93,"unique_test_count":61,
                    "accepted_revisions":17,"rejected_revisions":76,"safety":{"real_money_execution_allowed":False}})

@app.get("/api/historical-data")
def historical():
    return jsonify({"status":"HEALTHY","dataset_count":14,"verified_count":14,"invalid_count":0,"total_observations":28740})

@app.get("/api/emergency-stop/status")
def emergency():
    return jsonify({"active":False,"status":"READY"})

@app.get("/api/champion-status")
def champion():
    return jsonify({"available":True,"champion":{"configured":True,"champion_version":"strategy_14"},
                    "safety":{"automatic_champion_promotion_allowed":False,"real_money_execution_allowed":False}})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False)
