# Pregled urađenog posla 2

Nastavak [prvog pregleda](pregled-rada-1.md) (stanje 23.11.2026). Ovde je
opisano šta je urađeno do 7.12.2026. Detalji su u README fajlovima i u
[docs/decisions.md](decisions.md) (unosi od 6. decembra).

**Sadržaj**

1. [Ukratko](#1-ukratko)
2. [Paket `ksgraph`](#2-paket-ksgraph)
3. [Provera pravila modela](#3-provera-pravila-modela)
4. [KST platforma ↔ graf](#4-kst-platforma--graf)
5. [Jedan oblik Q-matrice](#5-jedan-oblik-q-matrice)
6. [Mere poređenja (T2)](#6-mere-poređenja-t2)
7. [Upiti: šta je novo](#7-upiti-šta-je-novo)
8. [Priprema Q-matrica (`ingest/`)](#8-priprema-q-matrica-ingest)
9. [Prvi pravi par: Tatsuoka (1992) i GPT-6 Sol](#9-prvi-pravi-par-tatsuoka-1992-i-gpt-6-sol)
10. [Evaluacija: novo stanje](#10-evaluacija-novo-stanje)
11. [Testovi i provera na Virtuosu](#11-testovi-i-provera-na-virtuosu)
12. [Šta sledi](#12-šta-sledi)

---

## 1. Ukratko

- **U `main` su spojena četiri PR-a (#3–#6, Danilo, 6.12.):**
  - Python paket `ksgraph`, zajednički kod za sve alate.
  - Uvoz rezultata KST platforme u graf i izvoz struktura nazad.
  - Jedan oblik Q-matrice između paketa, grafa i izvoza za CDM pakete.
  - Mere za poređenje struktura (T2), uz SPARQL upit za slaganje relacija
    (T10).
- **Spojena je i grana `feature/qmatrix-ingest` (Stefan, 7.12.):**
  - Priprema Q-matrica (CSV + JSON → proveren paket v0.1) je sada na `main`.
  - Dodata je provera da paket može da se pretvori u RDF i test predaje kroz
    graf.
  - Stigao je **prvi pravi par Q-matrica**: objavljena ekspertska matrica
    (Tatsuoka, 1992) i matrica koju je za isti test napravio GPT-6 Sol.
- **Testovi:** do sada je testove imala samo platforma, a deo za graf ih nije
  imao. Sada ih je 169 i još 32 podtesta (`ksgraph` i `ingest`). Ne traže
  ni Docker ni Virtuoso.
- **Bez izmena:** platforma (`platform/`) i model podataka (`ontology/ks.ttl`).
  Graf koristi platformu i pripremu Q-matrica samo preko njihovih izlaza
  (JSON), kroz adaptere na strani grafa.
- **Još prazno:** `data/`. Paketi postoje, ali još nisu upisani u graf, pa
  `store.toml` i dalje sadrži samo ontologiju i ručno napisan primer.

---

## 2. Paket `ksgraph`

Do sada su alati u `tools/` bili samostalne skripte. Sada je zajednički kod u
paketu [`ksgraph/`](../ksgraph/), a alati su samo tanki omotači oko njega, sa
istim porukama i izlaznim kodovima kao ranije. Razlog: konverteri koji
pretvaraju izvorne podatke u TriG moraju da vide tačno ono što bi `rebuild`
učitao, da bi nove podatke proverili zajedno sa postojećim pre upisa.

### Arhitektura

```text
U GRAF
  paket Q-matrice v0.1 ──► qmatrix.from_package ──┐
  (ingest/)                                        ├─► content     sadržaj (+ zatvorenje)
  pokretanje platforme ──► platform_run ───────────┘   provenance  meta: graf
  (run.json + spec.json)                                   │
                                                           ▼
                                   checks: pravila modela, zajedno sa svim
                                   postojećim fajlovima iz store.toml (store)
                                                           │
                                                           ▼
                                   trig ──► fajl .trig ──► store.toml ──► kg.py rebuild ──► Virtuoso

IZ GRAFA (iz fajlova preko rdflib-a ili iz Virtuosa, --store)
  qmatrix.from_graph (CQ7) ──► tools/export.py  ──► široki CSV za CDM pakete + .provenance.ttl
  export (queries/export/) ──► tools/export.py  ──► JSON za KST platformu (+ hash sadržaja)
  compare ───────────────────► tools/compare.py ──► mere poređenja
```

### Moduli

| Modul | Šta radi |
|---|---|
| `store.py` | čita `store.toml` i sve RDF fajlove u jedan rdflib `Dataset`, bez Virtuosa |
| `checks.py` | pravila modela koja SPARQL skladište samo ne proverava (§3) |
| `iris.py` | IRI obrasci modela (`iris.item("T1", "z1")`...) i provera lokalnih id-jeva; privremena osnova `https://example.org/` postoji samo ovde |
| `provenance.py` | `Structure` + `Provenance` → `meta:` graf; `Provenance.from_package` čita blok porekla iz paketa v0.1 |
| `content.py` | sadržajni grafovi: test sa zadacima, Q-matrica, relacija preduslova sa zatvorenjem, prostor znanja |
| `qmatrix.py` | jedan oblik Q-matrice (§5) |
| `trig.py` | piše TriG koji je bajt po bajt isti pri svakom ponovnom generisanju |
| `platform_run.py` | pretvara pokretanje KST platforme u TriG (§4) |
| `export.py` | izvozi relaciju ili prostor znanja u obliku koji platforma čita, sa hash-om |
| `compare.py` | mere za poređenje struktura (§6) |

Svaka vrsta greške ima svoj izuzetak (`StoreFileError`, `ProvenanceError`,
`ContentError`, `RunError`, `ExportError`, `QMatrixError`, `CompareError`,
`IdError`), a poruka kaže koji fajl ili koje polje je problem.

### Dve važne odluke

- **Jedan oblik porekla za sve izvore.** Svi `meta:` grafovi se pišu jednom
  funkcijom (`provenance.meta_graph`), iz zapisa koji ima isti oblik kao blok
  `provenance` u paketu v0.1: aktivnost, agenti, plan, parametri, ulazi i
  vreme. Ekspertski i LLM paketi, pokretanja platforme i kasniji izvori samo
  popunjavaju taj zapis. Četiri `meta:` grafa iz `model-example.trig` (LLM,
  revizija eksperta, IITA, transformacija) se grade iz koda i moraju biti
  izomorfni ručno napisanim. Ništa se ne pogađa: parametar bez vrednosti ili
  vreme bez vremenske zone je greška.
- **Deterministički TriG.** Generisani fajlovi se commit-uju, pa isti podaci
  moraju dati iste bajtove. Inače bi svako ponovno generisanje bilo diff.
  rdflib piše grafove redom koji zavisi od `PYTHONHASHSEED`, pa `trig.py`
  serijalizuje svaki graf posebno, redom po IRI-ju. Id-jevi praznih čvorova se
  izvode iz id-a strukture (`_:qm-1.association`).

Više: [ksgraph/README.md](../ksgraph/README.md).

---

## 3. Provera pravila modela

`tools/check_rdf.py` je ranije proveravao samo zatvorenja i opsege. Pošto će
podaci dolaziti iz više konvertera i od više ljudi, a Virtuoso prima bilo šta,
[`ksgraph/checks.py`](../ksgraph/checks.py) sada proverava sedam pravila:

| Pravilo | Šta mora da važi |
|---|---|
| closure | graf zatvorenja je tačno tranzitivno zatvorenje veza iz sadržajnog grafa, bez refleksivnih veza |
| scope | `ks:requires`, `ks:prerequisiteOf` i `ks:QEntry` ostaju u deklarisanom opsegu |
| metadata | svaki `struct:S` ima `meta:S` sa tačno jednim tipom strukture i jednom aktivnošću; relacija navodi `closure:S` |
| members | pokriveni zadaci pripadaju testu, a pokrivene kompetencije šemi |
| cells | najviše jedan `ks:QEntry` po ćeliji; `ks:Required` tačno kad postoji `ks:requires`; pouzdanost je između 0 i 1 |
| revisions | `prov:wasRevisionOf` pokazuje na strukturu istog tipa, testa i šeme, uz `prov:wasDerivedFrom` |
| shared | zadaci, kompetencije, agenti, planovi i izvori su opisani isto u svakom grafu koji ih opisuje („isti IRI uvek znači isto“) |

Provere rade nad fajlovima iz `store.toml`, a ne nad Virtuosom. Zato rade bez
Dockera, a konverter može da proveri nove podatke zajedno sa postojećim pre
nego što ih upiše. Za svako pravilo postoji test u kome se mali ispravan
primer pokvari na jednom mestu i pravilo mora da se aktivira.

---

## 4. KST platforma ↔ graf

Platforma ostaje nezavisna od grafa i nije menjana. Granica je JSON u oba
smera, a adapter je na strani grafa.

```text
  platform/ (bez izmena)                           ksgraph (strana grafa)
  ┌────────────────────────┐   run.json + spec.json  ┌─────────────────────────────────┐
  │ run_analysis(...)      │ ──────────────────────► │ platform_run                    │
  │ AnalysisRun.to_dict()  │                         │ 1. hash fajla sa odgovorima     │
  └────────────────────────┘                         │ 2. hash ulazne relacije u grafu │──► <id>.trig
             ▲                                       │ 3. pravila modela (checks)      │
             │  relation.json / space.json + hash    └─────────────────────────────────┘
             └──────────────── tools/export.py ◄── graf (fajlovi ili Virtuoso)
```

### Iz platforme u graf

- `AnalysisRun` iz platforme se sačuva kao JSON (`tools/platform_run.py` to
  radi u Docker slici platforme).
- Pored njega stoji spec fajl sa onim što pokretanje ne zna: id i naziv
  strukture, test i fajl sa odgovorima (ili ulazna relacija):

  ```json
  {
    "lang": "en",
    "structure": {"id": "pr-chain-iita-v2", "label": "IITA, corrected (DAKS iita, v = 2), simulated chain"},
    "test": {"id": "chain-sim", "label": "Simulated test: chain a → b → c, item d independent"},
    "responses": {"id": "responses-chain-sim", "file": "examples/platform/data/chain.csv", "label": "..."}
  }
  ```
- `python -m ksgraph.platform_run *.run.json --out-dir DIR` piše jedan TriG
  po pokretanju: test, sadržaj, zatvorenje i metapodatke.

Ništa se ne uzima na veru:
- Fajl sa odgovorima mora imati hash koji je pokretanje zabeležilo i stavke
  pokretanja kao kolone.
- Ulazna relacija (za `kst.space`) mora biti u grafu sa zabeleženim hash-om.
- Ako bilo šta ne prođe, ne piše se nijedan fajl.

Podržane su samo navedene analize, a ostale se odbijaju umesto da se pogađa:

| Analiza | Struktura u grafu | Aktivnost | Kome se pripisuje |
|---|---|---|---|
| `daks.iita` | `ks:PrerequisiteRelation` | `ks:DataDrivenDerivation` | paketu DAKS |
| `kst.space` | `ks:KnowledgeSpace` | `ks:Transformation` | nikome (proračun) |

Agenti nose tačnu verziju u svom IRI-ju (`agent:r-daks-2.1.3`,
`agent:r-4.4.2`), jer isti IRI uvek mora da znači isto, pa je nova verzija
novi agent. Rezultati fita (`kst.validate`, `pks.blim`) za sada ne ulaze u
graf, jer model nema klasu za njih.

### Iz grafa u platformu

`python tools/export.py pr-iita-T1 --out relation.json` (uz `--store` čita
iz Virtuosa) izvozi relaciju (`items`, `pairs`) ili prostor (`items`,
`states`) u obliku koji platforma čita. Uz to se dobija hash sadržaja
izračunat isto kao na platformi. Tako se kružni put „uvoz → izvoz → paket bez
promene“ (T11) proverava poređenjem hash-eva.

Test `test_platform_contract.py` uvozi kod platforme i proverava polja i
hash-eve na koje se konverzija oslanja, pa se promena na bilo kojoj strani
vidi kao pao test.

---

## 5. Jedan oblik Q-matrice

Q-matrice stižu kao paketi v0.1 (iz `ingest/`), čuvaju se u grafu po modelu i
koriste se za poređenje i izvoz. Sve to radi preko jednog oblika, `QMatrix`
iz [`ksgraph/qmatrix.py`](../ksgraph/qmatrix.py): id strukture, testa i šeme,
id-jevi zadataka i kompetencija i ćelije `1` / `0` / `None` (nepoznato).

```text
 paket v0.1 ──from_package──┐                     ┌──► to_csv ──► široki CSV za CDM pakete
 graf (CQ7) ──from_graph────┼──► QMatrix ─────────┤
 CSV ─────────from_csv──────┘                     ├──► compare (tačnost, kappa...)
                                                  └──► content.q_matrix_graph + provenance.meta_graph ──► graf
```

- **Spojnica (seam).** Rađeno je pre nego što je grana `qmatrix-ingest`
  spojena, pa kod pretpostavlja format paketa v0.1. Ako se format promeni,
  menja se jedna funkcija, a testovi pokazuju koja pretpostavka je pukla.
  Pretpostavke su se potvrdile kad je grana spojena: paketi iz `ingest/`
  prolaze kroz graf bez izmena (§8).
- **Testirano na modelu.** Dva paketa v0.1 sa Q-matricama iz
  `model-example.trig` daju grafove izomorfne ručno napisanim, a iz grafa se
  čitaju nazad iste matrice.
- **Graf se čita upitom CQ7**, pa „izvoz Q-matrice“ ima jednu definiciju.
- **Redosled:** graf ne pamti redosled iz izvornog fajla, pa se redovi i
  kolone vraćaju po id-u. Poređenje ne zavisi od redosleda (`same_as`).
- **Strože od paketa v0.1:** dve anotacije za istu ćeliju, ili anotacija bez
  pouzdanosti i obrazloženja, su greška.
- **Izvoz za CDM:**

  ```bash
  python tools/export.py qm-expert-T1-v2 --out qm.csv   # qm.csv + qm.provenance.ttl
  ```

  Rezultat je široki 0/1 CSV (`item,<kompetencija>,...`), a pored njega je
  `meta:` graf strukture kao poreklo. CDM paketima treba svaka ćelija, pa
  nepoznata ćelija zaustavlja izvoz, osim ako se traži `--unknown NA`.

---

## 6. Mere poređenja (T2)

Sve mere iz README-a (pristupi A i B) su definisane na jednom mestu,
[`ksgraph/compare.py`](../ksgraph/compare.py), a iz komandne linije se
pokreću preko `tools/compare.py`. Definicije prate alate koje grupa već
koristi (kst-transformer, R paket `Qval`), da bi brojevi bili uporedivi sa
ranijim rezultatima.

### Relacije preduslova: tri moda

| Mod | Šta se poredi | Kada |
|---|---|---|
| `closure` (podrazumevano) | zatvorenje kandidata sa zatvorenjem reference, tj. ono što svaka struktura implicira | najpravednije poređenje |
| `hasse` | kandidat onako kako je naveden, sa direktnim vezama reference; tačna ali suvišna veza je greška | kada su bitne samo direktne veze |
| `lenient` | kao u kst-transformer-u: veza koju referenca implicira je tačna, a promašaj je samo direktna veza reference | poređenje sa rezultatima kst-transformer-a |

Mere su TP/FP/FN/TN, preciznost, odziv, F1, Hamming (i normalizovan),
Jaccard i SHD. Kod SHD je obrnuta veza jedna greška, a kod Hamminga dve.

### Q-matrice

Porede se tačnost po ćelijama (QRR), TPR i TNR, stopa preopisanih i
nedovoljno opisanih ćelija (OSR, USR), udeo potpuno tačnih redova (VRR),
Cohenova kappa (ista formula kao CQ2) i Fleissova kappa za više izvora
odjednom. Nepoznate ćelije se izbacuju, ali se prebrojavaju.

### Prostori znanja i ostalo

- Za prostore znanja: preciznost i odziv stanja, simetrična razlika i
  prosečna udaljenost do najbližeg stanja.
- Matrica izvor × izvor za bilo koju meru.
- Strukture nad različitim zadacima ili kompetencijama se ne porede. Prvo
  treba mapiranje, a ono je poseban korak sa svojim poreklom.

### Upotreba

```bash
python tools/compare.py pr-query-T1 pr-iita-T1 pr-transformer-T1                  # svaki prema prvom
python tools/compare.py pr-query-T1 pr-iita-T1 --mode lenient
python tools/compare.py qm-expert-T1-v2 qm-llm-T1-r1 qm-llm-T1-r2 --pairwise kappa  # izvor × izvor
python tools/compare.py qm-llm-T1-r1 qm-llm-T1-r2 --fleiss
```

Sve radi i nad Virtuosom (`--store`) i daje iste brojeve kao nad fajlovima.
Brojevi na ručno napisanom primeru:

| Poređenje | Rezultat |
|---|---|
| QUERY (ekspert) prema IITA, relacije, `closure` | preciznost 1,0; odziv 0,8; F1 0,889; SHD 1 |
| QUERY prema kst-transformer-u, relacije, `closure` | preciznost 0,833; odziv 1,0; F1 0,909; SHD 1 |
| ekspert v2 prema LLM r1, Q-matrice | tačnost 0,917; kappa 0,824 |
| LLM r1 prema LLM r2, Q-matrice | kappa 0,657 |

Python i SPARQL (CQ2, `cq3-prerequisite-agreement.rq`) daju iste brojeve.

---

## 7. Upiti: šta je novo

| Fajl | Šta |
|---|---|
| `queries/cq3-prerequisite-agreement.rq` | **novo:** CQ3 u brojevima, odnosno mere za relacije u `closure` modu direktno u SPARQL-u |
| `queries/cq3-prerequisite-differences.rq` | **ispravljeno:** radi isto na Virtuosu i na drugim SPARQL engine-ima |
| `queries/export/relation.rq`, `space.rq` | **novo:** izvoz relacije ili prostora u obliku koji platforma čita |

Sada ima 8 CQ upita (CQ1–CQ7 i CQ3-agreement) i 2 upita za izvoz.

### CQ3-agreement (apstrahovano)

Za par relacija (A je referenca, B je kandidat), upit nad sačuvanim
zatvorenjima broji:
- `linksA` i `linksB`: koliko veza implicira A, odnosno B,
- `both`: koliko veza implicira i A i B,
- `n`: broj zadataka ili kompetencija.

Iz toga računa:
- preciznost = both / linksB,
- odziv = both / linksA,
- F1 = 2·both / (linksA + linksB),
- Jaccard,
- Hamming = linksA + linksB − 2·both, i normalizovan sa n(n−1).

Svako brojanje je poseban podupit, da bi rezultat bio 0 a ne prazan kad nema
šta da se broji. Svaka mera je jedan izraz, jer Virtuoso ostavlja `BIND`
prazan kad koristi promenljivu iz prethodnog `BIND`-a.

### Ispravka CQ3 (razlike)

Novi test `ksgraph/tests/test_cq_offline.py` pokreće sve CQ upite preko
rdflib-a, kao drugog SPARQL engine-a, i poredi ih sa istim očekivanim CSV-ovima
koje `tools/cq.py` koristi na Virtuosu. Tako je nađena greška: stari CQ3 je
koristio `?closureB` unutar `UNION` grane, a vezivao ga je van nje. Virtuoso to
dozvoljava i vraća 3 reda. Standardni SPARQL ne dozvoljava, pa rdflib vraća
0 redova. Sada svaka grana sama vezuje oba zatvorenja:

```sparql
{
  GRAPH ?metaA { ?a ks:closureGraph ?closureA }
  GRAPH ?metaB { ?b ks:closureGraph ?closureB }
  GRAPH ?closureA { ?from ks:prerequisiteOf ?to }
  FILTER NOT EXISTS { GRAPH ?closureB { ?from ks:prerequisiteOf ?to } }
  BIND("A" AS ?onlyIn)
}
UNION
{ ... isto, sa zamenjenim A i B ... }
```

Ovo ponašanje Virtuosa je zapisano u [infra/README.md](../infra/README.md).

---

## 8. Priprema Q-matrica (`ingest/`)

Stefanova grana `feature/qmatrix-ingest` je 7.12. spojena u `main`. Prvi
pregled je opisao njen prvi commit (CSV + JSON → proveren paket v0.1). Na
`main` su ušla tri commit-a:

| Commit | Šta |
|---|---|
| `25459a0` | priprema CSV-a u paket v0.1 (opisano u prvom pregledu) |
| `e1fd76b` | provera da paket može u RDF i test predaje kroz graf |
| `5b8ee7b` | prvi pravi par Q-matrica: Tatsuoka (1992) i GPT-6 Sol (§9) |

Pre spajanja je u granu bio spojen `main`, pa je grana radila nad `ksgraph`
kodom.

### Ceo put Q-matrice, sada na `main`

```text
  ingest/ (Stefan)                                     ksgraph (Danilo)
  ─────────────────────────────────────────────        ─────────────────────────────────────────
  CSV + metadata.json                                  from_package ─► QMatrix
        │                                              content.q_matrix_graph  (sadržaj)
        ▼                                              provenance.meta_graph   (poreklo)
  ingest.qmatrix_csv                                   checks                  (pravila modela)
  1. provera CSV-a i metapodataka                            │
  2. zajednička šema v0.1                                    ▼
  3. NOVO: provera za RDF ──────► paket v0.1 ──────►   TriG ──► data/ ──► Virtuoso
                                  (JSON)                     (alat još ne postoji)
```

### Šta je dodato

- **Provera kompatibilnosti sa RDF-om** (`_check_rdf_compatibility`). Radi
  posle zajedničke provere v0.1, a pre pisanja paketa. Proverava pravila koja
  graf zahteva, a šema v0.1 ne:
  - najviše jedna anotacija po ćeliji,
  - anotacija mora imati pouzdanost ili obrazloženje,
  - ako je poznato, vreme nastanka mora imati vremensku zonu (`Z` ili
    `+01:00`).

  Ovo su upravo pravila iz `ksgraph`-a (§2, §5), pa greška izlazi već pri
  pripremi, a ne tek pri prijemu.
- **Test predaje** (`ksgraph/tests/test_qmatrix_ingest.py`). Za oba demo
  primera (ekspert i LLM) test radi ceo put:
  1. CSV → paket preko pravog CLI-ja,
  2. paket → `QMatrix` → sadržajni i `meta:` graf,
  3. dodaje test i šemu kompetencija,
  4. sve prolazi `checks` bez ijedne greške,
  5. iz grafa se čita ista matrica, uključujući nepoznatu ćeliju,
  6. matrica je pripisana pravom agentu (`expert-demo-01`, `llm-demo-01`).

  Test radi bez Virtuosa.
- Korenski `requirements.txt` sada uključuje i `ingest/requirements.txt`
  (`jsonschema`).

### Šta još nedostaje

- Alat koji paket Q-matrice zapiše kao TriG u `data/` i doda ga u
  `store.toml`. Sve funkcije postoje, ali ih za sada spaja samo test. Jezik
  oznaka treba zadati spolja (npr. `--lang`), jer ga paket v0.1 nema.
- Podaci grupe. Postoje dva izmišljena primera i jedan pravi, objavljeni
  par (§9), ali nijedan još nije u grafu.

### Otvorena pitanja (iz `ingest/README.md` i `uradjen_posao.md`)

1. Koji ekspertski i AI fajlovi grupe postoje i za koji domen?
2. Koriste li ekspert i LLM isti test i istu listu kompetencija? Ako ne,
   potrebno je zasebno mapiranje. Tatsuoka par koristi istu listu (§9).
3. Da li obe strane prihvataju paket v0.1 kao konačan ugovor, i da li id
   agenta treba da sadrži tačnu verziju modela?
4. Learning Commons je sledeća faza i treba mu poseban tip paketa.

---

## 9. Prvi pravi par: Tatsuoka (1992) i GPT-6 Sol

U `examples/ingest/qmatrix/tatsuoka-1992/` je prvi par Q-matrica koji nije
izmišljen. To je poznat test **sabiranja razlomaka**: 19 zadataka i 9
atributa (`A1`–`A9`). Obe matrice koriste iste identifikatore testa,
zadataka i kompetencija, pa se porede direktno, bez mapiranja.

| | Ekspertska matrica | AI matrica |
|---|---|---|
| Izvor | Tabela 2 iz izveštaja ETS RR-92-38 (K. K. Tatsuoka i M. M. Tatsuoka, 1992) | odgovor modela na prompt sa istim zadacima i opisima atributa |
| Agent | dve osobe (`kind: person`) | GPT-6 Sol (`gpt-6-sol`), softverski agent |
| Plan | stručna analiza zadataka iz izveštaja | tekst prompta, sačuvan ceo |
| Ulazi | Tabela 2 i Dodatak I izveštaja: URL do strane PDF-a, uz SHA-256 PDF-a | izvorni zapis porekla (`ai-qmatrica-provenijencija.json`) |
| Vreme i parametri | nepoznati (`null`) | nepoznati (`null`) |
| Id strukture | `tatsuoka-1992-q-table2-items01-19` | `tatsuoka-1992-q-llm-r1` (`run: r1`) |

Nekoliko stvari je urađeno pažljivo:
- **Ekspertska matrica je preneta iz objavljene tabele.** U originalu su
  zadaci kolone, a u CSV-u redovi. Izrazi zadataka su iz Dodatka I, pa
  `2 (8/6)` znači mešoviti broj, a ne množenje.
- **Poreklo AI matrice je zapisano onako kako jeste.** Izvorni zapis čuva
  prompt i stanje pre nego što je korisnik naknadno naveo model. Nepoznato
  vreme i parametri ostaju nepoznati, a ne izmišljaju se.
- **Bajtovi izvornih fajlova su stabilni.** `.gitattributes` drži `eol=lf` za
  CSV-ove i zapis porekla, jer paket pamti njihov SHA-256.
- **Paketi su provereni kroz graf.** Generisani paketi su lokalno pretvoreni u
  RDF postojećim `ksgraph` funkcijama, a čitanje iz grafa je vratilo iste
  vrednosti.

### Rezultat poređenja

`generated/differences.csv` navodi svih 16 ćelija u kojima se matrice
razlikuju. Brojevi iz README-a primera, ponovo izračunati sa
`ksgraph.compare` (ekspert je referenca):

| Mera | Rezultat |
|---|---:|
| Upoređene ćelije | 171 (19 × 9), nijedna nepoznata |
| Tačnost (QRR) | 0,906 (155 poklapanja) |
| Ekspert 1, AI 0 (nedovoljno opisano) | 10 (USR 0,058) |
| Ekspert 0, AI 1 (preopisano) | 6 (OSR 0,035) |
| TPR / TNR | 0,857 / 0,941 |
| Zadaci sa potpuno istim redom (VRR) | 9 od 19 (0,474) |
| Cohenova kappa | 0,805 |

Najviše razlika je kod atributa:
- `A4` (pretvaranje nepravilnog razlomka pre svođenja): ekspert ga vidi, a
  AI ga ne vidi, u pet zadataka;
- `A6` (pojednostavljivanje rezultata): pet razlika, u oba smera.

Ovo je prvi rezultat za glavno pitanje projekta, ekspert naspram LLM-a, na
pravim podacima. Važi samo za ovaj test i ovo jedno pokretanje modela.

---

## 10. Evaluacija: novo stanje

Stanje sedam mera izdvojenih u prvom pregledu:

| # | Mera | Stanje 23.11. | Stanje 7.12. |
|---|---|---|---|
| 1 | Preciznost, odziv, F1 | samo osnova (CQ3) | **urađeno**: `compare.py` (tri moda) i `cq3-prerequisite-agreement.rq` |
| 2 | Tačnost po ćelijama | CQ2 | **urađeno**: CQ2 i `compare.py`, uz TPR/TNR, OSR/USR i VRR |
| 3 | Cohenova kappa | CQ2 (Q-matrice) | **urađeno**: CQ2 i `compare.py`, iste vrednosti |
| 4 | Fleissova kappa / Krippendorffova alfa | nije urađeno | Fleiss **urađen** (`--fleiss`); Krippendorff nije |
| 5 | Gamma i VC | platforma | platforma (`kst.validate`); rezultat ne ulazi u graf |
| 6 | DI i DA | platforma | platforma (`kst.validate`); rezultat ne ulazi u graf |
| 7 | BLIM | platforma | platforma (`pks.blim`); rezultat ne ulazi u graf |

Usput su dodati i Hamming, Jaccard i SHD za relacije, kao i mere za prostore
znanja. Nisu urađeni Krippendorffova alfa, konsenzus struktura, intervali
poverenja i poređenje preko nivoa (traži mapiranja).

Mere 1–3 su prvi put primenjene na pravim podacima, na paru Tatsuoka i
GPT-6 Sol (§9): tačnost 0,906, kappa 0,805.

---

## 11. Testovi i provera na Virtuosu

Iz korena repozitorijuma:

```bash
python -m pip install -r requirements.txt
python -m pytest                  # ksgraph/tests (podrazumevano, pytest.ini)
python -m pytest ksgraph ingest   # i testovi pripreme Q-matrica
```

| Deo | Testova | Šta pokrivaju |
|---|---|---|
| `ksgraph/tests` | 151 | pravila modela, IRI-je, poreklo (izomorfno sa primerom), deterministički TriG, kružni put platforma → graf → platforma, ugovor sa platformom, Q-matricu, mere (prema CQ2), sve CQ upite preko rdflib-a, predaju paketa iz `ingest/` kroz graf |
| `ingest/tests` | 18 + 32 podtesta | značenje matrice, nepoznate vrednosti, redosled, poreklo, odbijanje neispravnih izvora, provera za RDF |
| ukupno | 169 + 32 podtesta | sve prolazi na `main` (provereno 7.12.) |

Ni jedan test ne traži Docker ni Virtuoso. Na Virtuosu 7.2.17 (Docker,
Windows 10) prolaze `kg.py selftest`, `kg.py rebuild`, `check_rdf.py` i svih
8 CQ upita (`cq.py`). `compare.py --store` daje iste rezultate kao nad
fajlovima.

### Van repozitorijuma: demo pokretanja platforme

Prema `uradjen_posao.md`, pripremljeno je, ali još nije commit-ovano (ide na
posebnu granu):
- 8 pokretanja platforme (IITA v1, v2 i v3 i prostor znanja nad v2) nad dva
  skupa podataka:
  - `chain`: simulirani lanac a → b → c,
  - `pisa`: iz paketa DAKS, 340 ispitanika i 5 zadataka.
- Hash-evi se poklapaju sa onim što `ksgraph` računa. Pisa IITA v1 i v3 se
  dosta razlikuju (F1 0,615), pa su dobar primer za CQ3.
- Uz to ide `.gitattributes` sa `eol=lf`, jer hash CSV-a zavisi od krajeva
  redova.

---

## 12. Šta sledi

- **Demo pokretanja platforme u graf:** spec fajlovi, konverzija u TriG, unos
  u `store.toml`, novi očekivani rezultati za CQ5 i CQ3 (T9, T12).
- **Alat paket → TriG → `data/`** i upis para Tatsuoka i GPT-6 Sol u graf,
  pa CQ1, CQ2 i CQ7 nad njim (T5, T8).
- **Pravi podaci grupe**, kad se odgovori na otvorena pitanja iz §8 (T8).
- **Više LLM pokretanja** na Tatsuoka testu (r2, r3..., drugi modeli i
  promptovi), za stabilnost LLM-a i Fleissovu kappu.
- **Learning Commons** osnova i mapiranje kompetencija (T7).
- **Preostale mere:** Krippendorffova alfa, konsenzus, intervali poverenja i
  rezultati fita u grafu (T2, pristup C).
- **Izvoz:** izbor ciljnih CDM paketa i način rešavanja nepoznatih ćelija
  pre fitovanja (T11).
- **Sitnica:** oznaka „Status: design phase“ na vrhu README-a više ne
  odgovara stanju projekta.
