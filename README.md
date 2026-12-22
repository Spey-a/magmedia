# magmedia

Can a metabolic model built from a metagenome-assembled genome predict the
medium the organism actually grows on?

This repo is a retrospective benchmark answering that question on taxa that have
already been cultured. See `PLAN.md` for the specification and `CLAUDE.md` for
conventions.

## Setup

```bash
micromamba create -n magmedia python=3.11
micromamba activate magmedia
pip install -e ".[dev]"
pytest
```

See `docs/setup.md` for the environment in more detail.

CarveMe, gapseq and the LP solver are not pip-installable in one step. Their
setup is recorded in `docs/setup.md` as it is worked out.

## Running

Scripts in `scripts/` are numbered and run in order. Each caches to `data/raw/`
and is safe to re-run.
