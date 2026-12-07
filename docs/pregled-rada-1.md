# Pregled urađenog posla

Pregled stanja projekta *Istraživački graf znanja za strukture znanja i
kompetencije* (stanje: 23.11.2026). Detalji su u README fajlovima koji su
navedeni u svakom odeljku.

**Sadržaj**

1. [Postavka projekta](#1-postavka-projekta)
2. [KST platforma](#2-kst-platforma-platform)
3. [Skladište: Virtuoso](#3-skladište-virtuoso-t6)
4. [Model podataka (ontologija)](#4-model-podataka-ontologija-t3)
5. [SPARQL upiti CQ1–CQ7](#5-sparql-upiti-cq1cq7)
6. [Grana `feature/qmatrix-ingest`](#6-grana-featureqmatrix-ingest-nije-spojena)
7. [Evaluacija](#7-evaluacija)
8. [Šta sledi](#8-šta-sledi)

---

## 1. Postavka projekta

`README.md` opisuje:

- cilj projekta i ključne pojmove,
- pitanja na koja graf treba da odgovori (CQ1–CQ7),
- načine poređenja struktura,
- arhitekturu,
- zadatke T1–T14,
- kada se posao smatra gotovim.

Planirani tok podataka kroz ceo sistem:

```text
 IZVORI                     PRIJEM                    SKLADIŠTE          UPOTREBA
 ekspertske Q-matrice ─┐
 LLM Q-matrice ────────┤                                              ┌─► upiti za poređenje
 QUERY strukture ──────┼─► paketi ─► provera ─► zajednički graf ──────┤
 metode nad podacima ──┤   (+ poreklo)          (Virtuoso)            └─► izvoz za R / Python
 Learning Commons ─────┘
```

Na `main` grani su urađeni model podataka, skladište i upiti. Grana
`feature/qmatrix-ingest` je prvi deo prijema podataka.

---

## 2. KST platforma (`platform/`)

Platforma iz Pythona poziva R pakete za teoriju prostora znanja (`kst`, `pks`,
`DAKS`). Korisnik učita odgovore ispitanika, pokrene analizu i dobije rezultat,
a ne mora da piše kod za svaki paket posebno. Sve je spakovano u Docker
(R, paketi i Python).

### Arhitektura

```text
                     ┌──────────────────────────────────────────────┐
  korisnik / web ───►│ run_analysis("daks.iita", {ulazi}, {params}) │   core/ksplatform/
  (kasnije)          └──────────────┬───────────────────────────────┘
                                    │
            ┌───────────────────────┼─────────────────────────┐
            ▼                       ▼                         ▼
   Registar analiza          Ulazi (inputs)             Runner-i
   analyses/*.py             ResponseDataset            RScriptRunner ──► Rscript r/<skripta>.R
   - pronalazi se            PrerequisiteRelation       PythonRunner       input.json → output.json
     automatski              KnowledgeStructure         (u istom procesu)
   - kategorija, ulazi,      (kind, content_hash,
     izlaz, runner            to_payload)
            │
            ▼
   AnalysisRun: rezultat + parametri + hash ulaza + vreme + verzije R-a i paketa
```

Platforma ima tri tačke proširenja. Novi kod se dodaje, a postojeći se ne
menja:

| Šta se dodaje | Kako | Ugovor |
|---|---|---|
| analiza | modul u `analyses/` i R skripta u `r/` | promenljiva `ANALYSIS` u modulu; registar je sam pronalazi |
| način izvršavanja (drugi jezik, R servis) | podklasa `Runner` | `run(payload) -> RunnerOutput` |
| vrsta ulaza (npr. Q-matrica) | nova klasa | `kind`, `content_hash`, `to_payload()` |

Ostale važne odluke:

- **R se poziva preko `Rscript` i JSON fajlova.** Svaka R skripta uvek vraća
  isti omotač: `status`, `result` ili `error` i `environment`. Izlaz R konzole
  se nikad ne parsira.
- **Svaka analiza ima ponovljiv zapis.** `AnalysisRun` pamti tačne parametre,
  SHA-256 svakog ulaza i verzije R-a i paketa.
- **Analize se biraju po pitanju.** Prvo se bira kategorija (npr. *izvođenje
  strukture iz podataka* ili *slaganje sa podacima*), pa onda paket.
- **Jezgro ne zavisi od web okvira.** Web deo (možda Django) samo poziva
  `ksplatform`.
- **Smer para je isti kao u grafu.** Par `(a, b)` znači da je *a preduslov
  za b*, kao `ks:prerequisiteOf`.

### Dostupne analize

| Kategorija | Id | Paket | Ulaz | Izlaz |
|---|---|---|---|---|
| derive_structure | `daks.iita` | DAKS | odgovori | relacija preduslova |
| build_structure | `kst.space` | kst | relacija preduslova | prostor znanja |
| data_fit | `kst.validate` | kst | struktura + odgovori | gamma, VC, DI, DA |
| data_fit | `pks.blim` | pks | struktura + odgovori | BLIM parametri i fit |

Analize mogu da se nadovežu jedna na drugu. Primer: odgovori → `daks.iita` →
relacija → `kst.space` → prostor znanja → `kst.validate`. Sve analize imaju
pytest testove.

Uloga platforme u ovom projektu još nije konačno dogovorena. Planirano je da
se poveže sa grafom.

Više: [platform/README.md](../platform/README.md),
[platform/docs/decisions.md](../platform/docs/decisions.md).

---

## 3. Skladište: Virtuoso (T6)

- Lokalni Virtuoso 7.2.17 se pokreće u Dockeru (`infra/`).
- **`store.toml`** navodi koji fajlovi čine skladište. Za sada su to
  ontologija i primer.
- **`tools/kg.py`** je komandni alat za rad sa skladištem. Ima komande
  `status`, `graphs`, `load`, `query`, `update`, `drop`, `reset`, `rebuild` i
  `selftest`.
  - `rebuild` isprazni skladište i ponovo učita sve iz repozitorijuma.
    Sadržaj skladišta je zato uvek ponovljiv iz repoa.
  - Sve fajlove prvo parsira. Ako je neki fajl neispravan, skladište ostaje
    kakvo je bilo.
- Zapisano je kako se Virtuoso ponaša u nekim slučajevima i kako se to
  zaobilazi. Primer: ne može da uporedi dva tranzitivna zatvorenja u jednom
  upitu, pa se zatvorenja računaju i čuvaju pri uvozu.

Više: [infra/README.md](../infra/README.md).

---

## 4. Model podataka (ontologija) (T3)

Ontologija je u [`ontology/ks.ttl`](../ontology/ks.ttl), a prefiks je
`ks:` = `https://example.org/ks#` (privremeno).

- **PROV-O** opisuje poreklo: ko je napravio strukturu, kojim postupkom, od
  čega i kada.
- **SKOS** opisuje kompetencije i veze između različitih lista kompetencija.
- **OWL** se koristi samo lako, za deklaracije i opise. Nema zaključivanja
  (reasoning), pa podaci eksplicitno sadrže sve što upitima treba.

### Klase

```text
prov:Entity
 ├─ ks:KnowledgeStructure        jedna verzija ili jedno pokretanje strukture iz jednog izvora
 │   ├─ ks:QMatrix               zadaci × kompetencije
 │   ├─ ks:PrerequisiteRelation  "a je preduslov za b" (između zadataka ili kompetencija)
 │   └─ ks:KnowledgeSpace        skup dozvoljenih stanja znanja
 ├─ ks:CompetencyMapping         SKOS veze između dve šeme kompetencija
 └─ ks:ResponseDataset           odgovori ispitanika; samo referenca (lokacija, SHA-256)

prov:Activity                    kako je struktura nastala
 ├─ ks:ExpertElicitation         ekspert je direktno zadao strukturu
 │   └─ ks:QueryProcedure        QUERY postupak (sistematsko ispitivanje eksperta)
 ├─ ks:LLMElicitation            LLM na osnovu prompta (prompt = prov:Plan)
 ├─ ks:DataDrivenDerivation      IITA, kst-transformer, ...
 ├─ ks:Transformation            izračunato iz drugih struktura (npr. prostor iz relacije)
 ├─ ks:CompetencyAlignment       pravljenje preslikavanja kompetencija
 └─ ks:Import                    preuzeto spolja (npr. Learning Commons)

ks:Test ──ks:hasItem──► ks:Item
ks:Competency ⊑ skos:Concept,  ks:CompetencyScheme ⊑ skos:ConceptScheme
Pomoćne: ks:QEntry (ćelija sa dodatnim podacima), ks:CellValue (Required / NotRequired / Unknown),
         ks:KnowledgeState, ks:Parameter
```

### Imenovani grafovi: srž modela

Svaka struktura `S` zauzima do tri imenovana grafa:

| Graf | Šta sadrži |
|---|---|
| `struct:S` | **sadržaj**: samu strukturu i njen opseg (`ks:coversItem`, `ks:coversCompetency`). IRI grafa je i IRI strukture. |
| `meta:S` | **opis i poreklo**: tip, test, šema, verzija ili pokretanje, aktivnost, agenti, plan, parametri, ulazi, vreme |
| `closure:S` | samo za relacije preduslova: **tranzitivno zatvorenje**, izračunato pri uvozu |

Zato više verzija iste strukture (ekspert v1 i v2, LLM r1 i r2, IITA...)
postoji jedna pored druge i mogu se direktno porediti. Brisanje jedne
strukture znači brisanje njena dva ili tri grafa i ne dira ništa drugo.

### Kako izgleda Q-matrica

```trig
struct:qm-expert-T1-v1 {
    struct:qm-expert-T1-v1 ks:coversItem t1:z1, t1:z2, t1:z3, t1:z4 ;
                           ks:coversCompetency k1:add, k1:reduce, k1:expand .
    t1:z2 ks:requires k1:add, k1:reduce .                          # ćelije sa vrednošću 1
    [] a ks:QEntry ; ks:item t1:z4 ; ks:competency k1:expand ;     # nepoznata ćelija
       ks:value ks:Unknown .
}
```

- **1** znači da postoji trojka `zadatak ks:requires kompetencija`.
- **0** znači da su zadatak i kompetencija u opsegu, a te trojke nema. Zbog
  ovoga se mogu brojati i slaganja na nulama (CQ2).
- **Nepoznato** se zapisuje eksplicitno preko `ks:QEntry` i nikad se ne čita
  kao 0.

### Kako izgleda poreklo (u `meta:` grafu)

```trig
struct:qm-llm-T1-r1 a ks:QMatrix ;
    ks:forTest test:T1 ; ks:usesScheme scheme:K-T1 ; ks:runLabel "r1" ;
    prov:wasGeneratedBy activity:qm-llm-T1-r1 ;
    prov:wasAttributedTo agent:llm-model-a ;
    prov:wasDerivedFrom source:T1-item-texts , source:K-T1-descriptions ;
    prov:generatedAtTime "2026-05-02T10:14:00Z"^^xsd:dateTime .

activity:qm-llm-T1-r1 a ks:LLMElicitation ;
    prov:qualifiedAssociation [ prov:agent agent:llm-model-a ; prov:hadPlan plan:prompt-qm-v1 ] ;
    ks:hasParameter [ ks:parameterName "temperature" ; ks:parameterValue 0.0 ] .
```

| Pitanje | Gde se nalazi |
|---|---|
| ko | `prov:wasAttributedTo`; LLM ili program je `prov:SoftwareAgent` sa `ks:softwareVersion` |
| kojim postupkom | klasa aktivnosti i njen plan (`prov:hadPlan`, tekst prompta u `ks:planText`) |
| sa kojim podešavanjima | `ks:hasParameter` |
| od čega | `prov:used` / `prov:wasDerivedFrom` |
| kada | `prov:generatedAtTime` |
| koja verzija | `ks:versionLabel` + `prov:wasRevisionOf` (namerne izmene); `ks:runLabel` (nezavisna ponavljanja) |

### Ostale strukture, ukratko

- **Relacija preduslova:**
  - `a ks:prerequisiteOf b` znači da onaj ko zna b zna i a.
  - Sadržajni graf čuva veze onako kako ih je izvor dao.
  - Graf `closure:` čuva tranzitivno zatvorenje.
- **Prostor znanja:** stanja su navedena eksplicitno (`ks:hasState`,
  `ks:containsItem`).
- **Learning Commons:**
  - To je samo još jedna šema kompetencija.
  - Veze sa kompetencijama grupe idu preko `ks:CompetencyMapping`
    (`skos:exactMatch`, `closeMatch`...), koji ima svoje poreklo.
  - Kompetencije iz različitih šema se nikad ne spajaju.

### Primer

[`examples/model-example.trig`](../examples/model-example.trig) je ručno
napisan test T1 sa 12 struktura iz svih vrsta izvora:

- ekspert v1 i v2,
- dva LLM pokretanja,
- QUERY,
- IITA,
- kst-transformer,
- transformacija,
- prostor znanja,
- Learning Commons isečak i preslikavanje.

Na ovom primeru se proveravaju svi upiti.

Više: [ontology/README.md](../ontology/README.md),
[docs/decisions.md](decisions.md).

---

## 5. SPARQL upiti CQ1–CQ7

Svaki upit je u [`queries/`](../queries/), a ručno izračunati očekivani
rezultati su u `queries/expected/`. `tools/cq.py` pokreće upite i poredi ih sa
očekivanim. Svih sedam prolazi na Virtuosu.
`tools/check_rdf.py` dodatno proverava da su sačuvana zatvorenja tačna i da
veze ne izlaze van opsega.

| CQ | Pitanje | Čemu služi |
|---|---|---|
| CQ1 | Koje verzije Q-matrice postoje za test, ko ih je napravio, kada i kako? | pregled svih verzija i njihovog porekla |
| CQ2 | Koliko se slažu dve Q-matrice? | ekspert naspram LLM-a, ili dva LLM pokretanja |
| CQ3 | Koje veze preduslova ima izvor A, a nema B (i obrnuto)? | čovek naspram mašine, ili dve metode nad istim podacima |
| CQ4 | Iz čega je struktura nastala, direktno i indirektno? | ceo lanac porekla |
| CQ5 | Koje strukture su izvedene iz istih podataka? | grupisanje po skupu odgovora |
| CQ6 | Koje kompetencije grupe imaju par u Learning Commons i kako su tamo povezane? | poređenje sa spoljnom osnovom |
| CQ7 | Izvoz Q-matrice za R ili Python paket | osnova za izvoz (T11) |

### CQ1: verzije Q-matrice za test

```sparql
SELECT ?structure ?procedure ?agent ?plan ?version ?run ?revisionOf ?generatedAt
WHERE {
  VALUES ?test { test:T1 }
  GRAPH ?meta {
    ?structure a ks:QMatrix ; ks:forTest ?test ; prov:wasGeneratedBy ?activity .
    ?activity a ?procedure .
    OPTIONAL { ?activity prov:wasAssociatedWith ?agent }
    OPTIONAL { ?activity prov:qualifiedAssociation/prov:hadPlan ?plan }
    OPTIONAL { ?structure ks:versionLabel ?version }
    OPTIONAL { ?structure ks:runLabel ?run }
    OPTIONAL { ?structure prov:wasRevisionOf ?revisionOf }
    OPTIONAL { ?structure prov:generatedAtTime ?generatedAt }
  }
}
```

Upit čita samo `meta:` grafove. Svaki red je jedna verzija ili jedno
pokretanje, sa podacima o tome ko ju je napravio, kako i kada.

### CQ2: slaganje dve Q-matrice (apstrahovano)

Ovaj upit je duži, pa je ovde dat samo princip:

1. Za par matrica (A, B) uzmu se sve ćelije (zadatak, kompetencija) koje
   **obe** pokrivaju.
2. Ćelije koje je bilo koja od njih označila kao `ks:Unknown` se izbacuju.
3. Za svaku ćeliju x = 1 ako A ima `ks:requires`, inače 0. Isto važi za y i B.
4. Sabiranjem se dobija `both1`, `both0`, `onlyA` i `onlyB`, a iz toga
   **tačnost** (udeo jednakih ćelija) i **Cohenova kappa** (slaganje
   korigovano za slučajnost).

Primer rezultata na primeru T1:

| A | B | ćelija | tačnost | kappa |
|---|---|---|---|---|
| ekspert v2 | LLM r1 | 12 | 0.917 | 0.824 |
| LLM r1 | LLM r2 | 12 | 0.833 | 0.657 |
| ekspert v1 | LLM r1 | 11 (jedna nepoznata) | 0.909 | 0.814 |

### CQ3: razlike u preduslovima

```sparql
SELECT ?a ?b ?onlyIn ?from ?to
WHERE {
  VALUES (?a ?b) { (struct:pr-query-T1 struct:pr-iita-T1) }
  GRAPH ?metaA { ?a ks:closureGraph ?closureA }
  GRAPH ?metaB { ?b ks:closureGraph ?closureB }
  { GRAPH ?closureA { ?from ks:prerequisiteOf ?to }
    FILTER NOT EXISTS { GRAPH ?closureB { ?from ks:prerequisiteOf ?to } }
    BIND("A" AS ?onlyIn) }
  UNION
  { GRAPH ?closureB { ?from ks:prerequisiteOf ?to }
    FILTER NOT EXISTS { GRAPH ?closureA { ?from ks:prerequisiteOf ?to } }
    BIND("B" AS ?onlyIn) }
}
```

Upit poredi **zatvorenja**, a ne veze onako kako ih je izvor naveo. Ako jedan
izvor neku vezu navodi direktno, a drugi je samo implicira, to se ne računa
kao razlika.

### CQ4: lanac porekla

```sparql
SELECT DISTINCT ?ancestor ?type
WHERE {
  struct:pr-derived-T1 prov:wasDerivedFrom+ ?ancestor .
  OPTIONAL { GRAPH ?meta { ?ancestor a ?type } }
}
```

Putanja `prov:wasDerivedFrom+` namerno ide preko svih grafova, jer je svaka
karika lanca u `meta:` grafu druge strukture.

### CQ5: strukture iz istih podataka

```sparql
SELECT DISTINCT ?dataset ?structure ?type ?derivation
WHERE {
  GRAPH ?datasetMeta { ?dataset a ks:ResponseDataset }
  ?structure prov:wasDerivedFrom+ ?dataset .
  GRAPH ?meta { ?structure a ?type }
  BIND(IF(EXISTS { ?structure prov:wasDerivedFrom ?dataset }, "direct", "indirect") AS ?derivation)
}
```

Za svaki skup odgovora upit vraća sve strukture izvedene iz njega:

- **direktno:** npr. IITA ili kst-transformer,
- **indirektno:** npr. prostor znanja izračunat iz IITA rezultata.

### CQ6: Learning Commons (apstrahovano)

1. Iz `ks:CompetencyMapping` između šeme grupe i Learning Commons šeme uzme se
   svaki par *kompetencija grupe → odgovarajuća LC kompetencija* (bilo koja
   SKOS veza).
2. Za tu LC kompetenciju se u LC relaciji preduslova traže veze u oba smera:
   *preduslov je za* i *ima preduslov*.
3. Ako je i druga LC kompetencija preslikana na kompetenciju grupe, ona se
   ispisuje. Tako se LC veza vidi u terminima grupe.

### CQ7: izvoz Q-matrice

```sparql
SELECT ?item ?competency ?value
WHERE {
  VALUES ?structure { struct:qm-expert-T1-v1 }
  GRAPH ?structure { ?structure ks:coversItem ?item ; ks:coversCompetency ?competency }
  OPTIONAL { GRAPH ?structure { ?item ks:requires ?competency } BIND(1 AS ?required) }
  OPTIONAL { GRAPH ?structure { ?e ks:item ?item ; ks:competency ?competency ; ks:value ks:Unknown }
             BIND(1 AS ?unknown) }
  BIND(IF(BOUND(?unknown), "NA", IF(BOUND(?required), "1", "0")) AS ?value)
}
```

Upit vraća celu matricu u dugom obliku, jedan red po ćeliji, sa vrednostima
`1`, `0` ili `NA`. `NA` je oznaka za nepoznato koju R razume. Pretvaranje u
široku tabelu i dodavanje porekla biće posao alata za izvoz (T11).

---

## 6. Grana `feature/qmatrix-ingest` (nije spojena)

Grana ima jedan Stefanov commit: **priprema ekspertskih i LLM Q-matrica za
uvoz**. To je prvi korak prijema podataka (T4/T5).

### Tok

```text
  expert.csv  ───────────┐
  (sama matrica)         │      python -m ingest.qmatrix_csv       proveren paket
                         ├──►  1. provera CSV-a i metapodataka ──►  expert-package.json
  expert.metadata.json ──┘     2. preslikavanje oznaka → id-jevi    (JSON, šema v0.1)
  (sve ostalo: zadaci,         3. zajednička provera šeme v0.1
   kompetencije, poreklo)
                                                                         │
                                                         (nije urađeno)  ▼
                                                         RDF po modelu iz §4 → Virtuoso
```

### Ulaz 1: CSV sa samom matricom

```csv
zadatak,K1,K2
Zadatak 1,x,-
Zadatak 2,x,x
Zadatak 3,x,?
```

- Prva kolona sadrži oznake zadataka onako kako ih je izvor napisao. Ostale
  kolone su kompetencije.
- Značenje svakog zapisa se navodi eksplicitno, npr. `{"x": 1, "-": 0, "?": null}`.
  `null` znači nepoznato.

### Ulaz 2: JSON sa pratećim podacima

| Polje | Šta sadrži |
|---|---|
| `csv` | naziv prve kolone, separator i značenje vrednosti |
| `structure` | id matrice, test, šema kompetencija, `version` ili `run`, `revision_of` |
| `items` | lokalni id, oznaka iz izvora (`"Zadatak 1"` → `z1`) i tekst zadatka |
| `competencies` | lokalni id, oznaka iz izvora (`"K1"` → `sabiranje`), naziv i opis |
| `provenance` | `origin_type` (expert / llm), agenti (za LLM obavezno sa `version`), plan (za LLM obavezno tekst prompta), parametri, ulazi, `generated_at` |
| `cell_annotations` | opciono: pouzdanost i obrazloženje po ćeliji |

### Izlaz: paket v0.1

Paket sadrži sve iz metapodataka, matricu kao niz nizova (`1` / `0` /
`null`) i blok `package` koji program sam pravi:

```json
{
  "schema_version": "0.1",
  "package": {
    "created_at": "2026-11-22T17:01:39Z",
    "producer": "qmatrix-csv-importer 0.1.0",
    "source_file": { "name": "llm.csv", "sha256": "6aa1879a…" },
    "transformations": ["Mapped CSV row/column source_label values to declared local IDs; …"]
  },
  "structure": { "id": "qm-demo-csv-llm-r1", "type": "q_matrix", "run": "r1", … },
  "items": [ … ], "competencies": [ … ],
  "matrix": [[1, 0], [1, 0], [1, 1]],
  "provenance": { "origin_type": "llm", "agents": [ … ], "plan": { … }, … },
  "cell_annotations": [ … ]
}
```

Razlikuju se dve vrste porekla:

- `package` opisuje **pripremu paketa**: kada, kojim alatom i iz kog tačnog
  fajla.
- `provenance` opisuje **prvobitni nastanak matrice**: ko ju je napravio i
  kako.

### Pravila čitača

Čitač je namerno strog:

- Ne pogađa identifikatore, značenje praznih ćelija ni model iz imena fajla.
- Ne skida razmake i ne preskače neispravne redove.
- Nepoznata vrednost, duplikat, nedostajući zadatak ili kolona višak dovode do
  greške koja kaže gde je problem.
- Kad prijem ne uspe, postojeći izlazni fajl ostaje netaknut.

### Šta grana sadrži

- Šema paketa i validator v0.1 (`ingest/contracts/qmatrix_v0_1/`). To je
  Danilov predlog, preuzet bez izmena i još nepotvrđen.
- Dva primera sa izmišljenim podacima (ekspertski i LLM) i unittest testovi.

**Još nije urađeno:** pretvaranje paketa u RDF po modelu iz §4 i upis u
Virtuoso.

---

## 7. Evaluacija

Strukture se mogu oceniti na tri načina:

1. prema referentnoj strukturi (baseline, ground truth),
2. međusobnim slaganjem izvora, kada referentne strukture nema,
3. slaganjem sa odgovorima učenika.

Od mogućih mera izdvojeno je sedam. Izbor pokriva sva tri načina, odgovara
glavnim pitanjima projekta (ekspert naspram LLM-a, čovek naspram mašine) i
većinom se oslanja na ono što već postoji u upitima ili na platformi.

| # | Mera | Način | Na šta se primenjuje | Stanje |
|---|---|---|---|---|
| 1 | Preciznost, odziv, F1 | prema baseline-u | veze preduslova, ćelije Q-matrice | CQ3 već daje višak i promašene veze; ostaje prebrojavanje |
| 2 | Tačnost po ćelijama | prema baseline-u ili par izvora | Q-matrice | urađeno u CQ2 |
| 3 | Cohenova kappa | par izvora | Q-matrice, veze preduslova | urađeno u CQ2 (za Q-matrice) |
| 4 | Fleissova kappa / Krippendorffova alfa | više izvora | Q-matrice, npr. više pokretanja LLM-a | nije urađeno |
| 5 | Gamma indeks i VC | odgovori učenika | relacije preduslova | platforma, `kst.validate` |
| 6 | DI i DA | odgovori učenika | strukture i prostori znanja | platforma, `kst.validate` |
| 7 | BLIM: likelihood, AIC, BIC | odgovori učenika | strukture i prostori znanja | platforma, `pks.blim` |

Šta svaka mera pokazuje:

1. **Preciznost, odziv i F1:**
   - Preciznost je udeo veza koje su tačne.
   - Odziv je udeo referentnih veza koje su pronađene.
   - F1 ih spaja u jedan broj.
   - Za relacije preduslova porede se zatvorenja, kao u CQ3.
2. **Tačnost po ćelijama:** udeo ćelija Q-matrice u kojima se dve matrice
   slažu. Ne koriguje se za slučajno slaganje, pa je dovoljna samo za prvi
   pogled.
3. **Cohenova kappa:** slaganje dva izvora korigovano za slučajnost. Ovo je
   osnovna mera za poređenje eksperta i LLM-a.
4. **Fleissova kappa / Krippendorffova alfa:** isto kao kappa, ali za više od
   dva izvora odjednom. Meri koliko je LLM stabilan kroz ponovljena
   pokretanja (`ks:runLabel`), modele i promptove.
5. **Gamma i VC:** koliko često odgovori učenika poštuju, odnosno krše, date
   veze preduslova.
6. **DI i DA:**
   - DI je prosečna udaljenost obrazaca odgovora od najbližeg stanja znanja.
   - DA poredi tu udaljenost sa očekivanom, pa su strukture različite veličine
     uporedive.
7. **BLIM:** fituje probabilistički model nad strukturom i poredi strukture
   preko AIC i BIC. Na malim testovima model može biti zasićen, pa su tada
   pouzdanije mere 5 i 6 (vidi `platform/docs/decisions.md`).

Pravila za sve mere:

- Nepoznate ćelije (`ks:Unknown`) se izbacuju i nikad se ne broje kao 0.
- Porede se samo ćelije i veze iz zajedničkog opsega dve strukture.

---

## 8. Šta sledi

Po zadacima iz README-a:

- **T5:** pretvaranje paketa u RDF i upis u graf.
- **T8:** uvoz pravih podataka grupe.
- **T7:** Learning Commons osnova i preslikavanje kompetencija.
- **T9:** strukture izvedene iz podataka (IITA, kst-transformer).
- **T11:** izvoz za R i Python pakete.
- **T12:** povezivanje svega u platformu.
- **T13 i T14:** demonstracija i izveštaj.
