# Setup log

Record here, as you work it out, the exact steps that made CarveMe, gapseq and
the LP solver work on your machine. Future you will need this, and so will
anyone who tries to reproduce the benchmark.

## Python environment

micromamba, environment name `magmedia`, Python 3.11. The package is installed
editable so that `src/magmedia` is importable without reinstalling after every
change.

```bash
micromamba create -n magmedia python=3.11
micromamba activate magmedia
pip install -e ".[dev]"
```

Check it:

```bash
python -c "import magmedia; print(magmedia.__version__)"
pytest
```

The environment must be activated in every new shell before running anything
in `scripts/`. We do not use `uv`.

micromamba rather than pip-only because CarveMe and gapseq need non-Python
dependencies (`diamond`, an LP solver, and for gapseq an R toolchain) that come
from conda-forge/bioconda; keeping the Python environment in the same manager
means those can be added to it later instead of installed system-wide.

## CarveMe, gapseq, LP solver

Not set up yet. Record the exact commands here when they are.
