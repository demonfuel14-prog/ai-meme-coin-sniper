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
        "last_new_candidate":"12:43:28",
        "lifecycle_counts":{"TESTING":50,"PROMISING":12,"VALIDATION":3,"SEALED_TESTING":1,"QUALIFIED":2},
        "top_candidates":TOP5,
        "top_discoveries":[TOP5[0]],
        "automatic_champion_switching":False,
    })

@app.get("/api/data")
def data():
    return jsonify({
        "scanner":{"status":"RUNNING","tokens_scanned":1842,"last_scan_success_at":"preview"},
        "portfolio":{
            "starting_balance":3000.00,
            "virtual_balance":3064.21,
            "total_realized_pnl":64.21,
            "unrealized_pnl_usd":16.24,
            "open_positions":[
                {"name":"Frog","symbol":"$FROG","invested_usd":124.00,"current_value_usd":159.22,"entry_price":0.0042,"current_price":0.00539,"pnl_usd":35.22,"pnl_pct":28.4,"multiple":1.28},
                {"name":"Meow","symbol":"$MEOW","invested_usd":52.00,"current_value_usd":48.78,"entry_price":0.0018,"current_price":0.00169,"pnl_usd":-3.22,"pnl_pct":-6.2,"multiple":0.94},
            ],
            "closed_trades":[
                {"symbol":"$PEPE2","exit_time":"2026-10-06T14:12:00-05:00","realized_pnl_usd":18.63},
                {"symbol":"$BORK","exit_time":"2026-10-06T13:58:00-05:00","realized_pnl_usd":-4.21},
                {"symbol":"$TURBO","exit_time":"2026-10-05T18:20:00-05:00","realized_pnl_usd":22.48},
                {"symbol":"$WOJAK","exit_time":"2026-10-05T16:08:00-05:00","realized_pnl_usd":27.31},
            ],
        },
        "market":{"top_opportunities":[
            {"symbol":"$MEOW","score":87.1,"risk":"HIGH"},
            {"symbol":"$PEPE2","score":81.3,"risk":"MED"},
            {"symbol":"$TURBO","score":78.6,"risk":"MED"},
            {"symbol":"$WOJAK","score":76.2,"risk":"MED"},
        ]},
        "recent_activity":[
            {"time":"14:32","action":"ENTERED $FROG","detail":"Position: $124.00"},
            {"time":"14:28","action":"PARTIAL EXIT","realized_pnl_usd":31.24},
            {"time":"14:21","action":"ENTERED $MEOW","detail":"Position: $52.00"},
            {"time":"14:12","action":"CLOSED $PEPE2","realized_pnl_usd":18.63},
            {"time":"13:58","action":"STOP LOSS $BORK","realized_pnl_usd":-4.21},
        ],
        "risk":{"current_exposure_pct":12.4,"max_exposure_pct":25.0,"daily_drawdown_pct":-2.1,"max_drawdown_pct":-8.6},
    })

@app.get("/api/execution-metrics")
def execution():
    return jsonify({
        "total_executions":148,
        "today_trades":6,
        "total_fees_usd":22.31,
        "realized_pnl_usd":64.21,
        "win_rate":58.7,
        "profit_factor":1.34,
        "best_trade_usd":48.23,
        "worst_trade_usd":-12.42,
        "max_drawdown_pct":-8.6,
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
    return jsonify({
        "status":"READY",
        "observations":18420,
        "candidate_count":55,
        "research_cycles":24,
        "experiments":{
            "entry_timing":47,
            "stop_loss_methods":29,
            "take_profit_strategy":31,
            "volume_filters":18,
            "liquidity_checks":26,
        },
        "recent_mutations":[
            {"version":"v1.24","change":"Improved entry filter","result":"+12.4% win-rate lift","outcome":"ACCEPTED"},
            {"version":"v1.23","change":"Tighter stop loss","result":"-8.6% drawdown","outcome":"ACCEPTED"},
            {"version":"v1.22","change":"Volume confirmation","result":"+15.2% PF lift","outcome":"ACCEPTED"},
            {"version":"v1.21","change":"Entry threshold mutation","result":"Poor performance","outcome":"REJECTED"},
            {"version":"v1.20","change":"Momentum sensitivity","result":"Too many false signals","outcome":"REJECTED"},
        ],
    })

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

@app.get("/api/daily-limits")
def daily_limits():
    return jsonify({
        "success":True,
        "daily_pnl":14.42,
        "take_profit":120.0,
        "stop_loss":-60.0,
        "active_limit":None,
        "simulation_only":True,
    })

@app.get("/api/emergency-stop/status")
def emergency():
    return jsonify({"active":False,"emergency_stop":False,"status":"READY"})

@app.get("/api/champion-status")
def champion():
    return jsonify({
        "available":True,
        "champion":{"configured":True,"champion_version":"strategy_14","version":"v1.24","max_drawdown_pct":-8.6},
        "safety":{"automatic_champion_promotion_allowed":False,"real_money_execution_allowed":False},
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False)
