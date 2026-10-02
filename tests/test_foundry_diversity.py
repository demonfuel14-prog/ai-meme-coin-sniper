from python.foundry_strategy_genome import build_default_genome
from python.foundry_diversity import preserve_diversity,novelty_scores

def test_diversity_deduplicates_genomes():
    g=build_default_genome(); assert len(preserve_diversity([g,g],limit=512))==1 and list(novelty_scores([g]).values())==[1.0]
