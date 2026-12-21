# Istraživački graf znanja za strukture znanja i kompetencije

Izveštaj, projekat 6 iz predmeta Semantički veb. Radna verzija, stanje
18. 12. 2026.

Graf objedinjuje ekspertsku Q-matricu i Q-matrice jezičkih modela za
sabiranje razlomaka, odabrane standarde i progresije iz Learning Commons-a
i strukture izvedene iz odgovora učenika. Poreklo i sadržaj mogu se proveriti
upitima nad grafom.
Izvoz ekspertske Q-matrice iz Virtuosa proveren je u paketima CDM i
flexpydcm. Za završnu demonstraciju još treba povezati korake na platformi.
QUERY tok ima reprodukciju objavljenog primera i pilot sa odgovorima modela
nad zadacima sa razlomcima.

**Sadržaj**

1. [Problem i cilj](#1-problem-i-cilj)
2. [Pitanja na koja graf odgovara](#2-pitanja-na-koja-graf-odgovara)
3. [Model podataka](#3-model-podataka)
4. [Ulaz u graf i izlaz iz njega](#4-ulaz-u-graf-i-izlaz-iz-njega)
5. [Poređenje struktura](#5-poređenje-struktura)
6. [Prvi rezultati](#6-prvi-rezultati)
7. [Provera ispravnosti](#7-provera-ispravnosti)
8. [Šta još nije urađeno](#8-šta-još-nije-urađeno)

---

## 1. Problem i cilj

Istraživačka grupa radi sa teorijom prostora znanja (KST) i kognitivno
dijagnostičkim modelima (CDM). Iste vrste struktura dobija iz više izvora: od
eksperata, od velikih jezičkih modela (LLM), iz odgovora učenika i iz otvorenog
grafa Learning Commons. Te strukture su bile u odvojenim fajlovima, u
različitim formatima i bez zapisa o tome kako su nastale. Zato ih je bilo
teško porediti.

Cilj je jedan zajednički graf u kome:

- su sve strukture zapisane po istom modelu, za bilo koju predmetnu oblast;
- svaka struktura nosi svoje poreklo: ko ili šta ju je napravilo, iz kojih
  podataka, kojom metodom i kada;
- više verzija iste strukture postoji jedna pored druge i porede se upitima;
- se svaka struktura može izvesti za R i Python pakete.

| Pojam | Značenje |
|---|---|
| Q-matrica | tabela zadaci × kompetencije: 1 ako zadatak traži kompetenciju |
| Relacija preduslova | a → b: ko zna b, zna i a |
| Progresija učenja | a → b: savladavanje a pomaže savladavanju b |
| Prostor znanja | skup dozvoljenih stanja znanja |
| Poreklo | zapis o tome ko je nešto napravio, od čega, kako i kada |

---

## 2. Pitanja na koja graf odgovara

Model je projektovan prema sedam pitanja. Smatra se dovoljnim kada na svako
od njih odgovara jedan upit.

| | Pitanje |
|---|---|
| CQ1 | Koje verzije Q-matrice postoje za test, ko ih je napravio, kada i kako? |
| CQ2 | Koliko se slažu dve Q-matrice za isti test, npr. ekspertska i LLM? |
| CQ3 | Koje veze preduslova navodi izvor A, a ne navodi izvor B, i obrnuto? |
| CQ4 | Iz čega je struktura nastala, direktno i posredno? |
| CQ5 | Koje strukture su izvedene iz istih odgovora? |
| CQ6 | Koje kompetencije grupe imaju par u Learning Commons i kako su tamo povezane? |
| CQ7 | Izvoz strukture za R ili Python paket, zajedno sa poreklom. |

Svako pitanje ima SPARQL upit u `queries/`, uz ručno izračunate očekivane
rezultate.

---

## 3. Model podataka

### Rečnici

Model koristi standardne rečnike i dodaje samo ono što u njima ne postoji:

- **PROV-O** za poreklo. Struktura je `prov:Entity`, njen nastanak je
  `prov:Activity`, a ekspert, LLM ili program je `prov:Agent`.
- **SKOS** za kompetencije i veze između različitih lista kompetencija
  (`skos:exactMatch`, `skos:closeMatch`).
- **OWL** samo za deklaracije klasa i svojstava. Zaključivanje se ne koristi.
  Podaci eksplicitno sadrže sve što upitima treba, pa upiti ne zavise od toga
  šta skladište ume da zaključi.

Sopstveni rečnik `ks:` dodaje vrste struktura (`ks:QMatrix`,
`ks:PrerequisiteRelation`, `ks:KnowledgeSpace`), vrste nastanka
(`ks:ExpertElicitation`, `ks:LLMElicitation`, `ks:DataDrivenDerivation`,
`ks:Transformation`, `ks:Import`) i nekoliko svojstava.

### Jedna struktura, više imenovanih grafova

Ovo je glavna odluka modela. Svaka struktura S ima svoje imenovane grafove:

| Graf | Sadržaj |
|---|---|
| `struct:S` | sama struktura i njen opseg: koje zadatke i kompetencije pokriva |
| `meta:S` | opis i poreklo |
| `closure:S` | samo za relacije preduslova: tranzitivno zatvorenje |

Test sa zadacima i lista kompetencija imaju svoje grafove, zajedničke za sve
strukture nad njima.

Posledice:

- Verzije iste strukture (ekspert v1 i v2, više LLM pokretanja, više verzija
  IITA) stoje jedna pored druge i ne mešaju se.
- Sadržaj se poredi i izvozi odvojeno od opisa.
- Struktura se uklanja brisanjem njenih grafova, bez izmene ičeg drugog.

Primer iz grafa: relacija preduslova koju je IITA (verzija 3) izvela iz
odgovora na PISA 2003 zadatke, skraćeno:

```trig
struct:pr-pisa-iita-v3 {                                  # sadržaj
    struct:pr-pisa-iita-v3 ks:coversItem t:a, t:b, t:c, t:d, t:e .
    t:a ks:prerequisiteOf t:d, t:e .
    t:b ks:prerequisiteOf t:d, t:e .
}

meta:pr-pisa-iita-v3 {                                    # poreklo
    struct:pr-pisa-iita-v3 a ks:PrerequisiteRelation ;
        ks:forTest test:pisa-2003-daks ;
        ks:closureGraph closure:pr-pisa-iita-v3 ;
        prov:wasGeneratedBy activity:pr-pisa-iita-v3 ;
        prov:wasAttributedTo agent:r-daks-2.1.3 ;
        prov:wasDerivedFrom source:responses-pisa-2003-daks ;
        prov:generatedAtTime "2026-12-06T20:16:33+00:00"^^xsd:dateTime .

    activity:pr-pisa-iita-v3 a ks:DataDrivenDerivation ;
        prov:qualifiedAssociation [ prov:agent agent:r-daks-2.1.3 ; prov:hadPlan plan:daks.iita ] ;
        ks:hasParameter [ ks:parameterName "version" ; ks:parameterValue 3 ] .

    source:responses-pisa-2003-daks a ks:ResponseDataset ;
        ks:location "examples/platform/data/pisa.csv" ;
        ks:sha256 "7102de99…" ;
        ks:respondentCount 340 .
}
```

Poreklo se za svaki izvor zapisuje na isti način. Razlikuju se samo klasa
aktivnosti, agent i plan:

- kod LLM-a je agent model sa tačnom verzijom, a plan je ceo tekst prompta;
- kod eksperta je agent osoba;
- kod metode nad podacima je agent program sa verzijom, a plan je metoda.

Odgovori učenika se ne čuvaju u grafu, nego samo putanja do fajla i njegov
SHA-256. Tako se tačno zna iz kojih podataka je struktura izvedena.

### Q-matrica

Ćelija Q-matrice ima tri moguće vrednosti:

- **1** je trojka `zadatak ks:requires kompetencija`;
- **0** je odsustvo te trojke unutar deklarisanog opsega (`ks:coversItem`,
  `ks:coversCompetency`);
- **nepoznato** je poseban čvor (`ks:QEntry` sa vrednošću `ks:Unknown`) i nikad
  se ne čita kao 0.

Opseg daje smisao nuli. Bez njega se „ne traži“ ne bi razlikovalo od „nije
razmatrano“, pa se ne bi mogla brojati slaganja na nulama. Ta slaganja su
potrebna za Cohenovu kapu.

### Relacije preduslova

Izvori istu relaciju zapisuju različito. Neki navode samo direktne veze, a
neki i veze koje iz njih slede. Da se to ne bi brojalo kao razlika, pri upisu
se računa tranzitivno zatvorenje i čuva u `closure:S`. Veze onako kako ih je
izvor naveo ostaju u `struct:S`.

Zatvorenje se čuva, a ne računa u upitu, i zbog skladišta: Virtuoso 7.2.17 ne
može da uporedi dva tranzitivna zatvorenja u jednom upitu. Sa sačuvanim
zatvorenjima CQ3 postaje običan `FILTER NOT EXISTS`:

```sparql
SELECT ?a ?b ?onlyIn ?from ?to
WHERE {
  VALUES (?a ?b) { (struct:pr-pisa-iita-v1 struct:pr-pisa-iita-v3) }
  {
    GRAPH ?metaA { ?a ks:closureGraph ?closureA }
    GRAPH ?metaB { ?b ks:closureGraph ?closureB }
    GRAPH ?closureA { ?from ks:prerequisiteOf ?to }
    FILTER NOT EXISTS { GRAPH ?closureB { ?from ks:prerequisiteOf ?to } }
    BIND("A" AS ?onlyIn)
  }
  UNION
  { … isto, sa zamenjenim A i B … }
}
```

### Progresije iz Learning Commons

Standardi imaju zasebnu šemu kompetencija i zadržavaju izvorne identifikatore.
`ks:LearningProgression` čuva direktne veze `ks:buildsTowards` u smeru iz
izvora. Preslikavanja između Tatsuoka atributa i standarda čuvaju se u
`ks:CompetencyMapping` uz SKOS tip veze, status i obrazloženje.

### IRI-ji

IRI-ji su hijerarhijski, npr. `…/test/{test}/item/{zadatak}`. Lokalni
identifikatori ne smeju da sadrže `/`, pa dve različite stvari ne mogu dobiti
isti IRI. Osnova `https://example.org/` je privremena.

---

## 4. Ulaz u graf i izlaz iz njega

```text
 ekspert, LLM ─────► paket Q-matrice ──┐
 KST platforma ───► zapis pokretanja ─┤
 Learning Commons ► CSV i TOML ───────┼──► provera modela ──► data/*.trig ──► Virtuoso
 QUERY ───────────► opis i odgovori ──┘
```

Q-matrice eksperata i LLM-ova dolaze kao provereni paketi (CSV sa matricom i
JSON sa opisom i poreklom). Strukture izvedene iz odgovora dolaze kao zapisi
pokretanja KST platforme, koja iz Pythona poziva R pakete DAKS, kst i pks.
Learning Commons ulaz čine tri CSV tabele sa standardima, vezama i
mapiranjima i TOML fajl sa podacima o izvoru. Formate čitaju odgovarajući
adapteri u Python paketu `ksgraph`. QUERY alat prima JSON sa opisom zadataka
i poreklom procene, a iz CSV odgovora izvodi relaciju i, u režimu sa pitanjima
o skupovima, prostor znanja. Formirane strukture prolaze istu proveru modela
pre učitavanja u Virtuoso. [Learning Commons paket](../examples/ingest/learning-commons/fraction-addition/README.md) · [QUERY ulazi i komande](../examples/ingest/query/README.md)

Principi:

- **Izvori ostaju nezavisni.** Priprema Q-matrica i platforma ne znaju za
  graf. Graf čita njihove izlaze preko adaptera na svojoj strani. Ako se format
  izlaza promeni, menja se jedan adapter, a testovi pokazuju koja pretpostavka
  više ne važi.
- **Ništa se ne uzima na veru.** Za zapise pokretanja KST platforme adapter
  pre upisa proverava sledeće:
  - fajl sa odgovorima ima SHA-256 zapisan pri pokretanju;
  - ulazna relacija je u grafu, sa hash-om zapisanim pri pokretanju;
  - novi podaci, zajedno sa postojećim, poštuju pravila modela.

  Ako bilo šta ne prođe, ništa se ne upisuje.
- **Pravila modela se proveravaju van skladišta.** Virtuoso prihvata bilo koji
  ispravan RDF. Zato se posebno proverava sedam pravila. Primeri: zatvorenja
  su tačna, veze ostaju u opsegu, svaka struktura ima poreklo, isti IRI svuda
  znači isto.
- **Skladište se pravi iz repozitorijuma.** Fajl `store.toml` navodi sve što
  čini skladište, a jedna komanda prazni Virtuoso i ponovo ga puni. Isti ulaz
  uvek daje isti TriG, bajt za bajt. Zato generisani fajlovi stoje u
  repozitorijumu, a testovi ih ponovo prave i porede.

Izvoz:

| Struktura | Oblik | Za koga |
|---|---|---|
| Q-matrica | široki CSV sa 0 i 1, uz poreklo u Turtle fajlu | CDM paketi u R-u i Pythonu |
| relacija preduslova, prostor znanja | JSON, uz hash sadržaja | KST platforma |

Hash sadržaja proverava kružni put. Relacija izvezena iz grafa ima isti hash
koji je platforma izračunala kada ju je napravila. To pokazuje da struktura
prolazi kroz uvoz i izvoz bez promene.

---

## 5. Poređenje struktura

| Pristup | Pitanje | Gde se računa |
|---|---|---|
| A. Prema referenci | Koliko je struktura blizu referentne? | u grafu: SPARQL i `ksgraph` |
| B. Slaganje izvora | Koliko su slične strukture iz različitih izvora? | u grafu: SPARQL i `ksgraph` |
| C. Slaganje sa odgovorima | Koliko dobro struktura objašnjava odgovore učenika? | na KST platformi |

Mere za pristupe A i B:

- **Relacije preduslova:** preciznost, odziv, F1, Hammingova udaljenost,
  Jaccard i SHD. Porede se zatvorenja (podrazumevano) ili samo direktne veze.
  Postoji i blaži način, kao u modelu kst-transformer.
- **Q-matrice:** tačnost po ćelijama, udeo dodatih i izostavljenih ćelija,
  udeo zadataka sa potpuno tačnim redom, Cohenova kapa za dva izvora i
  Fleissova kapa za više izvora.
- **Prostori znanja:** preciznost i odziv po stanjima i simetrična razlika.

Osnovne mere su i u SPARQL-u (CQ2 i CQ3) i daju iste brojeve kao Python.

Rezultati pristupa C ne čuvaju se u grafu. Da bi se izračunali, potrebni su
sami odgovori, koje graf ne čuva, i statistički modeli, koji nisu posao
upita. Platforma ih računa kada su potrebni. Poreklo čuva hash svakog ulaza,
pa se zna tačno nad čim je rezultat izračunat. Cena ove odluke: pitanje
„koji izvor najbolje objašnjava odgovore“ traži dva koraka (izvoz iz grafa,
pa platforma) umesto jednog upita.

---

## 6. Prvi rezultati

Pored ručno napisanog primera, graf sadrži:

| Podaci | Strukture |
|---|---|
| sabiranje razlomaka: 19 zadataka, 9 atributa | ekspertska Q-matrica (Tatsuoka i Tatsuoka, 1992), jedno ranije pokretanje GPT-6 Sol i šest pokretanja u pilot poređenju |
| sabiranje razlomaka u Math Coherence Map | 7 standarda, 12 direktnih progresija i 7 predloženih mapiranja Tatsuoka atributa |
| QUERY | dve relacije nad pet zadataka iz objavljenog rada, prostor od 15 stanja iz ponovljenog postupka i pilot relacija modela nad četiri Tatsuoka zadatka |
| PISA 2003: 340 učenika, 5 zadataka | IITA verzije 1, 2 i 3, ITA i prostor znanja IITA verzije 2 |
| simulirani odgovori: 200 ispitanika, 4 zadatka | isto |

### Ekspert naspram LLM-a

U pilot poređenju od 13. decembra 2026. korišćena su po tri pokretanja modela
GPT-6 Sol i Claude Sonnet 5.5. Za oba modela dogovoren je isti prompt sa
19 zadataka i opisima devet atributa. Objavljena Tatsuoka matrica služi kao
referenca. Svih 171 ćelija bilo je poznato u svakom pokretanju. U grafu svaka
matrica ima sopstveni identifikator, oznaku pokretanja i zapis o poreklu.
Fajlovi beleže oznaku modela, datum i redni broj pokretanja. Član tima je
proverio da su Claude fajlovi iz tri zasebna razgovora. Tačno vreme i
postavke modela nisu zabeleženi. [Ulazi i postupak provere](../examples/ingest/qmatrix/tatsuoka-1992/README.md#pilot-poređenje)

| Model | Pokretanje | Poklapanja sa ekspertom | Cohenova kapa | Izostavljene jedinice | Dodate jedinice | Potpuno isti redovi |
|---|---:|---:|---:|---:|---:|---:|
| GPT-6 Sol | 1 | 149/171 | 0,734 | 11 | 11 | 8/19 |
| GPT-6 Sol | 2 | 148/171 | 0,722 | 11 | 12 | 8/19 |
| GPT-6 Sol | 3 | 148/171 | 0,722 | 11 | 12 | 8/19 |
| Claude Sonnet 5.5 | 1 | 155/171 | 0,805 | 10 | 6 | 9/19 |
| Claude Sonnet 5.5 | 2 | 157/171 | 0,830 | 8 | 6 | 10/19 |
| Claude Sonnet 5.5 | 3 | 155/171 | 0,805 | 10 | 6 | 9/19 |

Fleissova kapa meri slaganje između tri pokretanja **istog modela**. Udeo
poklapanja i Cohenova kapa u tabeli porede svaki izlaz sa ekspertom.

| Model | Prosečno slaganje sa ekspertom | Prosečna Cohenova kapa | Ista vrednost u sva tri pokretanja | Fleissova kapa |
|---|---:|---:|---:|---:|
| GPT-6 Sol | 86,74% | 0,726 | 168/171 | 0,976 |
| Claude Sonnet 5.5 | 91,03% | 0,813 | 169/171 | 0,984 |

Na ovom testu Claude se u proseku bolje slaže sa ekspertom za 4,29
procentnih poena. Oba modela su kroz tri pokretanja dosledno kodirala skoro
sve ćelije, iako su svakoj matrici ostale razlike u odnosu na ekspertsku.

Ranije pokretanje GPT-6 Sol (`tatsuoka-1992-q-llm-r1`) sa 155/171 poklapanja
i Cohenovom kapom 0,805 sačuvano je zasebno i izostavljeno iz proseka pilot
serije. Stefan je naknadno u projektnoj prepisci potvrdio da je ovu
matricu generisao GPT-6 Sol. Njene vrednosti se u potpunosti poklapaju sa
vrednostima iz prvog i trećeg Claude pokretanja. Rezultati pilota opisuju
šest pokretanja nad jednim testom.
Izračunavanje po pokretanju može se ponoviti pomoću CQ2, a Fleissova kapa
pomoću `tools/compare.py --fleiss`. [Upit CQ2](../queries/cq2-qmatrix-agreement.rq)

### Learning Commons za sabiranje razlomaka

Sadržajna provera zasniva se na poređenju definicija devet atributa iz Tabele 2
i opisa sedam uvezenih Common Core standarda. Oznaka `broadMatch` označava
širi ciljni standard, a `relatedMatch` sadržajnu povezanost između atributa i
standarda. Oznaka `no_match` važi za odabrani isečak. [Tabela 2](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=32) · [Standardi četvrtog razreda](https://www.thecorestandards.org/Math/Content/4/NF/) · [Standard 5.NF.A.1](https://www.thecorestandards.org/Math/Content/5/NF/A/1/)

| Atribut | Predložena veza | Obrazloženje |
|---|---|---|
| A1, A2 | `relatedMatch` → `4.NF.B.3.c` | Izdvajanje celog i razlomačkog dela je strategija za računanje sa mešovitim brojevima. Standard obuhvata računanje sa jednakim imeniocima. |
| A3 | `broadMatch` → `5.NF.A.1` | Svođenje na zajednički imenilac je korak u širem postupku sabiranja i oduzimanja sa različitim imeniocima. |
| A4 | `relatedMatch` → `4.NF.B.3.b` | Razlaganje razlomka na sabirke istog imenioca povezano je sa izdvajanjem njegovog celog dela. A4 određuje i redosled tog koraka. |
| A5 | `relatedMatch` → `4.NF.A.1` | Skraćivanje koristi ekvivalentnost razlomaka. A5 vezuje skraćivanje za korak pre svođenja na zajednički imenilac. |
| A7 | `relatedMatch` → `4.NF.B.3.a` | Sabiranje brojilaca posle izjednačavanja imenilaca predstavlja sabiranje jednakih delova iste celine. |
| A9 | `relatedMatch` → `5.NF.A.1` | U oba opisa se pojavljuje računanje sa mešovitim brojevima različitih imenilaca. A9 označava kombinaciju uslova u testu. |
| A6, A8 | `no_match` | Opisi standarda u isečku ne izdvajaju sređivanje konačnog rezultata i prilagođavanje njegovog celog dela. |

Sedam veza ima status `proposed`. Njihova obrazloženja zasnovana su na
objavljenim opisima. [Tabela mapiranja](../examples/ingest/learning-commons/fraction-addition/mappings.csv)

CQ6 je proveren nad stvarnim podacima u Virtuosu. Za `A3` daje `5.NF.A.1`
i šest direktnih progresija u isečku. Među njima je veza od ekvivalentnosti
razlomaka (`4.NF.A.1`) do računanja sa različitim imeniocima (`5.NF.A.1`),
pa dalje ka primeni u tekstualnim zadacima (`5.NF.A.2`). [Uvezeni RDF](../data/learning-commons/fraction-addition.trig) · [Upit CQ6](../queries/cq6-learning-commons.rq)

### Formiranje i uvoz QUERY grafova

QUERY ispituje da li neuspeh na jednom zadatku ili skupu zadataka
podrazumeva neuspeh na drugom zadatku. Alat iz liste odgovora izvodi
preduslove između pojedinačnih zadataka. U režimu sa pitanjima o skupovima
izvodi i dozvoljena stanja znanja. Proverava protivrečne i neodlučene
odgovore pre upisa i čuva ime izvora odgovora, ulazne fajlove i njihove
kontrolne zbirove. [Uputstvo za QUERY alat](../examples/ingest/query/README.md)

Iz Tabele 3 rada Falmagnea i saradnika ponovili smo postupak na pet zadataka.
Dobijene su tri veze preduslova ka zadatku 5 i 15 stanja iz jednačine (4).
CQ3 poredi taj rezultat sa početnom relacijom sa Slike 1 nad istih pet
zadataka. Tri veze su zajedničke, a tri pripadaju samo početnoj relaciji.
Pilot nad četiri Tatsuoka zadatka ima pet veza i zapis da je procene dao
model Codex. [Objavljeni primer](https://www.stat.cmu.edu/~brian/nynke/726-2021/project%20HCI%20Prereqs%20%28Elaine%2C%20Smeet%20%26%20Zhou%29/2021-02-23/Falmagne90.pdf#page=9)

### Dve metode nad istim odgovorima: IITA i ITA

IITA je pokrenuta u tri verzije (paket DAKS), a ITA kao druga metoda (paket
pks). ITA prihvata vezu a → b ako je najviše L učenika rešilo b, a nije
rešilo a. Prag L bira sama metoda. Za razliku od IITA, ne modeluje slučajne
greške i pogađanje.

Na simuliranim podacima sve tri verzije IITA i ITA vraćaju lanac iz kog su
odgovori simulirani (a → b → c, d nezavisan).

Na PISA podacima IITA verzije 1 i 2 daju istu relaciju, sa 9 veza u
zatvorenju (a → b → c, pa c → d i c → e). IITA verzija 3 zadržava 4 od tih
veza, a ITA (L = 15) 5. Nijedna ne dodaje novu vezu. CQ3:

| Referenca | Poredi se | Preciznost | Odziv | F1 | SHD |
|---|---|---:|---:|---:|---:|
| IITA v1 | IITA v3 | 1,0 | 0,444 | 0,615 | 5 |
| IITA v2 | ITA | 1,0 | 0,556 | 0,714 | 4 |

ITA ne navodi veze a → b, a → c, b → c i c → d. Metode se dakle slažu oko
toga koji zadaci prethode zadacima d i e, osim za vezu c → d, a razlikuju se
kod redosleda zadataka a, b i c.

CQ5 grupiše svih pet struktura po istim odgovorima. Koja relacija bolje
objašnjava odgovore pitanje je za pristup C, na platformi.

---

## 7. Provera ispravnosti

- **Testovi modela i upita** rade bez Dockera i Virtuosa. Proveravaju sledeće:
  - svako pravilo modela se aktivira na namerno pokvarenom primeru;
  - generisani fajlovi se ponovo prave bajt za bajt isti;
  - kružni put kroz graf čuva hash;
  - mere daju ručno izračunate rezultate.
- **Dva SPARQL engine-a.** Očekivani rezultati upita proveravaju se na
  Virtuosu, a u testovima i preko biblioteke rdflib. Drugi engine je pronašao
  grešku: stari CQ3 je u grani `UNION`-a koristio promenljivu vezanu van te
  grane. Virtuoso to prihvata, a standardni SPARQL ne, pa bi isti upit na
  drugom skladištu tiho vratio prazan rezultat.
- **Pilot sa šest AI Q-matrica.** Testovi ponovo generišu RDF i proveravaju
  da se iz njega vraćaju iste oznake i svih 1.026 vrednosti. Lokalni testovi
  sa rdflib-om proveravaju da CQ1 vraća poreklo šest pokretanja, a CQ2
  slaganje sa ekspertom za svako od njih. CQ1 i CQ2 sa tim redovima prošli su
  i nakon učitavanja podataka u probni Virtuoso.
- **QUERY.** Prošao je 181 automatizovani test. U probnom Virtuosu prošlo je
  svih osam SPARQL upita, uključujući oba CQ3 upita nad objavljenim
  strukturama. Sve četiri QUERY strukture daju isti izvoz iz Virtuosa i iz
  projektnih RDF fajlova.
- **Izvoz ekspertske Q-matrice (T11).** CSV je izvezen iz probnog Virtuosa
  7.2.17 i učitan u CDM 8.3-14 u R-u i flexpydcm 0.0.1 u Pythonu.
  Matrice koje paketi koriste imaju svih 19 oznaka zadataka, 9 oznaka
  atributa i 171 vrednost u istom redosledu kao izvorna ekspertska matrica
  sa primenjenim mapiranjem oznaka iz metapodataka. [Postupak i rezultati](../examples/export/qmatrix/README.md)

---

## 8. Šta još nije urađeno

| Za završetak projekta | Trenutno stanje | Šta nedostaje |
|---|---|---|
| QUERY podaci (T8) | Uvezeni su reprodukovan objavljeni primer i pilot modela. Alat podržava unos odgovora eksperta uz poreklo. CQ3 poredi dve relacije nad pet zadataka iz rada Falmagnea i saradnika. | Prikupiti odgovore ljudskog eksperta ako je potrebna i zasebna ljudska procena nad Tatsuoka zadacima. |
| Povezivanje i demonstracija na platformi (T12–T13) | Uvoz, upiti, poređenje i izvoz rade kao zasebni koraci. | Povezati korake na platformi i prikazati ih od uvoza do rezultata i izvoza. |

Za demonstraciju sabiranja razlomaka treba učitati graf u Virtuoso, prikazati
poreklo i slaganje matrica upitima CQ1 i CQ2 i pokazati gde se lokalni atribut
`A3` povezuje sa standardom i progresijama u CQ6. Na istoj matrici može se
ponoviti provera izvoza u CDM i flexpydcm. Za QUERY demonstraciju možete
ponoviti formiranje grafa iz objavljenih odgovora, prikazati razlike koje
vraća CQ3 i izvesti sačuvani prostor znanja. PISA podaci daju zaseban primer
poređenja relacija preduslova izvedenih iz odgovora učenika. [Plan zadataka i kriterijumi završetka](../README.md#definition-of-done)

Šira evaluacija može da obuhvati druge testove i predmetne oblasti uz
zabeležene postavke modela. Dodatne planirane mere uključuju Krippendorffovu
alfu, konsenzus struktura, intervale poverenja i poređenja kojima su potrebna
preslikavanja između različitih nivoa opisa, poput zadataka i standarda.

---

## Izvori

- Doignon, J.-P., Falmagne, J.-C. (1999). *Knowledge Spaces*. Springer.
- Tatsuoka, K. K., Tatsuoka, M. M. (1992). *A Psychometrically Sound
  Cognitive Diagnostic Model: Effect of Remediation as Empirical Validity*
  (RR-92-38). Educational Testing Service. ERIC ED352386.
  <https://files.eric.ed.gov/fulltext/ED352386.pdf>
- Ünlü, A., Sargin, A. (2010). DAKS: An R package for data analysis methods
  in knowledge space theory. *Journal of Statistical Software*, 37(2), 1–31.
  <https://doi.org/10.18637/jss.v037.i02>
- W3C (2013). *PROV-O: The PROV Ontology*. <https://www.w3.org/TR/prov-o/>
- W3C (2009). *SKOS Simple Knowledge Organization System Reference*.
  <https://www.w3.org/TR/skos-reference/>
- W3C (2014). *RDF 1.1 TriG*. <https://www.w3.org/TR/trig/>
- W3C (2013). *SPARQL 1.1 Query Language*.
  <https://www.w3.org/TR/sparql11-query/>
- Learning Commons. *Math Coherence Map* (izvoz grafa v1.17.0).
  <https://docs.learningcommons.org/knowledge-graph/datasets/learning-progressions/math-coherence-map>
