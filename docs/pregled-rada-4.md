# Pregled urađenog posla 4

Nastavak [trećeg pregleda](pregled-rada-3.md) (stanje 21.12.2026). Ovde je
ukratko opisano šta je urađeno do 26.12.2026, uz naknadnu potvrdu Learning
Commons mapiranja. Detalji su u README fajlovima,
u [docs/decisions.md](decisions.md) (unosi od 24. i 26. decembra) i u
[izveštaju](izvestaj.md).

**Sadržaj**

1. [Ukratko](#1-ukratko)
2. [Ceo sistem jednom komandom (T12)](#2-ceo-sistem-jednom-komandom-t12)
3. [Sedam pitanja na vebu](#3-sedam-pitanja-na-vebu)
4. [Greška u objavljenoj ekspertskoj matrici](#4-greška-u-objavljenoj-ekspertskoj-matrici)
5. [Koja relacija bolje odgovara podacima](#5-koja-relacija-bolje-odgovara-podacima)
6. [Provera celog sistema](#6-provera-celog-sistema)
7. [Izveštaj](#7-izveštaj)
8. [Testovi](#8-testovi)
9. [Stanje zadataka](#9-stanje-zadataka)
10. [Šta sledi](#10-šta-sledi)

---

## 1. Ukratko

- **Graf, API i platforma rade zajedno** i dižu se jednom komandom (§2).
- **Svih sedam pitanja (CQ1–CQ7) ima odgovor na vebu** (§3).
- **Andrija (20.–25.12.):** nalozi i servisni ključ, stranice grafa sa
  poređenjem Q-matrica, Learning Commons standardima i preuzimanjem.
- **Stefan (21.12.):** potvrđeno poreklo prvog GPT-6 Sol pokretanja.
- **Danilo (26.12.):** zajednički `docker-compose` i test celog kruga,
  ispravljena verzija ekspertske matrice, nazivi Q-matrica, merenje slaganja
  relacija sa odgovorima i dopuna izveštaja.
- **Testovi:** 301 test i 32 podtesta prolaze bez Dockera i Virtuosa (§8).
- **Learning Commons:** svih sedam mapiranja potvrđeno je pregledom izvornih
  opisa atributa i standarda.
- **Ostalo je:** sitne ispravke izveštaja i demonstracija (§10).

---

## 2. Ceo sistem jednom komandom (T12)

```bash
git submodule update --init
docker compose up --build
docker compose run --rm e2e      # proverava ceo krug na pokrenutom sistemu
```

```text
 odgovori učenika (CSV)
        │
        ▼
 KST platforma :8000 ──── šta uvesti ────► API grafa :8001 ──► Virtuoso :8890
        ▲                                     │      │
        │◄─── strukture, poreklo, poređenje ──┘      └──► data/imported/*.trig
        └◄─── izvoz, sa istim hash-om
```

- **Podaci se učitavaju sami** pri svakom pokretanju, iz fajlova u
  `store.toml`. Strukture uvezene sa platforme su takođe fajlovi, pa ostaju.
- **Servisni ključ se pravi automatski.** Platforma od 20.12. ima naloge, pa
  graf čita tuđa pokretanja ključem koji ne može ništa da menja.
- **Platformin compose fajl se uključuje iz submodula, ne kopira.** Razlike su
  u `infra/platform.override.yml`.
- **API radi u Dockeru.** Dok je bio van njega, oko jedan od 200 poziva sa
  platforme čekao je 10 sekundi i pao (Docker Desktop na Windows-u). Između
  kontejnera je prošlo svih 6.000 probnih poziva.

---

## 3. Sedam pitanja na vebu

| Pitanje | Gde se vidi na platformi |
|---|---|
| CQ1: verzije Q-matrice i njihovo poreklo | *Knowledge graph*, filter po vrsti i testu |
| CQ2: slaganje Q-matrica | *Compare*: tačnost, Cohenova kapa i razlike po ćelijama |
| CQ3: razlike u preduslovima | *Compare* za relacije: mere i veze koje ima samo jedna |
| CQ4: lanac porekla | stranica strukture, *Made from* |
| CQ5: strukture iz istih odgovora | *Data*, *In the graph?* |
| CQ6: Learning Commons | *Competencies and standards*: atribut, standard i standardi pre i posle njega |
| CQ7: izvoz | *Download* na stranici strukture (CSV ili JSON) i poreklo kao Turtle |

Q-matrice, test i šema atributa sada imaju čitljive nazive, npr. „Claude
Sonnet 5.5, pokretanje 1“ umesto id-a. Paket v0.1 nema polje za naziv, pa ih
konverter čita iz posebnog fajla (`--labels`).

---

## 4. Greška u objavljenoj ekspertskoj matrici

U Tabeli 2 rada iz 1992. godine vrednosti za `A1` (bar jedan sabirak ima ceo
deo) i `A2` (oba ga imaju) protivreče jedna drugoj u dva zadatka:

| Zadatak | Izraz | Po opisima `A1`, `A2` | Objavljeno |
|---|---|---|---|
| 5 | `1/2 + 1 (10/7)` | 1, 0 | 0, 1 |
| 16 | `1 (2/5) + 3/5` | 1, 0 | 0, 1 |

Ako oba sabirka imaju ceo deo, ima ga i bar jedan, pa objavljena kombinacija
nije moguća. Tabela je kod nas tačno prepisana, što je provereno na skeniranoj
strani. Verovatno su u radu zamenjeni nazivi dva reda.

Objavljena matrica ostaje nepromenjena. Ispravka je nova verzija
(`tatsuoka-1992-q-table2-items01-19-v2`, `prov:wasRevisionOf`) koja menja samo
te četiri ćelije, uz obrazloženje za svaku, i pripisana je projektnom timu.
CQ2 poredi svako LLM pokretanje sa obe verzije:

| Model, prosek tri pokretanja | Kapa, objavljena | Kapa, ispravljena |
|---|---:|---:|
| GPT-6 Sol | 0,726 | 0,775 |
| Claude Sonnet 5.5 | 0,813 | 0,862 |

Modeli su te ćelije popunili prema opisima, pa su im brojane kao greške.
Poredak modela je isti. [Više](../examples/ingest/qmatrix/tatsuoka-1992/README.md)

---

## 5. Koja relacija bolje odgovara podacima

Do sada je bilo poznato samo koliko se relacije razlikuju. Sada je na platformi
izmereno i koliko odgovaraju PISA odgovorima iz kojih su izvedene:

| Mera | IITA v2 | IITA v3 | ITA | Bolje |
|---|---:|---:|---:|---|
| broj veza | 9 | 4 | 5 | |
| gamma | 0,841 | **0,954** | 0,931 | više |
| DA | 0,242 | **0,085** | 0,110 | manje |
| BLIM, AIC | **1732,8** | 1737,4 | 1739,9 | manje |
| BLIM, unakrsna provera (logL) | −866,5 | **−865,2** | −870,1 | više |

- **Neposredno se sa odgovorima najbolje slaže IITA v3,** ali ona i tvrdi
  najmanje.
- **Kada se dopuste slučajne greške i pogađanje,** po AIC-u je dovoljna
  jednostavnija struktura IITA v2, sa svih devet veza.
- **ITA nije najbolja ni po jednoj meri.**

Jednog pobednika nema: izbor zavisi od toga da li se odstupanja računaju kao
greške relacije ili učenika. Rezultat važi za jedan test od pet zadataka. Kao i
ranije, mere slaganja ne ulaze u graf, nego stoje uz pokretanja platforme.
[Postupak i sve mere](../examples/platform/README.md#which-relation-fits-the-responses-better)

---

## 6. Provera celog sistema

Sistem je 26.12. prošao kroz pregledač kao kod pravog korisnika, sa Virtuosom i
PostgreSQL-om:

| Šta | Ishod |
|---|---|
| ceo krug: nalog, CSV, analiza, slanje u graf, poređenje, izvoz | radi |
| stranice svih struktura i sva moguća poređenja (142) | brojevi na ekranu su isti kao u grafu |
| pogrešni unosi i zauzet id | odbijeno, uz razlog |
| tuđi podaci i pokretanja | nedostupni |
| dva ista uvoza istovremeno | upisan je samo jedan |
| Virtuoso ili API ugašen usred rada | veb kaže šta ne radi, ostatak platforme radi |
| gašenje i ponovno pokretanje | nalozi i uvezene strukture ostaju |

Ovom proverom su nađeni zastoj u mreži (§2) i greška u objavljenoj matrici
(§4). Najvažniji deo provere sada ponavlja `tools/e2e.py`.

---

## 7. Izveštaj

[Izveštaj](izvestaj.md) sada ima i:

- **teorijski deo (T1):** KST i CDM, jezički modeli kao izvor Q-matrica,
  grafovi znanja u obrazovanju, kompetencije i standardi, zapis porekla i
  standardi semantičkog veba;
- opis API-ja, uvoza sa platforme i zajedničkog pokretanja;
- ispravljenu matricu i njen uticaj na rezultate;
- zaključak.

---

## 8. Testovi

| Deo | Testova | Novo od trećeg pregleda |
|---|---|---|
| `ksgraph/tests` | 248 | servisni ključ, ispravljena matrica prema opisima atributa, nazivi, merenje nad relacijama iz grafa |
| `api/tests` | 35 (+1 uz Virtuoso) | bez izmena |
| `ingest/tests` | 18 + 32 podtesta | bez izmena |
| ukupno | 301 + 32 podtesta | sve prolazi (provereno 26.12.) |

Test ugovora sa platformom radi nad njenim pravim kodom iz submodula i više
ništa ne preskače. Graf sada ima 101 imenovani graf i 3.370 trojki, sa 25
struktura iz stvarnih podataka.

---

## 9. Stanje zadataka

Promene od trećeg pregleda su podebljane.

| # | Zadatak | Stanje |
|---|---|---|
| T1 | pregled literature i standarda | **urađeno**, u izveštaju |
| T2 | mere poređenja | urađeno; bez Krippendorffove alfe, konsenzusa i intervala poverenja |
| T3–T6 | model, ulazi, uvoz, skladište | urađeno |
| T7 | Learning Commons | **potvrđeno svih sedam mapiranja** |
| T8 | podaci grupe | urađeno |
| T9 | strukture iz odgovora | urađeno; **izmereno i slaganje sa odgovorima** |
| T10–T11 | upiti i izvoz | urađeno |
| T12 | integracija sa platformom | **urađeno** |
| T13 | demonstracija | **sistem je spreman**, ostaju scenario i proba |
| T14 | izveštaj | **napisan**, ostaju sitne ispravke i rezultati demonstracije |

---

## 10. Šta sledi

- **Izveštaj:** uneti rezultat iz §5 i ispraviti nekoliko sitnih mesta.
- **Demonstracija (T13):** scenario kroz svih sedam pitanja, zajednička proba
  i rezervne slike.
- **Platforma (Andrija):** BIC na stranici rezultata računa se sa brojem
  različitih obrazaca odgovora umesto sa brojem učenika, pa je premali.
- **Po želji:** automatski testovi na GitHub-u, kst-transformer kao treća
  metoda i konačan namespace umesto `https://example.org/`.
