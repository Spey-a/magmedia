---
description: Audit the benchmark for leakage and broken joins before trusting a result
---

Audit the current state of the benchmark against the five scientific rules in
CLAUDE.md. For each one, show me the specific code or data that enforces it, or
say plainly that nothing does.

Check in particular:

1. Is any evaluation running on complete rather than degraded genomes?
2. Can any metric code trigger a prediction, directly or indirectly?
3. Has any parameter been chosen by looking at benchmark performance?
4. Does the current evaluation include the shuffled-pairing control?
5. Are excluded media recorded with reasons, or silently dropped?

Then check the identifier joins: every merge between BacDive, MediaDive and
GTDB identifiers. Report the number of rows before and after each join and how
many failed to match. A join that silently drops rows is the most likely way
this benchmark produces a wrong answer.

Report findings only. Do not fix anything.
