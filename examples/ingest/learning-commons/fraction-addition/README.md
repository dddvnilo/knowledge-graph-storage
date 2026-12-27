# Learning Commons — sabiranje razlomaka

Ovaj isečak pokriva Common Core standard `5.NF.A.1` (sabiranje i oduzimanje
razlomaka sa različitim imeniocima) i neposredno povezane standarde iz oblasti
razlomaka od trećeg do petog razreda. Dobijeno je sedam standarda i dvanaest
izvornih veza, sve tipa `buildsTowards`. Ekstrakcija zadržava veze `buildsTowards`
i `relatesTo` između odabranih standarda kad postoje. Izvorne smerove,
identifikatore, tekstove, licence i podatke o autorstvu prenosi u CSV.

| Fajl | Sadržaj |
|---|---|
| [`standards.csv`](standards.csv) | Izvorni identifikator `lc_id`, Common Core oznaka `code`, tekst standarda i njegov CASE URI. |
| [`relationships.csv`](relationships.csv) | Izvorne veze grafa. `source_id` i `target_id` upućuju na `lc_id` iz tabele standarda. |
| [`mappings.csv`](mappings.csv) | Potvrđena preslikavanja atributa iz [Tatsuoka testa](../../qmatrix/tatsuoka-1992/expert.metadata.json) na standarde. |
| [`package.toml`](package.toml) | Identifikatori šema i struktura, verzija i adrese izvora, jezici i autor predloga mapiranja. |

## Preslikavanje atributa

Q-matrice za ovaj test koriste zajedničku šemu `tatsuoka-1992-fraction-addition-table2`,
pa ista preslikavanja važe za ekspertske i AI matrice. `broadMatch` znači da je ciljni
standard širi od lokalnog atributa, `relatedMatch` označava delimičnu sadržajnu
vezu, a `no_match` označava da u ovom isečku nema dovoljno dobrog para.

Na primer, `A3` obuhvata svođenje na zajednički imenilac. Standard `5.NF.A.1`
obuhvata taj korak u okviru sabiranja i oduzimanja razlomaka i zato je označen
kao širi. Svih sedam mapiranja potvrđeno je sadržajnim pregledom izvornih
opisa atributa i standarda. U obrazloženjima za `A2`, `A4`, `A7` i `A9`
precizirano je gde se opisi preklapaju.
[Tatsuoka, Tabela 2](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=32) ·
[Common Core, četvrti razred](https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf#page=30) ·
[Common Core, standard 5.NF.A.1](https://www.thecorestandards.org/Math/Content/5/NF/A/1/)

## Izvor i ponavljanje ekstrakcije

Podaci su izdvojeni iz javnog Learning Commons izvoza `v1.17.0`, pregledanog
7. decembra 2026. Tabela standarda preuzima podatke iz U.S. Academic Standards,
a tabela veza iz Math Coherence Map koju je izradio Student Achievement
Partners. Kolone `license` i `attribution` prenose vrednosti iz svakog izvornog
zapisa. Promene u odnosu na izvor su izbor podgrafa i projekcija polja u CSV.
[Math Coherence Map](https://docs.learningcommons.org/knowledge-graph/datasets/learning-progressions/math-coherence-map) ·
[U.S. Academic Standards](https://docs.learningcommons.org/knowledge-graph/datasets/standards/us-academic-standards) ·
[Licence](https://docs.learningcommons.org/knowledge-graph/resources/license)

Preuzmi `nodes.jsonl` i `relationships.jsonl` iz verzije `v1.17.0`.
[nodes.jsonl](https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/nodes.jsonl) ·
[relationships.jsonl](https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/relationships.jsonl)

Pokreni iz korena repozitorijuma. Skripta koristi standardnu Python biblioteku.

```powershell
python examples/ingest/learning-commons/fraction-addition/extract.py --nodes nodes.jsonl --relationships relationships.jsonl --output-dir lc-output
```

Skripta ponavlja izbor standarda i veza. Tabela `mappings.csv` zasebno beleži
potvrđena mapiranja i njihova obrazloženja.

## Uvoz u zajednički graf

Komandu pokreni iz korena repozitorijuma.

```powershell
python -m ksgraph.learning_commons examples/ingest/learning-commons/fraction-addition --out data/learning-commons/fraction-addition.trig
```

Uvoz proverava identifikatore i oznake iz CSV-a prema tabeli standarda i šemi
kompetencija u postojećim Tatsuoka grafovima. Standardi dobijaju RDF
identifikatore u šemi `lc-mcm-fraction-addition` na osnovu originalnih `lc_id`.
Izvorni CASE URI, licenca i atribucija dostupni su uz svaki standard. Veza
`buildsTowards` ostaje direktna progresija `ks:buildsTowards`, a izvorna
`relatesTo` veza postaje `skos:related`.
[Značenje izvornih veza](https://docs.learningcommons.org/knowledge-graph/schemas/learning-progressions) ·
[Model repozitorijuma](../../../../ontology/README.md#competency-mapping-learning-commons)

Mapiranja se zapisuju kao SKOS veze uz status pregleda i obrazloženje. Sedam
preslikavanja iz ovog paketa ima status `accepted` (potvrđeno). Redovi `A6` i `A8` ostaju
evidentirani kao `no_match` u CSV-u i izostavljaju se iz grafa mapiranja.

[`store.toml`](../../../../store.toml) uključuje generisani fajl kroz
`data/**/*.trig`. Posle učitavanja u Virtuoso, `python tools/cq.py cq6` proverava
[upit CQ6](../../../../queries/cq6-learning-commons.rq) i njegove očekivane
rezultate. Za `A3` upit vraća standard `5.NF.A.1` i šest direktnih progresija
iz isečka. Pet vodi ka `5.NF.A.1`, a jedna od njega ka `5.NF.A.2`. Dva lokalna
atributa mapirana su na isti susedni standard, pa se tih šest veza vidi u sedam
redova rezultata za `A3`.
