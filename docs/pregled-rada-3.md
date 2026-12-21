# Pregled urađenog posla 3

Nastavak [drugog pregleda](pregled-rada-2.md) (stanje 7.12.2026). Ovde je
ukratko opisano šta je urađeno do 21.12.2026. Detalji su u README fajlovima,
u [docs/decisions.md](decisions.md) (unosi od 12. decembra) i u nacrtu
[izveštaja](izvestaj.md).

**Sadržaj**

1. [Ukratko](#1-ukratko)
2. [Podaci u grafu](#2-podaci-u-grafu)
3. [Q-matrice: ekspert i sedam LLM pokretanja](#3-q-matrice-ekspert-i-sedam-llm-pokretanja)
4. [Learning Commons (T7)](#4-learning-commons-t7)
5. [QUERY (T8)](#5-query-t8)
6. [Dve metode nad istim odgovorima (T9)](#6-dve-metode-nad-istim-odgovorima-t9)
7. [Izvoz u R i Python (T11)](#7-izvoz-u-r-i-python-t11)
8. [HTTP API grafa](#8-http-api-grafa)
9. [KST platforma](#9-kst-platforma)
10. [Testovi](#10-testovi)
11. [Stanje zadataka](#11-stanje-zadataka)
12. [Šta sledi](#12-šta-sledi)

---

## 1. Ukratko

- **`data/` više nije prazan.** Graf ima 24 strukture iz stvarnih podataka:
  Q-matrice za sabiranje razlomaka, Learning Commons, QUERY i strukture
  izvedene iz odgovora učenika (§2).
- **Danilo (12.–13.12.):** alat koji pakete Q-matrica upisuje u graf, demo
  pokretanja platforme u grafu i nacrt izveštaja.
- **Stefan (7.–18.12.):** Learning Commons (T7), šest novih LLM pokretanja,
  QUERY (T8) i provera izvoza u R i Python pakete (T11).
- **Danilo (19.12.):** HTTP API grafa, za čitanje i za uvoz rezultata sa
  platforme, i ITA kao druga metoda nad istim odgovorima (T9).
- **Andrija (20.12.):** platforma je izdvojena u svoj repozitorijum i u naš je
  uključena kao git submodul. Njen veb interfejs već prikazuje graf preko
  našeg API-ja (§9).
- **Testovi:** 291 test i 32 podtesta prolaze bez Dockera i Virtuosa (§10).
- **Ostalo je:** zajedničko pokretanje grafa i platforme, demonstracija,
  teorijski deo i dovršavanje izveštaja (§12).

---

## 2. Podaci u grafu

| Podaci | Strukture | Folder |
|---|---|---|
| sabiranje razlomaka: 19 zadataka, 9 atributa (Tatsuoka i Tatsuoka, 1992) | ekspertska Q-matrica i 7 LLM Q-matrica | `data/tatsuoka-1992/` |
| Learning Commons, Math Coherence Map | 7 standarda, 12 progresija, 7 predloženih mapiranja Tatsuoka atributa | `data/learning-commons/` |
| QUERY | 2 relacije i prostor znanja nad 5 zadataka iz rada Falmagnea i saradnika (1990); pilot nad 4 Tatsuoka zadatka | `data/query/` |
| PISA 2003: 340 učenika, 5 zadataka | IITA v1, v2, v3, ITA i prostor znanja | `data/pisa/` |
| simulirani lanac: 200 ispitanika, 4 zadatka | isto | `data/chain-sim/` |

Ukupno 99 imenovanih grafova i 3.180 trojki, zajedno sa ručno napisanim
primerom. Svaki fajl se generiše komandom iz izvornih podataka, a testovi ga
ponovo prave i porede bajt po bajt. Na Virtuosu prolazi svih 8 CQ upita nad
ovim podacima.

---

## 3. Q-matrice: ekspert i sedam LLM pokretanja

- **Alat paket → graf** (`python -m ksgraph.qmatrix_package`, 12.12.).
  Paket se proverava validatorom svog ugovora, a zatim i pravilima modela,
  zajedno sa svim što je već u grafu. Jezik tekstova se zadaje sa `--lang`,
  jer ga paket v0.1 nema. Blok `package` (kada i kojim alatom je paket
  pripremljen) se ne upisuje, jer opisuje predaju, a ne strukturu.
- **Pilot od 13.12.:** po tri pokretanja GPT-6 Sol i Claude Sonnet 5.5, sa
  istim promptom. Ekspertska matrica je referenca.

| Model | Slaganje sa ekspertom | Cohenova kappa | Fleissova kappa (tri pokretanja) |
|---|---:|---:|---:|
| GPT-6 Sol | 86,7% | 0,726 | 0,976 |
| Claude Sonnet 5.5 | 91,0% | 0,813 | 0,984 |

Oba modela su vrlo dosledna sama sa sobom, a Claude se na ovom testu bolje
slaže sa ekspertom. Ranije GPT-6 Sol pokretanje (`tatsuoka-1992-q-llm-r1`,
kappa 0,805) čuva se zasebno, dok prosek obuhvata šest pokretanja iz pilota.
Stefan je naknadno u projektnoj prepisci potvrdio da je tu matricu
generisao GPT-6 Sol. Njene vrednosti se u potpunosti poklapaju sa
vrednostima iz prvog i trećeg Claude pokretanja. Detalji su u
[izveštaju](izvestaj.md#ekspert-naspram-llm-a).

---

## 4. Learning Commons (T7)

```text
 standards.csv ─────┐
 relationships.csv ─┼──► python -m ksgraph.learning_commons ──► data/learning-commons/fraction-addition.trig
 mappings.csv ──────┤
 package.toml ──────┘
```

- Isečak Math Coherence Map (v1.17.0) za sabiranje razlomaka: 7 Common Core
  standarda i 12 direktnih progresija (`buildsTowards`).
- Standardi su posebna šema kompetencija sa izvornim identifikatorima. Autor,
  licenca i atribucija su zapisani uz svaku vezu.
- 7 Tatsuoka atributa je mapirano na standarde (`relatedMatch` ili
  `broadMatch`), uz obrazloženje i status `proposed`. Za A6 i A8 u isečku
  nema odgovarajućeg standarda.
- CQ6 je proveren na Virtuosu. Na primer, `A3` (svođenje na zajednički
  imenilac) vodi do standarda `5.NF.A.1` i njegovih šest progresija.

---

## 5. QUERY (T8)

`python -m ksgraph.query_run` od zabeleženih odgovora da/ne pravi relaciju
preduslova, a u režimu sa pitanjima o skupovima i prostor znanja. Preskače
pitanja čiji odgovor sledi iz prethodnih, odbija protivrečne odgovore i
prihvata samo završenu sesiju. Uz strukturu čuva ko je odgovarao i hash
ulaznih fajlova.

| Sesija | Rezultat |
|---|---|
| ponovljen objavljeni primer (Falmagne i sar., 1990, Tabela 3), 29 odgovora | 15 stanja iz jednačine (4) i tri veze preduslova ka zadatku 5 |
| početna relacija sa Slike 1 istog rada | 6 veza; CQ3: 3 zajedničke, 3 samo na Slici 1 |
| pilot: Codex nad 4 Tatsuoka zadatka, 12 odgovora | 5 veza, uz poreklo softverskog agenta |

---

## 6. Dve metode nad istim odgovorima (T9)

Pored IITA (paket DAKS), u grafu je sada i **ITA** (paket pks), koju je
Andrija dodao na platformu. ITA prihvata vezu a → b ako je najviše L učenika
rešilo b, a nije rešilo a, i sama bira prag L. Za razliku od IITA, ne modeluje
slučajne greške i pogađanje.

| Poređenje (CQ3) | Preciznost | Odziv | F1 | SHD |
|---|---:|---:|---:|---:|
| PISA: IITA v1 prema IITA v3 | 1,0 | 0,444 | 0,615 | 5 |
| PISA: IITA v2 prema ITA (L = 15) | 1,0 | 0,556 | 0,714 | 4 |

Na simuliranim podacima obe metode nalaze lanac iz kog su odgovori
simulirani. Na PISA podacima ITA nalazi 5 veza, sve među 9 koje nalazi IITA.

---

## 7. Izvoz u R i Python (T11)

- **Q-matrica (Stefan):** ekspertska Tatsuoka matrica je izvezena iz Virtuosa
  i učitana u R paket CDM 8.3-14 i Python paket flexpydcm 0.0.1. Svih 19
  oznaka zadataka, 9 oznaka atributa i 171 vrednost su iste kao u izvoru.
  [Postupak](../examples/export/qmatrix/README.md)
- **Relacije i prostori (Andrija):** strukture izvezene iz grafa prolaze kroz
  kst, DAKS i learning_spaces i vraćaju se nepromenjene, što proveravaju
  testovi platforme.

---

## 8. HTTP API grafa

Novi `api/` daje graf vebu i drugim servisima kao JSON, bez SPARQL-a i bez
poznavanja ontologije. Logika je u `ksgraph/catalog.py`, a API dodaje samo
adrese.

| Šta | Ruta | Pitanje |
|---|---|---|
| strukture sa poreklom | `GET /api/structures`, `/api/structures/{id}` | CQ1 |
| sadržaj za crtanje, poreklo kao graf | `.../content`, `.../lineage` | CQ4 |
| poređenje sa razlikama | `GET /api/compare` | CQ2, CQ3 |
| strukture iz istih odgovora, pretraga po hash-u | `GET /api/response-datasets` | CQ5 |
| Learning Commons veze | `GET /api/schemes/{id}/counterparts` | CQ6 |
| izvoz za R, Python i platformu | `.../export`, `.../provenance` | CQ7 |
| uvoz koraka sa platforme | `POST /api/imports/platform-step` | |

```bash
python -m api --files                              # nad fajlovima, bez Dockera
python -m api --platform http://localhost:8000     # nad Virtuosom, sa uvozom sa platforme
```

- **Isti odgovori iz Virtuosa i iz fajlova.** Test poredi oba izvora na
  svakoj adresi. Odgovori su provereni i prema očekivanim rezultatima CQ upita.
- **Uvoz:** veb javlja samo koji korak pokretanja treba uvesti i kako se
  struktura zove. Graf sam preuzima rezultat i fajl sa odgovorima sa
  platforme, proverava hash i pravila modela i upisuje strukturu u Virtuoso i
  u `data/imported/`, da je `rebuild` ne bi obrisao. Ako bilo šta ne prođe,
  ništa se ne čuva.
- **Probano ceo krug** sa pravom platformom: PISA odgovori → IITA, ITA i
  prostor znanja na platformi → uvoz u graf → poređenje i poreklo → izvoz
  nazad na platformu, sa istim hash-om.

[Uputstvo za API](../api/README.md)

---

## 9. KST platforma

Platforma je Andrijin projekat iz drugog predmeta (SOTIS) i od 6.12. se
razvija u posebnom repozitorijumu,
[andro02/kst-platform](https://github.com/andro02/kst-platform). Od 20.12. je
u našem repozitorijumu **git submodul** na putanji `platform/`, umesto
zastarele kopije.

| Novo na platformi | Važno za graf |
|---|---|
| ITA (`pks.ita`) | druga metoda za T9 (§6) |
| baza i HTTP API (Django) | graf odatle uvozi rezultate (§8) |
| veb interfejs: podaci, sastavljanje toka analiza, rezultati sa Hasse dijagramima | |
| stranice grafa: strukture, poreklo, poređenje, „da li graf zna ove odgovore“, slanje koraka u graf | veb za T12–T13, preko našeg API-ja |
| nalozi i API ključevi | uvoz iz grafa mora da šalje ključ |
| MCP server, praćenje literature, `docs/package-integration.md` | |

Submodul pokazuje na verziju platforme od 20.12. koja još nema naloge i
stranice grafa. Pre pomeranja na noviju verziju, uvoz grafa treba da šalje
ključ za pristup (§12).

---

## 10. Testovi

| Deo | Testova | Novo od drugog pregleda |
|---|---|---|
| `ksgraph/tests` | 238 | Q-matrice, Learning Commons i QUERY u grafu, demo pokretanja, ITA, katalog prema CQ rezultatima, uvoz sa platforme |
| `api/tests` | 35 (+1 uz Virtuoso) | adrese, greške, izvoz, uvoz, isti odgovori iz Virtuosa i fajlova |
| `ingest/tests` | 18 + 32 podtesta | bez izmena |
| ukupno | 291 + 32 podtesta | sve prolazi na `main` (provereno 21.12.) |

```bash
python -m pip install -r requirements.txt
git submodule update --init      # platforma, za test ugovora sa njom
python -m pytest                 # ksgraph/tests i api/tests
```

Ako je `platform/` ostao od stare kopije, u njemu može biti Python keš
(`platform/core`) zbog kog padaju testovi ugovora. Folder treba obrisati pre
`git submodule update --init`.

---

## 11. Stanje zadataka

| # | Zadatak | Stanje |
|---|---|---|
| T1 | pregled literature i standarda | **nije počet** |
| T2 | mere poređenja | urađeno; bez Krippendorffove alfe, konsenzusa i intervala poverenja |
| T3 | model podataka | urađeno |
| T4 | ulazni formati i provera | urađeno: paket Q-matrice, Learning Commons CSV, QUERY sesija, pokretanje platforme |
| T5 | uvoz sa poreklom | urađeno za sve vrste struktura |
| T6 | skladište | urađeno |
| T7 | Learning Commons | urađeno; mapiranja su predložena, ne i potvrđena |
| T8 | podaci grupe | urađeno; ljudska QUERY procena nad Tatsuoka zadacima po potrebi |
| T9 | strukture iz odgovora | urađeno: IITA i ITA |
| T10 | upiti za poređenje | urađeno nad stvarnim podacima |
| T11 | izvoz | urađeno |
| T12 | integracija sa platformom | većim delom: API grafa i stranice grafa na platformi; ostaje ključ i zajedničko pokretanje |
| T13 | demonstracija | nije počet |
| T14 | izveštaj | nacrt |

---

## 12. Šta sledi

- **Ključ za pristup platformi** u uvozu grafa i pomeranje submodula na
  noviju verziju platforme (Andrija).
- **Zajedničko pokretanje:** jedan `docker-compose` za Virtuoso, API grafa i
  platformu, i e2e test koji prolazi ceo krug.
- **Demonstracija (T13):** svih sedam pitanja na jednom mestu, kroz veb
  platforme.
- **Izveštaj (T14):** teorijski deo (T1), a zatim API, uvoz i povezivanje sa
  platformom.
- **Otvorena pitanja:**
  - ko potvrđuje 7 predloženih Learning Commons mapiranja;
  - konačan namespace umesto privremenog `https://example.org/`.
