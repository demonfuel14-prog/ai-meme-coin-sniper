# Phase 24 Autonomous Strategy Foundry
## Foundation Step 3 — Historical Evidence Ingestion + Normalization

### Purpose

Foundation Step 3 creates the read-only ingestion boundary between the
bot's historical persistent evidence and the Foundry Evidence Lake.

This layer does not select a trading strategy, does not mutate the
Production Champion, does not write to paper-trading history, does not
execute trades, and does not create production authority.

### Relationship to Foundation Step 2

Foundation Step 2 established:

- canonical Opportunity identity;
- correlation identity;
- provenance;
- ENTER / WAIT / REJECT linkage;
- realized outcome linkage;
- counterfactual outcome linkage;
- fixed-vs-trailing comparison linkage;
- look-ahead protection;
- independent-sample protection.

Step 3 does not replace that contract.

Instead, Step 3 normalizes historical source records so later Foundry
stages can safely reconstruct canonical Opportunities and attach all
correlated decisions and outcomes to those Opportunities.

### Source inventory

The Step 1 source-to-evidence inventory identified 26 persistent-data
reference patterns:

1. challenger_test_state.json
2. champion_challenger_history.json
3. champion_challenger_shadow_history.json
4. champion_config.json
5. experiment_database.sqlite3
6. experiment_database_recovery_state.json
7. experiment_history.json
8. learning_history.json
9. paper_trade_history.json
10. phase21_candidate_leaderboard.json
11. phase22_counterfactual_state.json
12. phase22_market_observations.json
13. phase22_winrate_research.json
14. phase23_evolution_leaderboard.json
15. phase23_evolution_state.json
16. phase23_manual_promotion_history.json
17. phase23_strategy_archive.json
18. production_paper_epoch.json
19. production_paper_rollover_request.json
20. production_paper_rollover_state.json
21. simulated_execution_history.jsonl
22. strategy_proposal_history.json
23. trade_quality_learning_evidence.json
24. {safe_test_id}_champion_paper_trade_history.json
25. {safe_test_id}_observations.json
26. {safe_test_id}_paper_trade_history.json

The inventory also located challenger_observations,
challenger_test_archives, challenger_test_results, historical production
paper epochs, and backup copies.

### Evidence roles

`phase22_market_observations.json` is independent market-opportunity
evidence.

A single underlying market observation may later be linked to thousands
of Foundry strategy decisions, but those decisions do not become
thousands of independent observations.

Paper-trade closed trades are linked realized outcomes.

Open paper positions are context only until an outcome actually exists.

`phase22_counterfactual_state.json` is correlated counterfactual evidence.

`simulated_execution_history.jsonl` is derived execution/cost evidence.

Trade-quality, learning, Phase 21/22 research, Phase 23 evolution,
proposal, experiment, and challenger records are derived research
evidence.

They may improve strategy research but cannot inflate the independent
market sample count.

### Exact duplicate policy

Exact byte-identical source copies share a SHA-256 source identity.

The ingestion layer selects one canonical copy and records the remaining
copies as aliases.

Different content hashes remain different historical evidence even when
the filenames are the same.

This preserves distinct paper epochs while preventing exact backup copies
from being counted twice.

### Historical paper epochs

The active production paper epoch remains separate from historical paper
epochs.

`backups/production_paper_epochs/` is an explicitly selected historical
epoch source.

Emergency backup copies are available for duplicate auditing but are not
selected by default.

Rollover staging artifacts are not selected by default.

No historical paper record is rewritten.

### Normalized evidence record

Each normalized record contains deterministic source identity and
provenance fields, evidence role, record type, available source timestamp
fields, token identity fields when explicitly present, strategy/test
identity when explicitly present, and the untouched source payload.

Missing information remains `None`.

The normalizer does not invent unavailable fields.

### Opportunity reconstruction boundary

Step 3 intentionally leaves:

- `opportunity_id = None`
- `correlation_group_id = None`

The ingestion layer must not guess that two records represent the same
market Opportunity.

Canonical Opportunity reconstruction is a later Foundry stage and must
use the Step 2 identity and leakage contracts.

### Authority

This subsystem is permanently research-only.

- automatic Production Champion promotion: false
- Champion mutation authority: false
- paper-history mutation authority: false
- wallet authority: false
- real-money execution authority: false

The Production Champion remains under the existing deliberate manual
promotion workflow.