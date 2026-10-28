# Local Solana AI Trading Agent (MVP)

A lightweight, PC-run Solana token scanner with **paper trading only**. It does not hold keys, connect to a wallet, or submit transactions. Use it to validate the strategy before adding any live execution.

## Requirements
- Python 3.10+
- Internet access
- Free public market data from DexScreener (subject to their rate limits)

## Run on Windows
From this folder in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
py agent.py
```

If PowerShell blocks activation, run `py -m pip install -r requirements.txt` and then `py agent.py` without activating the environment.

## What it does
- Polls DexScreener's public token-profile feed.
- Looks up Solana pairs and scores liquidity, volume, activity, and price movement.
- Rejects tokens/pairs that fail minimum liquidity, age, volume, or activity checks.
- Simulates buys, stop-losses, take-profits, and position limits.
- Persists paper wallet state and trade history under `data/`.
- Runs only while your PC and process are on.

## Safety and limitations
- **Paper mode only.** No private key or real transaction support exists in this MVP.
- Public feeds are incomplete and can be stale; token metadata and price movements can be manipulated.
- A positive paper result is not proof of profitability. Include swap fees, slippage, failed transactions, and out-of-sample tests before considering live execution.
- Never paste a seed phrase or private key into source code, chat, or a committed `.env` file.
- Do not bypass API rate limits. The default scan interval is 60 seconds.

## First test
Run the agent for at least a few hours and inspect `data/state.json` and `data/trades.json`. Strategy settings are in `.env`. Change one variable at a time and reset paper data before comparing runs.
