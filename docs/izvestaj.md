# Istraživački graf znanja za strukture znanja i kompetencije

Izveštaj, projekat 6 iz predmeta Semantički veb. Radna verzija, stanje
26. 12. 2026.

Graf objedinjuje Q-matrice eksperta i jezičkih modela, standarde i progresije
iz Learning Commons-a, strukture dobijene QUERY postupkom i strukture
izvedene iz odgovora učenika. Uz svaku strukturu čuva njeno poreklo, pa se
strukture iz različitih izvora porede upitima i izvoze za R i Python pakete.
Graf, njegov HTTP API i KST platforma pokreću se zajedno, jednom komandom.
Nedostaje još demonstracija (odeljak 9).

**Sadržaj**

1. [Problem i cilj](#1-problem-i-cilj)
2. [Pozadina](#2-pozadina)
3. [Pitanja na koja graf odgovara](#3-pitanja-na-koja-graf-odgovara)
4. [Model podataka](#4-model-podataka)
5. [Ulaz u graf i izlaz iz njega](#5-ulaz-u-graf-i-izlaz-iz-njega)
6. [Poređenje struktura](#6-poređenje-struktura)
7. [Rezultati](#7-rezultati)
8. [Provera ispravnosti](#8-provera-ispravnosti)
9. [Šta još nije urađeno](#9-šta-još-nije-urađeno)
10. [Zaključak](#10-zaključak)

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

## 2. Pozadina

### 2.1 Strukture znanja: KST i CDM

Teorija prostora znanja (Doignon i Falmagne, 1985; 1999) opisuje znanje
učenika skupom zadataka koje ume da reši. Taj skup je njegovo **stanje
znanja**, a familija svih mogućih stanja je **struktura znanja**. Ako je
unija dva stanja uvek ponovo stanje, struktura je **prostor znanja**.
Relacija preduslova je sažetiji zapis: a je preduslov za b ako svako stanje
koje sadrži b sadrži i a. Kada je struktura zatvorena i za uniju i za presek,
relacija i prostor jedno drugo potpuno određuju. U opštem slučaju prostor
nosi više informacija. Na primer, QUERY sa pitanjima o skupovima zadataka
daje prostor koji se ne svodi na relaciju. Zato graf čuva obe vrste
struktura, a prostor izračunat iz relacije beleži kao transformaciju.

Strukture se dobijaju na dva načina:

- **Od eksperta.** Postupak QUERY pita eksperta da li učenik koji ne reši
  neke zadatke neće rešiti ni zadatak q. Iz odgovora gradi prostor znanja, a
  pitanja čiji odgovor sledi iz prethodnih preskače (Koppen i Doignon, 1990;
  Falmagne i sar., 1990).
- **Iz odgovora učenika.** Analiza stabla zadataka, ITA (Van Leeuwe, 1974),
  i njena induktivna varijanta IITA (Schrepp, 2003; paket DAKS, Ünlü i
  Sargin, 2010) izvode relaciju preduslova iz toga koliko je odgovora krše.
  Koliko struktura odgovara podacima ocenjuju probabilistički modeli kao što
  je BLIM (Heller i Wickelmaier, 2013).

Kognitivno dijagnostički modeli polaze od **Q-matrice** (Tatsuoka, 1983),
koja kaže koje atribute traži svaki zadatak. Modeli kao DINA i G-DINA (paket
CDM, George i sar., 2016) iz odgovora i Q-matrice procenjuju koje atribute
učenik ima. Q-matrica je hipoteza, a ne podatak. Greške u njoj, i dodate i
izostavljene jedinice, kvare procene parametara i klasifikaciju učenika
(Rupp i Templin, 2008). Zato je važno porediti Q-matrice iz različitih
izvora pre nego što se jedna od njih koristi.

Dve oblasti su bliže nego što izgleda. Kada se zadacima dodele veštine,
svaki skup veština određuje jedno stanje znanja (Düntsch i Gediga, 1995), a
pojedini CDM i KST modeli su formalno ekvivalentni (Heller i sar., 2015).
Q-matrica, relacija preduslova i prostor znanja su tako različiti pogledi na
isto znanje, pa imaju mesto u istom grafu.

**Jezički modeli kao izvor.** Novija istraživanja porede Q-matrice jezičkih
modela sa ekspertskim. Na kratkom testu oduzimanja razlomaka ChatGPT-4o se u
velikoj meri poklopio sa ekspertima. Na testu razumevanja pročitanog
najbolji model dostigao je κ = 0,63 sa validiranom matricom, a novije
verzije modela, ispitane nekoliko meseci kasnije, slagale su se slabije
(Fan i sar., 2026). Iz toga slede dva zahteva za graf: uz svaku matricu mora
stajati tačna verzija modela i prompt, a matrice iz različitih izvora treba
čuvati jednu pored druge, a ne zamenjivati jednu drugom.

### 2.2 Grafovi znanja u obrazovanju

Graf znanja je graf podataka čiji čvorovi predstavljaju entitete, a grane
veze među njima, i koji služi da prikuplja i prenosi znanje (Hogan i sar.,
2021). Pregled 120 radova iz perioda 2019–2023. izdvaja pet oblasti primene
u obrazovanju: personalizovano učenje, planiranje kurikuluma, mape pojmova,
semantičku pretragu i odgovaranje na pitanja. Isti pregled beleži da mnogi
radovi slabo opisuju kako je graf napravljen (Abu-Salih i Alotaibi, 2024).
Česta tema su veze preduslova između pojmova, koje se izvode automatski, npr.
iz materijala kurseva (Pan i sar., 2017).

Ovaj projekat ima drugačiji cilj. Ne gradi jedan graf pojmova kao konačan
odgovor, nego istraživačku osnovu u kojoj više struktura nad istim
zadacima, iz različitih izvora, stoji jedna pored druge. Zato je poreklo deo
modela, a ne dodatak. Isto traže i principi FAIR: da bi podaci bili ponovo
upotrebljivi, moraju biti opisani detaljnim poreklom (Wilkinson i sar.,
2016).

**Kompetencije i standardi.** Liste kompetencija se obično objavljuju kao
kontrolisani rečnici. Evropska klasifikacija ESCO, na primer, objavljuje
veštine i zanimanja u SKOS-u (European Commission, b. d.). Learning Commons,
obrazovni program Chan Zuckerberg Initiative-a, objedinjuje Common Core
standarde iz mreže 1EdTech CASE i progresije učenja. Math Coherence Map
potiče od organizacije Student Achievement Partners. Njena veza
`buildsTowards` kaže da savladavanje jednog standarda pomaže uspehu u
drugom, ali ne propisuje strog redosled (Learning Commons, b. d.). Zato je u
modelu progresija, a ne preduslov.

### 2.3 Zapis porekla

Poreklo je informacija o entitetima, aktivnostima i ljudima koji su
učestvovali u nastanku nekog podatka, na osnovu koje se procenjuju njegov
kvalitet i pouzdanost (Moreau i Missier, 2013). PROV-O (Lebo i sar., 2013)
zapisuje poreklo u RDF-u preko tri osnovne klase: entitet, aktivnost i agent.
Povezuju ih svojstva kao što su `prov:wasGeneratedBy`, `prov:used`,
`prov:wasDerivedFrom` i `prov:wasAttributedTo`. Kvalifikovana asocijacija
dodaje i plan po kome je agent radio, npr. prompt.

Kod poređenja struktura poreklo je uslov da poređenje ima smisla. Slaganje
dve Q-matrice znači nešto tek kada se zna koji model, koja verzija i koji
prompt stoje iza svake. Razlika dve relacije preduslova može se tumačiti tek
kada se zna da su izvedene iz istih odgovora.

Imenovani grafovi su uvedeni upravo da bi se o skupu trojki moglo govoriti
kao o celini: ko ga je objavio, kada i koliko mu se veruje (Carroll i sar.,
2005). Nanopublikacije koriste isti obrazac: tvrdnja je u jednom imenovanom
grafu, a njeno poreklo u drugom (Groth i sar., 2010). Model ovog projekta
isto razdvaja strukturu (`struct:S`) i njeno poreklo (`meta:S`).

### 2.4 Standardi semantičkog veba

Tabela povezuje potrebe projekta sa standardima W3C (Cyganiak i sar., 2014;
W3C, 2012; 2013; 2014) i skladištem koje ih koristi:

| Potreba | Standard | Upotreba u modelu |
|---|---|---|
| podaci iz više izvora, sa jedinstvenim identifikatorima | RDF 1.1, IRI | svaki zadatak, kompetencija i struktura ima IRI |
| više verzija iste strukture jedna pored druge | imenovani grafovi, TriG | svaka struktura ima graf sadržaja i graf porekla |
| poreklo | PROV-O | aktivnost, agent, plan, ulazi |
| liste kompetencija i veze između njih | SKOS | šeme kompetencija i preslikavanja između njih |
| rečnik modela | OWL 2 | deklaracije klasa i svojstava, bez zaključivanja |
| upiti | SPARQL 1.1 | `GRAPH` bira strukturu, putanja `prov:wasDerivedFrom+` prati poreklo |
| skladište | Virtuoso | RDF u relacionom sistemu, sa imenovanim grafovima |

Dve osobine ovih standarda direktno su oblikovale model:

- **Otvoreni svet.** RDF i OWL rade po pretpostavci otvorenog sveta:
  odsustvo trojke ne znači da tvrdnja nije tačna (Hogan i sar., 2021). Za
  Q-matricu to znači da se nula ne može zaključiti iz toga što trojke nema.
  Zato struktura deklariše svoj opseg, i tek unutar njega odsustvo znači 0
  (odeljak 4).
- **Preslikavanje bez spajanja.** SKOS veze između šema (`exactMatch`,
  `broadMatch`, `relatedMatch`) povezuju pojmove iz različitih šema, a ne
  tvrde da su isti (Miles i Bechhofer, 2009). Tako atributi testa i
  standardi Learning Commons-a ostaju svaki u svojoj šemi.

Virtuoso je zadat postavkom projekta. To je relacioni sistem prilagođen za
RDF i SPARQL (Erling i Mikhailov, 2009). Njegova ograničenja koja su uticala
na model opisana su u odeljku 4.

---

## 3. Pitanja na koja graf odgovara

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

Svako pitanje ima SPARQL upit u `queries/`. Uz svaki upit stoje očekivani
rezultati, sa kojima se automatski poredi.

---

## 4. Model podataka

### Rečnici

Model koristi standarde iz odeljka 2.4 i dodaje samo ono što u njima ne
postoji. Struktura je `prov:Entity`, njen nastanak je `prov:Activity`, a
ekspert, LLM ili program je `prov:Agent`. Kompetencije su SKOS pojmovi.
Zaključivanje se ne koristi: podaci eksplicitno sadrže sve što upitima
treba, pa upiti ne zavise od toga šta skladište ume da zaključi.

Sopstveni rečnik `ks:` dodaje vrste struktura (`ks:QMatrix`,
`ks:PrerequisiteRelation`, `ks:LearningProgression`, `ks:KnowledgeSpace`),
vrste nastanka (`ks:ExpertElicitation`, `ks:QueryProcedure`,
`ks:LLMElicitation`, `ks:DataDrivenDerivation`, `ks:Transformation`,
`ks:Import`) i nekoliko svojstava.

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

Ono što izvor nije zabeležio, npr. vreme ili postavke LLM pokretanja, ostaje
nepoznato i ne izmišlja se.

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

### Progresije iz Learning Commons-a

Progresija nije relacija preduslova. Kaže da savladavanje jednog standarda
pomaže savladavanju drugog, a ne da je uslov za njega. Zato ima svoju klasu,
`ks:LearningProgression`, sa direktnim vezama `ks:buildsTowards` u smeru iz
izvora. Standardi su zasebna šema kompetencija i zadržavaju izvorne
identifikatore. Veze između Tatsuoka atributa i standarda su
`ks:CompetencyMapping` sa SKOS tipom veze, statusom i obrazloženjem.
Kompetencije iz različitih šema se nikad ne spajaju.

### IRI-ji

IRI-ji su hijerarhijski, npr. `…/test/{test}/item/{zadatak}`. Lokalni
identifikatori ne smeju da sadrže `/`, pa dve različite stvari ne mogu dobiti
isti IRI. Osnova `https://example.org/` je privremena.

---

## 5. Ulaz u graf i izlaz iz njega

```text
 ekspert, LLM ─────► paket Q-matrice ──┐
 KST platforma ───► zapis pokretanja ─┤
 Learning Commons ► CSV i TOML ───────┼──► provera modela ──► data/*.trig ──► Virtuoso
 QUERY ───────────► opis i odgovori ──┘
```

| Izvor | Ulaz | U grafu |
|---|---|---|
| ekspert, LLM | CSV sa matricom i JSON sa opisom i poreklom, provereni kao paket | Q-matrica |
| KST platforma | zapis pokretanja analize (DAKS, pks, kst) | relacija preduslova, prostor znanja |
| Learning Commons | CSV sa standardima, vezama i mapiranjima i TOML sa podacima o izvoru | šema standarda, progresija, mapiranje |
| QUERY | JSON sa opisom zadataka i poreklom i CSV sa odgovorima | relacija preduslova, prostor znanja |

Svaki ulaz čita poseban adapter u Python paketu `ksgraph`.
[Learning Commons ulaz](../examples/ingest/learning-commons/fraction-addition/README.md) · [QUERY ulaz](../examples/ingest/query/README.md)

Principi:

- **Izvori ostaju nezavisni.** Priprema Q-matrica i platforma ne znaju za
  graf. Graf čita njihove izlaze preko adaptera na svojoj strani. Ako se format
  izlaza promeni, menja se jedan adapter, a testovi pokazuju koja pretpostavka
  više ne važi.
- **Ništa se ne uzima na veru.** Kod rezultata platforme fajl sa odgovorima
  mora imati SHA-256 zapisan pri pokretanju, a ulazna relacija mora biti u
  grafu sa zapisanim hash-om. Ako bilo šta ne prođe, ništa se ne upisuje.
- **Pravila modela se proveravaju van skladišta.** Virtuoso prihvata bilo koji
  ispravan RDF. Zato se nove strukture, zajedno sa postojećim, proveravaju
  prema sedam pravila. Primeri: zatvorenja su tačna, veze ostaju u opsegu,
  svaka struktura ima poreklo, isti IRI svuda znači isto.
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

### Povezivanje sa KST platformom

KST platforma je zaseban servis, sa svojim repozitorijumom i veb
interfejsom. U ovaj repozitorijum je uključena kao git submodul. Graf i
platforma razgovaraju preko HTTP API-ja:

- **Čitanje.** API grafa daje strukture, poreklo, poređenja, veze sa Learning
  Commons-om i izvoz kao JSON, bez SPARQL-a. Svaka adresa odgovara nekom od
  pitanja CQ1–CQ7, a odgovori se proveravaju prema istim očekivanim
  rezultatima kao upiti. Platforma preko njega prikazuje graf na svojim
  stranicama.
- **Uvoz.** Veb samo kaže koji korak analize treba uvesti. Graf sam preuzima
  rezultat i fajl sa odgovorima sa platforme, proverava ih kao gore i upisuje
  strukturu i u Virtuoso i u fajl, da je ponovno punjenje skladišta ne bi
  izgubilo. Ako bilo šta ne prođe, ništa se ne čuva. Platforma ima
  korisničke naloge, pa graf čita sa servisnim ključem.

**Zajedničko pokretanje.** `docker compose up` u korenu repozitorijuma
podiže Virtuoso sa učitanim podacima, API grafa i platformu. Platformin
compose fajl se uključuje iz submodula bez izmena, a razlike su u jednom
dodatnom fajlu. Servisni ključ se pravi automatski. API radi u Dockeru
zajedno sa platformom: kada je bio van njega, oko jedan od 200 poziva sa
platforme je pucao (Docker Desktop na Windows-u), a između kontejnera
nijedan.

Ceo krug je proban sa pravom platformom, a `tools/e2e.py` ga ponavlja nad
pokrenutim sistemom: PISA odgovori → IITA, ITA, prostor znanja i njegovo
slaganje sa odgovorima na platformi → slanje u graf sa stranice platforme →
poređenje i poreklo → izvoz nazad na platformu, sa istim hash-om.
[Uputstvo za API](../api/README.md)

---

## 6. Poređenje struktura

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

## 7. Rezultati

Pored ručno napisanog primera, graf sadrži:

| Podaci | Strukture |
|---|---|
| sabiranje razlomaka: 19 zadataka, 9 atributa | ekspertska Q-matrica (Tatsuoka i Tatsuoka, 1992), njena ispravljena verzija i sedam LLM Q-matrica |
| sabiranje razlomaka u Math Coherence Map | 7 standarda, 12 direktnih progresija i 7 potvrđenih mapiranja Tatsuoka atributa |
| QUERY | dve relacije i prostor znanja nad pet zadataka iz objavljenog rada; pilot relacija modela nad četiri Tatsuoka zadatka |
| PISA 2003: 340 učenika, 5 zadataka | IITA verzije 1, 2 i 3, ITA i prostor znanja |
| simulirani odgovori: 200 ispitanika, 4 zadatka | isto |

### Ekspert naspram LLM-a

GPT-6 Sol i Claude Sonnet 5.5 pokrenuti su po tri puta, sa istim promptom: 19
zadataka i opisi devet atributa. Referenca je objavljena Tatsuoka matrica,
kao i njena ispravljena verzija (v. ispod). Svih 171 ćelija bilo je poznato u
svakom pokretanju. Claude pokretanja su iz tri zasebna razgovora.

| Model | Poklapanja sa objavljenom matricom, po pokretanju (od 171) | Prosečna Cohenova kapa, objavljena | Prosečna Cohenova kapa, ispravljena | Fleissova kapa, tri pokretanja |
|---|---|---:|---:|---:|
| GPT-6 Sol | 149, 148, 148 | 0,726 | 0,775 | 0,976 |
| Claude Sonnet 5.5 | 155, 157, 155 | 0,813 | 0,862 | 0,984 |

Oba modela su vrlo dosledna sama sa sobom: ista vrednost u sva tri
pokretanja stoji u 168 (GPT-6 Sol), odnosno 169 (Claude) od 171 ćelije.
Razlike od eksperta se zato ponavljaju iz pokretanja u pokretanje. To je
način na koji model kodira atribute, a ne slučajnost. Claude se na ovom
testu u proseku slaže sa ekspertom za 4,3 procentna poena bolje. Rezultat
važi za jedan test i jedan prompt.

**Ispravka objavljene matrice.** U Tabeli 2 Tatsuoka izveštaja red „bar
jedan sabirak ima ceo deo“ (A1) ima nulu, a red „oba sabirka imaju ceo deo“
(A2) jedinicu za zadatke 5 i 16. To je nemoguće, jer drugi uslov povlači
prvi: nazivi dva reda su zamenjeni. Objavljena matrica ostaje u grafu
onakva kakva je. Ispravka je nova verzija (`prov:wasRevisionOf`) koja menja
samo te četiri ćelije, uz obrazloženje za svaku, i pripisana je projektnom
timu, a ne autorima. Modeli su te ćelije popunili prema opisima atributa,
pa su četiri njihove „greške“ po pokretanju zapravo greške u tabeli. Sa
ispravljenom matricom kapa raste za oko 0,05 kod oba modela, a njihov
poredak ostaje isti.

Ranije pokretanje GPT-6 Sol (`tatsuoka-1992-q-llm-r1`, kapa 0,805) čuva se u
grafu zasebno i nije uključeno u proseke. Njegova matrica je u svih 171
ćelija ista kao prvo i treće pokretanje Claude-a. Ni za jedno pokretanje
nisu zabeleženi tačno vreme i postavke modela.
[Ulazi i postupak](../examples/ingest/qmatrix/tatsuoka-1992/README.md#pilot-poređenje)

### Learning Commons za sabiranje razlomaka

Atributi iz Tabele 2 Tatsuoka izveštaja upoređeni su sa opisima sedam
Common Core standarda iz Math Coherence Map:

| Atribut | Veza | Standard |
|---|---|---|
| A1, A2 (odvajanje celog dela) | `relatedMatch` | `4.NF.B.3.c`: mešoviti brojevi, isti imenioci |
| A3 (zajednički imenilac) | `broadMatch` | `5.NF.A.1`: različiti imenioci |
| A4 (pretvaranje nepravilnog razlomka) | `relatedMatch` | `4.NF.B.3.b`: razlaganje razlomka |
| A5 (skraćivanje) | `relatedMatch` | `4.NF.A.1`: ekvivalentni razlomci |
| A7 (sabiranje brojilaca) | `relatedMatch` | `4.NF.B.3.a`: sabiranje delova iste celine |
| A9 (mešoviti brojevi, različiti imenioci) | `relatedMatch` | `5.NF.A.1` |
| A6, A8 (sređivanje rezultata) | nema para u isečku | |

Sadržajnim pregledom izvornih opisa Tatsuoka atributa i Common Core
standarda potvrđeno je svih sedam mapiranja. U grafu imaju status
`accepted` i obrazloženje veze. Za `A2`, `A4`, `A7` i `A9`
obrazloženja preciziraju zajednički sadržaj i razliku u obimu.
[Tabela mapiranja](../examples/ingest/learning-commons/fraction-addition/mappings.csv) ·
[Tatsuoka, Tabela 2](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=32) ·
[Common Core, standardi za razlomke](https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf#page=30)

CQ6 pokazuje kako se atribut uklapa u progresije. Za `A3` daje standard
`5.NF.A.1`, na koji se nadovezuje pet standarda i koji vodi ka jednom
(`5.NF.A.2`, tekstualni zadaci). Četiri od tih pet su povezana sa drugim
atributima testa (A1, A2, A4, A5, A7). Na primer, `A5` je povezan sa
standardom o ekvivalentnim razlomcima (`4.NF.A.1`), koji u Math Coherence
Map vodi ka standardu `5.NF.A.1` povezanom sa `A3`. [Upit CQ6](../queries/cq6-learning-commons.rq)

### QUERY

QUERY gradi strukturu ispitivanjem eksperta: da li neuspeh na jednom zadatku
(ili skupu zadataka) znači i neuspeh na drugom. Alat iz zabeleženih odgovora
izvodi relaciju preduslova, a kada se pita o skupovima i prostor znanja.
Pitanja čiji odgovor sledi iz prethodnih preskače, a protivrečne odgovore
odbija.

- **Objavljeni primer.** Ponovljen je postupak iz Tabele 3 rada Falmagnea i
  saradnika (1990), nad pet zadataka. Dobijene su tri veze preduslova ka
  zadatku 5 i 15 stanja iz jednačine (4). CQ3 to poredi sa početnom
  relacijom sa Slike 1 istog rada: tri veze su zajedničke, a tri postoje samo
  na Slici 1.
- **Pilot.** Model Codex je odgovarao umesto eksperta nad četiri Tatsuoka
  zadatka. Rezultat je relacija od pet veza.

### Dve metode nad istim odgovorima: IITA i ITA

IITA (paket DAKS) je pokrenuta u tri verzije, a ITA (paket pks) kao druga
metoda. ITA prihvata vezu a → b ako je najviše L učenika rešilo b, a nije
rešilo a. Prag L bira sama metoda. Za razliku od IITA, ne modeluje slučajne
greške i pogađanje.

Na simuliranim podacima sve metode vraćaju lanac iz kog su odgovori
simulirani (a → b → c, d nezavisan). Na PISA podacima IITA verzije 1 i 2 daju
istu relaciju, sa 9 veza u zatvorenju (a → b → c, pa c → d i c → e). IITA
verzija 3 zadržava 4 od tih veza, a ITA (L = 15) 5. Nijedna ne dodaje novu
vezu.

| Referenca | Poredi se | Preciznost | Odziv | F1 | SHD |
|---|---|---:|---:|---:|---:|
| IITA v1 | IITA v3 | 1,0 | 0,444 | 0,615 | 5 |
| IITA v2 | ITA | 1,0 | 0,556 | 0,714 | 4 |

Metode se slažu oko toga koji zadaci prethode zadacima d i e, osim za vezu
c → d. Razlikuju se kod redosleda zadataka a, b i c, koji ITA ne navodi.
CQ5 sve ove strukture grupiše po istim odgovorima. Koja od njih bolje
objašnjava odgovore pitanje je za pristup C, na platformi.

---

## 8. Provera ispravnosti

- **Testovi bez skladišta.** Automatizovani testovi rade bez Dockera i
  Virtuosa. Proveravaju da se svako pravilo modela aktivira na namerno
  pokvarenom primeru, da se svi fajlovi u `data/` ponovo prave bajt za bajt
  isti, da kružni put kroz graf čuva hash i da mere daju ručno izračunate
  rezultate. Ugovor sa platformom proverava se nad njenim pravim kodom.
- **Dva SPARQL engine-a.** Očekivani rezultati upita proveravaju se na
  Virtuosu, a u testovima i preko biblioteke rdflib. Drugi engine je pronašao
  grešku: stari CQ3 je u grani `UNION`-a koristio promenljivu vezanu van te
  grane. Virtuoso to prihvata, a standardni SPARQL ne, pa bi isti upit na
  drugom skladištu tiho vratio prazan rezultat.
- **Virtuoso.** Svih osam CQ upita daje očekivane rezultate nad stvarnim
  podacima u Virtuosu 7.2.17. API daje iste odgovore iz Virtuosa i iz fajlova.
- **Ceo krug.** `tools/e2e.py` nad pokrenutim sistemom prolazi put od
  odgovora učenika do izvoza nazad na platformu (odeljak 5) i na kraju
  uklanja strukture koje je uvezao.
- **Izvoz (T11).** Ekspertska Q-matrica izvezena iz Virtuosa učitana je u R
  paket CDM 8.3-14 i Python paket flexpydcm 0.0.1. Svih 19 zadataka, 9
  atributa i 171 vrednost ostali su isti i u istom redosledu. Relacije i
  prostori znanja izvezeni iz grafa prolaze kroz pakete platforme bez
  promene. [Postupak](../examples/export/qmatrix/README.md)

---

## 9. Šta još nije urađeno

| | Stanje |
|---|---|
| Demonstracija (T13) | nije počela; svih sedam pitanja na jednom mestu, kroz veb platforme |
| Namespace | `https://example.org/` je privremen |

Za opštiji zaključak o LLM Q-matricama potrebno je više testova i modela, uz
zabeležene postavke modela. Od mera nedostaju Krippendorffova alfa,
konsenzus struktura, intervali poverenja i poređenje na različitim nivoima,
npr. zadaci naspram standarda, za koje su potrebna preslikavanja.

---

## 10. Zaključak

Projekat je napravio zajednički graf znanja u kome Q-matrice, relacije
preduslova, prostori znanja i progresije učenja iz pet vrsta izvora stoje
pod istim modelom: od eksperta, jezičkih modela, QUERY postupka, metoda nad
odgovorima učenika i Learning Commons-a. Uz svaku strukturu stoji njeno
poreklo. Na svih sedam pitanja odgovara upit nad stvarnim podacima, izvoz je
proveren u R i Python paketima, a graf i KST platforma rade zajedno,
pokrenuti jednom komandom.

Tri odluke su to omogućile:

- **Svaka struktura u svom imenovanom grafu, poreklo u posebnom.** Verzije
  iste strukture zato stoje jedna pored druge i porede se direktno, a da se
  nijedna ne menja.
- **Model ne prepušta ništa zaključivanju.** Q-matrica deklariše opseg, pa
  nula ima značenje i pod pretpostavkom otvorenog sveta. Zatvorenja
  relacija čuvaju se pri upisu, pa se strukture porede po onome što
  impliciraju, a ne po tome kako su zapisane.
- **Skladište se pravi iz repozitorijuma.** Svaki izvor ulazi preko svog
  adaptera i istih provera, pa je sadržaj grafa uvek ponovljiv i proveren.

Već prvi podaci pokazuju zašto je takav graf potreban. Jezički modeli su vrlo
dosledni sami sa sobom, ali se od eksperta razlikuju na isti način u svakom
pokretanju. Četiri od tih razlika pokazale su se kao greška u samoj
objavljenoj ekspertskoj matrici. Ispravka je ušla kao nova verzija, a
original je ostao. Različite metode, pa i različite verzije iste metode,
daju nad istim odgovorima različite relacije preduslova. Atributi testa se
preko Learning Commons-a povezuju sa progresijama standarda, ali ta
preslikavanja su za sada samo predlozi. Nijedna od ovih razlika ne bi bila
vidljiva bez struktura sačuvanih jedna pored druge, sa poreklom koje kaže
odakle svaka potiče.

Rezultati su ograničeni: jedan test i jedan prompt za jezičke modele, mali
PISA skup i nepotvrđena preslikavanja. Zato ih ne treba čitati kao zaključke
o metodama, nego kao pokazatelj da graf može da ih nosi. Grupa time dobija
ono što je bio cilj projekta: zajedničku, uporedivu i ponovo upotrebljivu
osnovu, u koju se novi testovi, modeli i metode dodaju bez izmene modela.

---

## Izvori

- Abu-Salih, B., Alotaibi, S. (2024). A systematic literature review of
  knowledge graph construction and application in education. *Heliyon*,
  10(3), e25383. <https://doi.org/10.1016/j.heliyon.2024.e25383>
- Carroll, J. J., Bizer, C., Hayes, P., Stickler, P. (2005). Named graphs,
  provenance and trust. *Proceedings of the 14th International Conference on
  World Wide Web*, 613–622. <https://doi.org/10.1145/1060745.1060835>
- Cyganiak, R., Wood, D., Lanthaler, M. (ur.) (2014). *RDF 1.1 Concepts and
  Abstract Syntax*. W3C. <https://www.w3.org/TR/rdf11-concepts/>
- Doignon, J.-P., Falmagne, J.-C. (1985). Spaces for the assessment of
  knowledge. *International Journal of Man-Machine Studies*, 23(2), 175–196.
  <https://doi.org/10.1016/S0020-7373(85)80031-6>
- Doignon, J.-P., Falmagne, J.-C. (1999). *Knowledge Spaces*. Springer.
- Düntsch, I., Gediga, G. (1995). Skills and knowledge structures. *British
  Journal of Mathematical and Statistical Psychology*, 48(1), 9–27.
- Erling, O., Mikhailov, I. (2009). RDF support in the Virtuoso DBMS. U T.
  Pellegrini i sar. (ur.), *Networked Knowledge – Networked Media*. Springer.
  <https://doi.org/10.1007/978-3-642-02184-8_2>
- European Commission (b. d.). *ESCO: European Skills, Competences,
  Qualifications and Occupations*. <https://esco.ec.europa.eu/en/use-esco>
- Falmagne, J.-C., Koppen, M., Villano, M., Doignon, J.-P., Johannesen, L.
  (1990). Introduction to knowledge spaces: How to build, test, and search
  them. *Psychological Review*, 97(2), 201–224.
  <https://doi.org/10.1037/0033-295X.97.2.201>
- Fan, K., Bialo, J. A., Li, H. (2026). The use of AI tools to develop and
  validate Q-matrices. arXiv:2602.08796. <https://arxiv.org/abs/2602.08796>
- George, A. C., Robitzsch, A., Kiefer, T., Groß, J., Ünlü, A. (2016). The R
  package CDM for cognitive diagnosis models. *Journal of Statistical
  Software*, 74(2), 1–24. <https://doi.org/10.18637/jss.v074.i02>
- Groth, P., Gibson, A., Velterop, J. (2010). The anatomy of a
  nanopublication. *Information Services & Use*, 30, 51–56.
  <https://doi.org/10.3233/ISU-2010-0613>
- Heller, J., Stefanutti, L., Anselmi, P., Robusto, E. (2015). On the link
  between cognitive diagnostic models and knowledge space theory.
  *Psychometrika*, 80(4), 995–1019. <https://doi.org/10.1007/s11336-015-9457-x>
- Heller, J., Wickelmaier, F. (2013). Minimum discrepancy estimation in
  probabilistic knowledge structures. *Electronic Notes in Discrete
  Mathematics*, 42, 49–56. <https://doi.org/10.1016/j.endm.2013.05.145>
- Hogan, A. i sar. (2021). Knowledge graphs. *ACM Computing Surveys*, 54(4),
  71:1–71:37. <https://doi.org/10.1145/3447772>
- Koppen, M., Doignon, J.-P. (1990). How to build a knowledge space by
  querying an expert. *Journal of Mathematical Psychology*, 34(3), 311–331.
  <https://doi.org/10.1016/0022-2496(90)90035-8>
- Learning Commons (b. d.). *Math Coherence Map* (izvoz grafa v1.17.0).
  <https://docs.learningcommons.org/knowledge-graph/datasets/learning-progressions/math-coherence-map>
- Lebo, T., Sahoo, S., McGuinness, D. (ur.) (2013). *PROV-O: The PROV
  Ontology*. W3C. <https://www.w3.org/TR/prov-o/>
- Miles, A., Bechhofer, S. (ur.) (2009). *SKOS Simple Knowledge Organization
  System Reference*. W3C. <https://www.w3.org/TR/skos-reference/>
- Moreau, L., Missier, P. (ur.) (2013). *PROV-DM: The PROV Data Model*. W3C.
  <https://www.w3.org/TR/prov-dm/>
- Pan, L., Li, C., Li, J., Tang, J. (2017). Prerequisite relation learning
  for concepts in MOOCs. *Proceedings of ACL 2017*, 1447–1456.
  <https://doi.org/10.18653/v1/P17-1133>
- Rupp, A. A., Templin, J. (2008). The effects of Q-matrix misspecification
  on parameter estimates and classification accuracy in the DINA model.
  *Educational and Psychological Measurement*, 68(1), 78–96.
  <https://doi.org/10.1177/0013164407301545>
- Schrepp, M. (2003). A method for the analysis of hierarchical dependencies
  between items of a questionnaire. *Methods of Psychological Research
  Online*, 8(1), 43–79.
- Tatsuoka, K. K. (1983). Rule space: An approach for dealing with
  misconceptions based on item response theory. *Journal of Educational
  Measurement*, 20(4), 345–354.
  <https://doi.org/10.1111/j.1745-3984.1983.tb00212.x>
- Tatsuoka, K. K., Tatsuoka, M. M. (1992). *A Psychometrically Sound
  Cognitive Diagnostic Model: Effect of Remediation as Empirical Validity*
  (RR-92-38). Educational Testing Service. ERIC ED352386.
  <https://files.eric.ed.gov/fulltext/ED352386.pdf>
- Ünlü, A., Sargin, A. (2010). DAKS: An R package for data analysis methods
  in knowledge space theory. *Journal of Statistical Software*, 37(2), 1–31.
  <https://doi.org/10.18637/jss.v037.i02>
- Van Leeuwe, J. F. J. (1974). Item tree analysis. *Nederlands Tijdschrift
  voor de Psychologie*, 29, 475–484.
- W3C (2012). *OWL 2 Web Ontology Language Document Overview* (drugo
  izdanje). <https://www.w3.org/TR/owl2-overview/>
- W3C (2013). *SPARQL 1.1 Query Language*.
  <https://www.w3.org/TR/sparql11-query/>
- W3C (2014). *RDF 1.1 TriG*. <https://www.w3.org/TR/trig/>
- Wilkinson, M. D. i sar. (2016). The FAIR Guiding Principles for scientific
  data management and stewardship. *Scientific Data*, 3, 160018.
  <https://doi.org/10.1038/sdata.2016.18>
- flexpydcm 0.0.1 (Python paket). <https://pypi.org/project/flexpydcm/0.0.1/>
