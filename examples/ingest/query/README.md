# QUERY sessions

Each session has a JSON spec and a CSV of recorded answers. Use `pairs` mode for a
relation between individual items. Use `space` mode to ask about sets of items and
produce both a knowledge space and its projection onto pairs.

The question for a row `a b,c,yes` is “If the student fails both a and b, must
they also fail c?” A yes answer excludes states containing c without either a or b.
For a singleton premise `a,c,yes`, the graph's edge is **a → c**, meaning that
mastery of c implies mastery of a. A no answer requires at least one compatible
state that disproves the proposed implication.

The positive answers are combined by repeatedly applying their implications.
The tool skips questions whose answer follows from the existing answers,
rejects contradictions, and requires a decided session for import. Full space
mode can require exponentially many questions and states. Use it for small item
sets or use pairs mode for a larger set.

## Run a session

Copy a spec and choose a fresh run id. Reuse the existing test and item ids for
comparisons. Describe the respondent in `agent` and use `kind: "person"` for a
human or `kind: "software"` for a model. Add a time with a time zone if known.

```bash
python -m ksgraph.query_run questions spec.json
python -m ksgraph.query_run questions spec.json --answers answers.csv
python -m ksgraph.query_run ingest spec.json answers.csv --out data/query/my-run.trig
```

The first command prints the questionnaire as CSV. Keep one header and record
the answers as `yes` or `no`. Run the second command as you go to see the
questions that are still undecided. You can take the first question each time
to avoid asking about implications that later follow automatically. The last
command validates the session against the shared model and writes TriG. The
`data/**/*.trig` pattern in [store.toml](../../../store.toml) includes it.
For an already populated Virtuoso store, `python tools/kg.py load data/query/my-run.trig`
adds a new run. See [Virtuoso setup](../../../infra/README.md) for rebuilding a
fresh local store. Keep the spec and recorded answers with the TriG, as its metadata
links to both files and records their SHA-256 fingerprints.

## Included runs

- [Published arithmetic example](falmagne-1990/). The first 20 answers reproduce
  Table 3 in Falmagne et al. (1990). The article states that subsequent answers
  are negative. We replayed that rule by taking the first unresolved question
  until completion. The 29 answers reproduce the 15 knowledge states in
  Equation 4 and imply three singleton prerequisites, all leading to item 5.
  This is a replay of the published worked example. [Article, pp. 208–211](https://www.stat.cmu.edu/~brian/nynke/726-2021/project%20HCI%20Prereqs%20%28Elaine%2C%20Smeet%20%26%20Zhou%29/2021-02-23/Falmagne90.pdf#page=9)
  Figure 1 from the same article provides an initial relation over the same
  five tasks. Its six implied links are encoded as pairwise answers, so CQ3
  can compare it with the replay. Three links agree and three occur only in the
  Figure 1 relation. [Figure 1, p. 203](https://www.stat.cmu.edu/~brian/nynke/726-2021/project%20HCI%20Prereqs%20%28Elaine%2C%20Smeet%20%26%20Zhou%29/2021-02-23/Falmagne90.pdf#page=3)
- [Fraction-addition pilot](fractions/). Codex answered all 12 directed questions
  over Tatsuoka items 2, 3, 8 and 10, using the item expressions and the expectation
  of exact, simplified answers. The model judged same-denominator addition
  (item 10) to be common to the other items, and treated improper-fraction handling
  (item 3) and common-denominator handling (item 8) as individual prerequisites
  for item 2. The five resulting links carry software-agent provenance. The
  judgments are an LLM pilot over real test items.

```bash
python -m ksgraph.query_run ingest examples/ingest/query/falmagne-1990/spec.json examples/ingest/query/falmagne-1990/answers.csv --out data/query/falmagne-1990.trig
python -m ksgraph.query_run ingest examples/ingest/query/falmagne-1990/figure-1.spec.json examples/ingest/query/falmagne-1990/figure-1.answers.csv --out data/query/falmagne-1990-figure-1.trig
python -m ksgraph.query_run ingest examples/ingest/query/fractions/spec.json examples/ingest/query/fractions/answers.csv --out data/query/tatsuoka-codex-r1.trig
python tools/compare.py query-falmagne-1990-figure-1-relation query-falmagne-1990-relation
python tools/export.py query-falmagne-1990-space
python tools/export.py query-tatsuoka-codex-r1-relation
```

Add `--store` to the export commands to read from a running Virtuoso. For CQ3,
use two relation ids with the same covered items. The public paper, the fraction
pilot and the project's PISA runs cover different item sets.
