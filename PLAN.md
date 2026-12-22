# Retrospective benchmark — specification

Status: not started. Update the checkboxes as things land.

## Question

Given a MAG-quality genome of an organism, can we predict the defined medium on
which it was actually cultured — better than a taxonomy-blind baseline?

## Success criteria, decided in advance

Stated now so they cannot be moved later.

- **Primary**: ingredient-level F1 on carbon sources, nitrogen sources, and the
  specific vitamins and amino acids named in the published recipe.
- **Secondary**: auxotrophy recall — of the supplements present in the recipe
  *because* the organism cannot synthesise the compound, how many do we call?
  This is where a metabolic model should beat a lookup table.
- **Control**: the same metrics on shuffled genome→medium pairings, and on a
  "most common medium" baseline. The pipeline must beat both.

A result worth continuing on: primary F1 clearly above both controls on at
least one coherent subgroup (e.g. aerobic heterotrophs). A flat result across
all taxa that matches the controls means stop.

## Steps

- [ ] **1. Dataset.** Pull strain→medium links from BacDive, recipes from
      MediaDive, match strains to genomes in GTDB. Target 25–30 taxa after
      filtering; accept 15 if that is what survives.
- [ ] **2. Filter.** Defined and semi-defined media only. Record every
      exclusion with its reason in `data/processed/exclusions.csv`.
- [ ] **3. Degrade.** Subsample each genome to 75–92% completeness with
      realistic contamination; verify with CheckM2. Several replicates per
      taxon at different completeness levels, so completeness becomes an axis
      of the result rather than a confound.
- [ ] **4. Reconstruct.** CarveMe and gapseq, both, on the degraded genomes.
      The difference between the two tools is probably larger than anything we
      add; measure it before adding anything.
- [ ] **5. Predict.** Minimal-medium computation plus auxotrophy prediction.
      Map predicted compounds onto the MediaDive ingredient vocabulary — this
      mapping is a real piece of work, not a lookup, and it needs its own tests.
- [ ] **6. Freeze.** Write predictions with a timestamp. Only then look at
      recipes.
- [ ] **7. Evaluate.** Metrics plus both controls, broken down by completeness,
      by phylum, and by oxygen requirement.

## Open questions

- Semi-defined media: include with the undefined components masked, or exclude?
  Decide at step 2 with the numbers in hand, write the decision here.
- Is there an existing MAG→medium benchmark we should be comparing against
  rather than building? Half a day of searching before step 1 is cheap.
- Anaerobes: the medium often encodes redox and gas phase, which no metabolic
  model captures. Possibly a separate subgroup with its own metric.
