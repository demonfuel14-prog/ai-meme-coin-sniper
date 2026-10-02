from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping
from python.foundry_strategy_genome import StrategyGenomeV2, build_search_space_registry, evolve_parameters, genome_fingerprint

VERSION = "phase24_foundry_multi_island_evolution_v1"
MAX_ACTIVE_STRATEGIES = 512
AUTOMATIC_PRODUCTION_PROMOTION = False

@dataclass(frozen=True)
class EvolutionCandidate:
    candidate_id: str
    island_id: str
    generation: int
    genome: StrategyGenomeV2
    parent_ids: tuple[str, ...] = ()
    operation: str = "seed"


def _specs():
    return {x.path: x for x in build_search_space_registry().dimensions}


def _next_value(path: str, current: Any, salt: int) -> Any:
    spec = _specs()[path]
    if spec.values:
        values = list(spec.values)
        try: idx = values.index(current)
        except ValueError: idx = 0
        return values[(idx + 1 + salt) % len(values)]
    if spec.step is not None and spec.minimum is not None and spec.maximum is not None:
        span = int(round((float(spec.maximum)-float(spec.minimum))/float(spec.step))) + 1
        idx = int(round((float(current)-float(spec.minimum))/float(spec.step))) if current is not None else 0
        value = float(spec.minimum) + ((idx + 1 + salt) % max(span,1))*float(spec.step)
        return int(round(value)) if isinstance(spec.minimum, int) and isinstance(spec.step, int) else round(value, 10)
    return current


def mutate_genome(genome: StrategyGenomeV2, focus_paths: Iterable[str], *, salt: int = 0) -> StrategyGenomeV2:
    specs = _specs(); changes = {}
    for offset, path in enumerate(focus_paths):
        if path not in specs: continue
        parts = path.split('.'); obj: Any = genome
        for part in parts: obj = getattr(obj, part)
        changes[path] = _next_value(path, obj, salt + offset)
    return evolve_parameters(genome, changes) if changes else genome


def breed_genomes(a: StrategyGenomeV2, b: StrategyGenomeV2, focus_paths: Iterable[str]) -> StrategyGenomeV2:
    changes = {}
    for i, path in enumerate(focus_paths):
        if i % 2 == 0: continue
        obj: Any = b
        for part in path.split('.'): obj = getattr(obj, part)
        changes[path] = obj
    return evolve_parameters(a, changes) if changes else a


def evolve_islands(population: Iterable[EvolutionCandidate], scores: Mapping[str,float], island_focus: Mapping[str,Iterable[str]], *, generation: int, target_population: int | None = None) -> tuple[EvolutionCandidate,...]:
    current = list(population)
    if not current: return ()
    target = min(MAX_ACTIVE_STRATEGIES, target_population or len(current))
    grouped: dict[str,list[EvolutionCandidate]] = {}
    for c in current: grouped.setdefault(c.island_id, []).append(c)
    next_pop: list[EvolutionCandidate] = []
    for island_id, members in sorted(grouped.items()):
        members.sort(key=lambda c:(scores.get(c.candidate_id,float('-inf')), c.candidate_id), reverse=True)
        keep = max(1, min(len(members), max(1, round(target * len(members)/len(current)))))
        elite = members[:max(1, keep//4)]
        for c in elite:
            next_pop.append(replace(c, generation=generation, operation='elite'))
        focus = tuple(island_focus.get(island_id, ()))
        cursor = 0
        while len([x for x in next_pop if x.island_id==island_id]) < keep:
            p1 = elite[cursor % len(elite)]; p2 = elite[(cursor+1) % len(elite)]
            child = mutate_genome(breed_genomes(p1.genome,p2.genome,focus), focus[:2], salt=generation+cursor)
            fp = genome_fingerprint(child)
            next_pop.append(EvolutionCandidate(f"evo_{generation}_{island_id}_{fp[-12:]}",island_id,generation,child,(p1.candidate_id,p2.candidate_id),'breed_mutate'))
            cursor += 1
    dedup = {}; [dedup.setdefault(genome_fingerprint(c.genome),c) for c in next_pop]
    return tuple(list(dedup.values())[:target])


def evolution_manifest():
    return {'version':VERSION,'max_active_strategies':MAX_ACTIVE_STRATEGIES,'diversity_preserved':True,'automatic_production_promotion':False,'wallet_authority':False,'real_money_execution_authority':False}
