# Retrospective benchmark — specification

Status: not started. Update the checkboxes as things land.

## Question

Given a MAG-quality genome of an organism, can we predict the defined medium on
which it was actually cultured — better than a taxonomy-blind baseline?

## Prior art

Searched 2026-12-22. **No existing MAG→medium benchmark was found**, so this
one has to be built. The two closest resources are both 16S-based and neither
predicts ingredients.

**DSNI** — Recommending Bacterial Cultivation Conditions from 16S rRNA,
arXiv:2610.28310v1, 20 Oct 2026. DOI 10.48550/arXiv.2610.28310.
65,023 strains, 2,156 genera, 11,847 species, curated from DSMZ and NCBI.
Input is 16S only; the target is one of **42 whole-medium categories** plus
temperature, pH and oxygen class. Wrong shape for us on three counts: no
genomes (only ~14% of their strains have a matching assembly, and MAGs are
never mentioned), medium as a categorical label rather than a composition, and
when a strain has several valid media they keep only the first-listed one.
Nothing ingredient-level, and no auxotrophy metric anywhere.

**KOMODO / GROWREC** — Oberhardt et al. 2015, *Nat Commun* 6:8493.
DOI 10.1038/ncomms9493. 18,049 strains, 20,824 strain–media pairings,
components decomposed to Model SEED names — *these three counts come from a
secondary summary, not from the paper itself; check them before citing.*
GROWREC is its predictor: majority
vote among phylogenetically nearest neighbours. Reported 83% accuracy under
*random* splits; re-run by DSNI under genus-level splits it gets 46.3%.

**Why 16S-based methods do not transfer to our problem.** Both DSNI and
GROWREC need a 16S sequence, and 16S is frequently missing or mis-binned in
MAGs even at high completeness: rRNA genes are conserved and repetitive, so
they collapse in assembly and bin by coverage rather than by genome of origin.
Completeness does not warn you about it, because the usual estimators score
single-copy marker proteins and ignore rRNA entirely. So the methods that
currently do best on cultivation prediction are unavailable on exactly the
organisms the problem is about — uncultured ones known only from a MAG. That
is an argument for a genome-based approach, not merely a difference from it.

Two things from DSNI are worth more than the papers themselves, and both are
adopted below: a phylogenetic-neighbour baseline is the honest control, not a
frequency baseline, and splits must be genus-aware (see rule 6 in CLAUDE.md).

Neither resource overlaps our data sources — DSNI draws on DSMZ and NCBI
directly and never cites BacDive or MediaDive, so its label space is DSMZ
medium *names*, not MediaDive molecular compositions. Our ingredient-level
question is unoccupied.

## Success criteria, decided in advance

Stated now so they cannot be moved later.

- **Primary**: ingredient-level F1 on carbon sources, nitrogen sources, and the
  specific vitamins and amino acids named in the published recipe.
- **Secondary**: auxotrophy recall — of the supplements present in the recipe
  *because* the organism cannot synthesise the compound, how many do we call?
  This is where a metabolic model should beat a lookup table.
- **Control**: the same metrics on (a) a **phylogenetic-neighbour baseline** in
  the spirit of GROWREC — predict the medium of the nearest taxon with a known
  medium, with the neighbour taken from outside the test taxon's genus — and
  (b) shuffled genome→medium pairings. The pipeline must beat both.
  The test taxon is placed with **GTDB-Tk's marker proteins, never with 16S**,
  because the baseline has to be runnable on a MAG, where 16S is often absent
  or mis-binned (see "Prior art").
  The neighbour baseline replaces the "most common medium" baseline it is
  strictly harder than: a metabolic model must beat "what does its relative
  grow on", or the genome contributed nothing that taxonomy did not already
  give us.

**Strains with several valid media.** 28.6% of the strains that link to a
MediaDive medium link to more than one (mean 1.36, max 7; counting every named
medium it is 2.14 and max 20). All of them are kept. DSNI keeps only the
first-listed medium per strain; we do not, because a strain that grows on
three media has three correct answers and scoring against one of them
penalises a correct prediction. A prediction counts as a hit if it matches
*any* of the strain's known media, and the primary metric is computed against
the best-matching one.

A result worth continuing on: primary F1 clearly above both controls on at
least one coherent subgroup (e.g. aerobic heterotrophs). A flat result across
all taxa that matches the controls means stop.

### What the 614 are, and what they are not

They are the answer key, not a sample of microbial diversity. Every one of
them is an organism somebody has **already** succeeded in growing on a
defined medium, which is the easy end of the problem by construction. The
taxonomic skew is severe: **Pseudomonadota alone is 49.3%**, the top three
phyla are **74.8%** and the top four **81.4%**, out of 25 phyla represented.
(The often-quoted 88% is the figure for all 29,949 MediaDive-linked strains,
where the top three are 86.1%. The qualifying 614 are skewed differently, not
less: Thermodesulfobacteriota is 17.1% and Methanobacteriota 8.3% of them,
far above their share of the full set, because defined media are the norm for
anaerobic and chemolithotrophic specialists.)

So performance on the 614 is an **upper bound** on performance for the
organisms this method exists for — uncultured taxa, often from phyla with no
cultured representative at all. Any headline number is read in that
direction, and never as an estimate of how the pipeline would do on a fresh
MAG from a sediment.

### Performance against phylogenetic distance is a headline result

Not one breakdown among several. For each test taxon we have the distance to
the nearest taxon with a known medium, and the curve of performance against
that distance is reported as a primary figure:

- **flat** — the method extrapolates, and the benchmark says something about
  the target population;
- **steeply falling** — the method is in practice measuring phylogenetic
  proximity, and a good average score is an artefact of how many test taxa
  happen to sit near a cultured relative.

That distinction decides whether the benchmark says anything about the target
population at all, which makes it more informative than the aggregate F1 it
would otherwise be reported beneath. It is also the axis on which the
phylogenetic-neighbour control is most likely to win, and that outcome is a
result worth publishing.

## Steps

- [ ] **1. Dataset.** Pull strain→medium links from BacDive, recipes from
      MediaDive, match strains to genomes in GTDB. **614 strains qualify**
      (non-complex medium, genome accession present). Run a **pilot on 30** to
      get the pipeline working end to end, then **the full 614**. The pilot is
      for plumbing only: genus-aware splits, and breakdowns by phylum and by
      oxygen requirement, carry no weight at 30 taxa — a subgroup becomes a
      handful of genomes and any difference between subgroups is noise. Those
      are the analyses the benchmark exists to produce, so the real run is the
      full set.
- [ ] **2. Filter.** Defined and semi-defined media only. Record every
      exclusion with its reason in `data/processed/exclusions.csv`.
- [ ] **3. Degrade.** Subsample each genome to 75–92% completeness with
      realistic contamination; verify with CheckM2. Several replicates per
      taxon at different completeness levels, so completeness becomes an axis
      of the result rather than a confound.
- [ ] **4. Reconstruct.** CarveMe and gapseq, both, on the degraded genomes.
      The difference between the two tools is probably larger than anything we
      add; measure it before adding anything. Trophic class is called from the
      genome here, and the exchange reactions are set from it — see "The
      medium is not the whole growth environment".
- [ ] **5. Predict.** Minimal-medium computation plus auxotrophy prediction.
      Map predicted compounds onto the MediaDive ingredient vocabulary — this
      mapping is a real piece of work, not a lookup, and it needs its own tests.
- [ ] **6. Freeze.** Write predictions with a timestamp. Only then look at
      recipes.
- [ ] **7. Evaluate.** Metrics plus both controls, broken down by completeness,
      by phylum, and by oxygen requirement. Taxa whose trophic class could not
      be called from the genome are reported as their own group, never folded
      into the headline number. Every result is reported twice, with and
      without the masked semi-defined media.

## Decisions

**Bergey's Manual (2026-12-22).** *Bergey's Manual of Systematics of Archaea
and Bacteria* is used for **curation and per-taxon error analysis** — oxygen
requirement, redox, documented substrates, and whether a supplement in a
recipe corresponds to a real auxotrophy — and **not as a data source**. It is
paywalled prose, mostly at genus level, and the structured equivalent of what
we would mine from it already exists in BacDive and MediaDive. Anything taken
from it is entered per taxon with a citation, so that a later reader can see
which judgement came from the manual and which came from the pipeline.

**Taxonomy comes from GTDB-Tk (2026-12-22).** Every taxonomic rank used for
grouping, splitting or reporting is taken from GTDB-Tk run on the genome, not
from BacDive's own taxonomy fields. BacDive carries two nomenclatures at once
— `Pseudomonadota` (14,546 rows) beside `Proteobacteria` (145),
`Actinomycetota` (13,207) beside `Actinobacteria` (128), `Bacillota` (7,849)
beside `Firmicutes` (35), `Bacteroidota` (2,040) beside `Bacteroidetes` (11) —
and a phylum breakdown over that field silently counts one phylum twice.
Taking the rank from GTDB-Tk dissolves the problem instead of patching it: no
synonym table to maintain, one authority, and the same placement the
neighbour baseline already uses. It also keeps rule 1, since GTDB-Tk runs on
the MAG.

**The six media BacDive links to that MediaDive does not hold (2026-12-22).**
Medium ids 1672, 1674, 1676, 1679, 1693 and 1732 are referenced by BacDive
strains but 404 on both `/medium/{id}` and `/medium-composition/{id}`. All six
are DSMZ cyanobacteria media. Read from the DSMZ PDFs by hand:

| id | medium | verdict | strains |
|----|--------|---------|---------|
| 1672 | Cyanobacteria Medium BA- | defined | 4 |
| 1674 | Cyanobacteria Medium BG11- Cu | defined | 1 |
| 1676 | Cyanobacteria Medium ASN3 - | defined | 3 |
| 1679 | Cyanobacteria Medium 2xASN3 | defined | 1 |
| 1693 | Cyanobacteria Medium ES | **complex** — 30 ml/l soil extract | 2 |
| 1732 | Z Medium for Cyanobacteria | defined | 3 |

Five defined, one complex, so 12 strains are recoverable here and 2 are not.
BA- and ASN3- carry no nitrogen source at all — they are for diazotrophs —
which is the case that produced the decision below.

**The medium is not the whole growth environment (2026-12-22).** A
minimal-medium computation assumes the recipe delivers everything the
organism consumes. For a large part of our taxa it does not:

- **diazotrophs** take nitrogen from the gas phase, so the recipe has no
  nitrogen source (DSMZ media BA-, ASN3-);
- **autotrophs** take carbon from CO₂, so the recipe has no carbon source;
- **phototrophs** take energy from light, which appears in no recipe;
- **anaerobes** grow under a redox potential and a gas phase that are part of
  the condition and are not written in the composition.

In each case the recipe is missing something the organism certainly consumes,
and a model that treats the recipe as the complete input will report a
spurious auxotrophy or fail to grow at all. The absence is biology, not a gap
in the data, and it must not be scored as a prediction error.

The consequence: **exchange reactions are set per trophic class before the
minimal medium is computed**, opening N₂, CO₂, light and the appropriate
electron acceptors for the classes that use them.

**The proxy leaves 32.5% undetermined, and that is the bar.** Labelling the
615 qualifying strains from what we already have — BacDive's oxygen field,
the lineage, and whether the recipe carries a bulk nitrogen source — reaches
anaerobe 42.0%, aerobic heterotroph 16.6%, chemolithotroph 11.5%, diazotroph
8.8%, phototroph 2.3%, and **undetermined 32.5%** (flags overlap; see
`results/dataset_trophic_description.csv`). That proxy is cheap, uses no
genome, and is forbidden as a pipeline input. The genome-based classification
in step 4 is measured against it: if it cannot call trophic class for more
than 67.5% of the taxa, it is not earning the work it costs, and the honest
move is to say so rather than to ship it.

**That classification comes from the genome** — nitrogenase genes, carbon
fixation pathways, photosystems, hydrogenases — and never from a published
phenotype table about the test taxon, which rule 1 forbids. This is a real
piece of work and belongs with step 4, not bolted on at step 5.

CarveMe and gapseq each carry their own default assumptions about gas
exchange in the media they ship with, and those defaults are not the same as
each other. Our classification **replaces them explicitly** rather than
being layered on top of whatever each tool happens to assume; otherwise the
configuration that actually ran is unknown, and a difference between the two
tools cannot be told apart from a difference between their defaults. The
resolved configuration is written down per taxon and frozen with the
prediction — see rule 2 in CLAUDE.md.

**Taxa whose trophic class cannot be called from the genome are reported as
their own group in step 7**, not folded into the headline number. An organism
we could not classify has had its exchange reactions set wrongly by
definition, and averaging those in would understate the pipeline on the taxa
it did classify, while hiding how often classification fails. Both numbers
are findings; mixing them produces neither.

**Semi-defined media are included, with the undefined component masked
(decided and reversed 2026-12-22).** A medium MediaDive flags non-complex but
whose composition still carries an ingredient of undefined makeup — in
practice yeast extract or Trypticase peptone — is kept. The undefined
component is removed from the composition, and the strain is flagged with
`semi_defined_masked` in `data/processed/qualified_strains.parquet`.

Seven media are affected: 29 (Pfennig's Medium II), 141 (Methanogenium,
H₂/CO₂), 390 (Pyrobaculum), 718 (Petrotoga), 927 (Halorhabdus utahensis),
1374 (Ignavibacteria) and 1469 (Thermochromatium/Allochromatium).

They were excluded first, and the exclusion was reversed because of what it
cost:

| phylum | lost by excluding | with the media kept |
|---|---:|---:|
| Methanobacteriota | 26 | 51 |
| Chlorobiota | 6 | 6 |
| Thermoproteota | 4 | 8 |
| Thermotogota | 3 | 4 |

Excluding them **zeroed Chlorobiota** and removed **half the methanogens**.
Green sulfur bacteria are anaerobic phototrophs and methanogens are anaerobic
chemolithotrophs: two of the four trophic classes the step 4 exchange
configuration exists to handle. A class with no test taxa cannot be measured
at all, and an unmeasurable class is worse than a slightly dirtier one — the
masking assumption is visible and flagged, whereas a missing class is
invisible in every table. 41 strains (6.7% of 615) rest on a masked medium.

**Step 7 reports every result twice: with and without the masked media.** If
the two agree, the masking assumption cost nothing and the broader coverage
is free. If they disagree, that difference is itself a finding about how much
the undefined components were contributing, and it is reported as one.

## Open questions

- ~~Should the primary metric be computed against the **intersection** of the
  ingredients common to every medium a strain grows on?~~ **Dropped
  2026-12-22.** The argument stands — recipes carry ingredients by tradition
  and convenience, so an intersection would sit closer to the organism's real
  requirements than any one recipe — but it has nothing to work on here: only
  **1.9%** of the qualifying strains (25 of 1,347) have more than one
  non-complex medium. Hit-if-it-matches-any stays, since that costs nothing
  and is right whenever a strain does have several.

- ~~Semi-defined media: include with the undefined components masked, or
  exclude?~~ **Included with the components masked, 2026-12-22**, after first
  deciding to exclude them. See the decision above.
- ~~Is there an existing MAG→medium benchmark we should be comparing against
  rather than building?~~ **Answered 2026-12-22: no.** See "Prior art" above.
  Build it. The nearest resources are 16S→medium-category, not
  genome→ingredient.
- ~~Anaerobes: the medium often encodes redox and gas phase, which no
  metabolic model captures.~~ **Answered 2026-12-22**, and generalised: see
  "The medium is not the whole growth environment" above. Anaerobes are one
  trophic class among several whose growth condition is not fully written in
  the recipe; they are handled by setting exchange reactions per class rather
  than by a separate metric.
