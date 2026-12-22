# magmedia

Predicting cultivation media for uncultured prokaryotes from metagenome-assembled
genomes (MAGs). Research prototype, single developer.

## Current goal

A **retrospective benchmark**, nothing else. Take taxa that have already been
cultured and have a published, curated medium; run the pipeline blind on their
genomes (degraded to look like MAGs); see whether we recover the medium.

If the pipeline cannot predict media backwards, it will not predict them
forwards. Everything in this repo serves that question until it is answered.
See PLAN.md for the full specification.

Do not build a web interface, an API, or a CLI with subcommands. Scripts and
notebooks are fine.

## Layout

```
src/magmedia/     importable package — anything reused goes here
scripts/          one-off, numbered, run top-to-bottom (01_fetch_*.py, ...)
data/raw/         downloaded, never edited by hand, never committed
data/interim/     intermediate artefacts, reproducible from raw
data/processed/   benchmark-ready tables
results/          figures and metric tables, committed (they are small)
tests/            pytest
```

## Conventions

- Python 3.11 in the micromamba environment `magmedia`; the package is
  installed into it editable with `pip install -e ".[dev]"`. Activate the
  environment first (`micromamba activate magmedia`), then run `python ...`
  directly. We do not use `uv`.
- Every script that touches the network caches to `data/raw/` and is a no-op on
  a second run. API calls are slow and rate-limited; never re-fetch by default.
- Tabular data: parquet in `interim`/`processed`, CSV only in `results/`. That
  rule is about intermediate formats, not about the dataset's provenance:
  `data/processed/exclusions.csv` is a named exception, CSV because it is a
  record meant to be read and audited by a person, not a table a later step
  loads.
- Genome/taxon identifiers: always GTDB accessions internally. Map NCBI and
  DSMZ identifiers at the edges, never in the middle of the pipeline.
- Log with `logging`, not `print`, in `src/`. `print` is fine in scripts.
- No notebooks in the pipeline. Notebooks are for looking at things.

## Scientific rules that must not be broken

These are the integrity of the benchmark. Breaking one invalidates the result,
so flag it rather than work around it.

1. **Never evaluate on complete genomes.** The benchmark runs on genomes that
   have been degraded to simulate MAG completeness (75–92%) and contamination.
   A result on a closed genome is not a result. Nor may any part of the
   pipeline or the baselines use data that exists for a test taxon only
   because it is a cultured type strain — its 16S sequence, its closed genome,
   published phenotype tables about it. Everything used must be recoverable
   from the MAG itself. The restriction is on the **test taxon only**. The
   reference side of the neighbour baseline — the cultured taxa with known
   media that are looked up against — is necessarily made of cultured strains,
   and that is fine; without it there is no lookup table at all.
2. **Predictions are frozen before comparison.** Predictions are written to
   `data/processed/predictions/` with a timestamp. Metric code reads them; it
   never triggers a re-prediction. If a prediction needs changing, it is a new
   run with a new timestamp, and the old one stays. The per-taxon exchange
   configuration is frozen with the prediction and written down beside it: it
   is set from the genome before the recipe is opened, and not touched
   afterwards. An exchange configuration adjusted once the match to the
   recipe is known is the answer key leaking into the input, not a modelling
   improvement.
3. **No tuning against the test taxa.** If a parameter is chosen by looking at
   benchmark performance, it is reported as such and the taxon set is split.
4. **The negative control is mandatory.** Every evaluation reports the same
   metrics for shuffled genome→medium pairings. A result that is not clearly
   above its own control is not a result.
5. **Complex media are excluded**, not approximated. Yeast extract, peptone,
   rumen fluid and similar cannot be mapped to a metabolic model. They are
   filtered out at dataset construction with a recorded reason, never
   substituted with a guess.
6. **No phylogenetic leakage.** Any split is genus-aware: a genus that appears
   in one side never appears in the other. Every result is reported alongside
   the distance from each test taxon to the nearest taxon with a known medium,
   and broken down by that distance. A number without it is not interpretable
   — on the nearest published benchmark, random splits inflated accuracy by
   about 20 points over genus-aware ones.
7. **Every extraction asserts it found something.** Any step that pulls a
   field out of a source must either assert a non-zero count or write down
   why zero is a valid answer there. A column that quietly comes out empty
   looks exactly like a field that is genuinely absent, and a guessed field
   name produces the same silence as real missing data — the genome
   accessions were empty for all 104,316 strains because the field is called
   "Genome sequences", not "Genome sequence", and nothing complained.

## Gotchas

- CarveMe installs with pip, but also needs `diamond` and an LP solver
  installed separately — see https://carveme.readthedocs.io/en/stable/installation.html
  Gurobi and CPLEX both have free academic licences; set it up once and record
  the exact steps in `docs/setup.md`.
- gapseq is bash + R and is painful outside Linux. If we use it, it goes in a
  container, not in the host environment.
- MediaDive and BacDive are separate DSMZ databases with separate REST APIs and
  different identifier spaces. Strain → medium links come from the BacDive side.
- MediaDive recipes have both a "recipe" view (what you weigh out) and a
  molecular composition. Only the molecular composition is usable for us.

## Working style

- Small commits, one idea each. Run `pytest` before committing.
- Commit and push without being asked, once a task is finished, `pytest` is
  green and no scientific rule is in the way. Do not wait for permission each
  time. A broken scientific rule, or something in PLAN.md that turns out to be
  wrong or impossible, means stop and flag it — never commit around it.
- Split the work into several commits when the changes belong to different
  ideas, rather than one commit covering all of them.
- Always show in the reply what was changed — which files, and what the change
  says — so that it can be read without running `git diff`.
- When a result looks good, that is the moment to be suspicious: check the
  negative control and the identifier joins before telling me it worked.
- If something in PLAN.md turns out to be wrong or impossible, say so and stop.
  Do not silently redesign the benchmark.
- I am learning this stack. When you do something non-obvious, one sentence on
  why, in the commit message or in the reply — not comments in the code.
