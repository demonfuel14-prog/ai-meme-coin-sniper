from pathlib import Path
FILES=("python/paper_trading.py","python/strategy.py","python/learning_dataset.py","python/strategy_proposals.py","python/challenger_testing.py","python/phase20_safety_review.py","run_bot.py")
def inventory(): return {x:Path(x).exists() for x in FILES}