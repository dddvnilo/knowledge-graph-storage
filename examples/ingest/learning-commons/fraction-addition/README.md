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
| [`mappings.csv`](mappings.csv) | Predlog preslikavanja atributa iz [Tatsuoka testa](../../qmatrix/tatsuoka-1992/expert.metadata.json) na standarde. |

## Predlog preslikavanja

Obe Q-matrice koriste šemu `tatsuoka-1992-fraction-addition-table2`. Zato se isti
predlog koristi za ekspertsku i AI matricu. `broadMatch` znači da je ciljni
standard širi od lokalnog atributa, `relatedMatch` označava delimičnu sadržajnu
vezu, a `no_match` označava da u ovom isečku nema dovoljno dobrog para.

Na primer, `A3` obuhvata svođenje na zajednički imenilac. Standard `5.NF.A.1`
obuhvata taj korak u okviru sabiranja i oduzimanja razlomaka i zato je označen
kao širi. Mapiranja su predlozi za stručni pregled.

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

Skripta ponavlja izbor standarda i veza. Tabela `mappings.csv` sadrži obrazloženja
predloženih veza i pregleda se zasebno.

## Predaja za RDF uvoz

Za dogovor ostaju RDF identifikatori standarda, konačni format paketa i
predstavljanje `buildsTowards`. U izvoru ovaj odnos znači da savladavanje
ranijeg standarda pomaže u savladavanju sledećeg. `ks:prerequisiteOf` u modelu
projekta nosi jaču tvrdnju da savladavanje kasnijeg podrazumeva savladavanje
ranijeg. Odluka o preslikavanju utiče na tumačenje poređenja. Veze `relatesTo`
opisuju tematsku povezanost.
[Značenje izvornih veza](https://docs.learningcommons.org/knowledge-graph/schemas/learning-progressions) ·
[Model repozitorijuma](../../../../ontology/README.md#competency-mapping-learning-commons)

Posle uvoza, [upit CQ6](../../../../queries/cq6-learning-commons.rq) treba
parametrizovati lokalnom šemom i dogovorenom šemom Learning Commons. U lokalnoj
probnoj RDF konverziji, u kojoj je `buildsTowards` preveden u
`ks:prerequisiteOf`, CQ6 je za `A3` vratio `5.NF.A.1` i svih šest direktnih
progresija u isečku. Pet vodi ka `5.NF.A.1`, a jedna od njega ka `5.NF.A.2`.
