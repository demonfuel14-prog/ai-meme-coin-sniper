import pytest
from python.foundry_strategy_genome import build_default_genome
from python.foundry_entry_evolution import evolve_entry_strategy

def test_entry_evolution_rejects_exit_mutation():
    with pytest.raises(ValueError): evolve_entry_strategy(build_default_genome(),{'exit.take_profit_pct':0.2})
