from pathlib import Path
from flask import Flask, send_file, send_from_directory, jsonify

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent

TOP5 = [
    {"strategy_id":"FND-024-17","version":"v1.28","status":"QUALIFIED","score":92.4,"leaderboard_metrics":{"executed_trades":68,"wins":56,"losses":12,"win_rate_pct":82.1,"fees_paid_usd":124.33,"realized_pnl_usd":2421.76,"profit_factor":3.14,"avg_trade_usd":50.32,"max_drawdown_pct":-6.2}},
    {"strategy_id":"FND-024-09","version":"v1.31","status":"VALIDATION","score":88.7,"leaderboard_metrics":{"executed_trades":54,"wins":43,"losses":11,"win_rate_pct":79.6,"fees_paid_usd":112.18,"realized_pnl_usd":2184.33,"profit_factor":2.81,"avg_trade_usd":40.43,"max_drawdown_pct":-7.1}},
    {"strategy_id":"FND-024-31","version":"v1.27","status":"PROMISING","score":84.9,"leaderboard_metrics":{"executed_trades":37,"wins":28,"losses":9,"win_rate_pct":76.9,"fees_paid_usd":88.65,"realized_pnl_usd":1027.65,"profit_factor":2.43,"avg_trade_usd":27.77,"max_drawdown_pct":-8.9}},
    {"strategy_id":"FND-024-42","version":"v1.30","status":"SEALED_TESTING","score":81.3,"leaderboard_metrics":{"executed_trades":29,"wins":22,"losses":7,"win_rate_pct":74.2,"fees_paid_usd":72.14,"realized_pnl_usd":642.19,"profit_factor":2.08,"avg_trade_usd":22.14,"max_drawdown_pct":-10.3}},
    {"strategy_id":"FND-024-05","version":"v1.26","status":"TESTING","score":78.6,"leaderboard_metrics":{"executed_trades":25,"wins":18,"losses":7,"win_rate_pct":71.8,"fees_paid_usd":65.91,"realized_pnl_usd":518.47,"profit_factor":1.92,"avg_trade_usd":20.74,"max_drawdown_pct":-11.6}},
]

@app.get("/")
def index():
    return send_file(ROOT / "command_center" / "index.html")

@app.get("/command-center/assets/<path:filename>")
def command_center_asset(filename):
    return send_from_directory(ROOT / "command_center" / "assets", filename)

@app.get("/health")
def health():
    return jsonify({"status":"healthy","mode":"command_center_preview","simulation_only":True})

@app.get("/api/foundry/strategy-hq")
def strategy_hq():
    return jsonify({
        "status":"READY",
        "research_only":True,
        "current_phase":24,
        "strategy_count":55,
        "evolvable_variable_count":55,
        "total_candidates_tested":1247,
        "new_candidates_24h":37,
        "last_new_candidate":"LIVE",
        "lifecycle_counts":{"TESTING":50,"PROMISING":12,"VALIDATION":3,"SEALED_TESTING":1,"QUALIFIED":2},
        "top_candidates":TOP5,
        "top_discoveries":[TOP5[0]],
        "automatic_champion_switching":False,
    })

@app.get("/api/data")
def data():
    return jsonify({
        "scanner":{"status":"RUNNING","tokens_scanned":1842,"last_scan_success_at":"preview"},
        "portfolio":{"starting_balance":3000.00,"virtual_balance":3064.21,"total_realized_pnl":64.21,"unrealized_pnl_usd":16.24,"open_positions":3},
    })

@app.get("/api/execution-metrics")
def execution():
    return jsonify({
        "total_executions":148,
        "total_fees_usd":22.31,
        "realized_pnl_usd":64.21,
        "win_rate":58.7,
        "profit_factor":1.34,
    })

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
    return jsonify({
        "available":True,
        "status":"READ_ONLY",
        "experiment_revision_count":93,
        "unique_test_count":61,
        "accepted_revisions":17,
        "rejected_revisions":76,
        "safety":{"real_money_execution_allowed":False},
    })

@app.get("/api/historical-data")
def historical():
    return jsonify({"status":"HEALTHY","dataset_count":14,"verified_count":14,"invalid_count":0,"total_observations":28740})

@app.get("/api/emergency-stop/status")
def emergency():
    return jsonify({"active":False,"status":"READY"})

@app.get("/api/champion-status")
def champion():
    return jsonify({
        "available":True,
        "champion":{"configured":True,"champion_version":"strategy_14","version":"v1.24"},
        "safety":{"automatic_champion_promotion_allowed":False,"real_money_execution_allowed":False},
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False)
