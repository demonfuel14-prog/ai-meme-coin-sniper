from python.foundry_strategy_genome import build_default_genome
from python.foundry_multi_island_evolution import EvolutionCandidate,evolve_islands,evolution_manifest

def test_multi_island_evolution_is_bounded_and_research_only():
    g=build_default_genome(); pop=[EvolutionCandidate(f'c{i}','entry',0,g) for i in range(2)]
    out=evolve_islands(pop,{'c0':2,'c1':1},{'entry':['entry.score_threshold']},generation=1,target_population=2)
    assert 1 <= len(out) <= 2
    assert evolution_manifest()['automatic_production_promotion'] is False
