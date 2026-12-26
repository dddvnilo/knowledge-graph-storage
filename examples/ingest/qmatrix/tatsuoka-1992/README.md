# Ekspertska i AI Q-matrica za sabiranje razlomaka

Poređenje koristi 19 zadataka i devet atributa (`A1`–`A9)) iz istog testa.

- [Ekspertski CSV](expert.csv) prenosi vrednosti iz Tabele 2 izveštaja
  Kikumi K. Tatsuoke i Mauricea M. Tatsuoke iz 1992. godine. Original ima zadatke
  u kolonama, a CSV ih ima u redovima. Vrednosti su prenete za direktno
  objavljene zadatke 1–19. Izrazi zadataka potiču iz Dodatka I.
  [Tabela 2](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=32) ·
  [Dodatak I](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=49)
- [AI CSV](llm.csv) je odgovor modela **GPT-6 Sol** (`gpt-6-sol`) na prompt
  sa istim zadacima i opisima atributa. Stefan je naknadno potvrdio model
  u projektnoj prepisci. [Izvorni zapis porekla](ai-qmatrica-provenijencija.json)
  čuva prompt i podatke zabeležene pri predaji. Vreme generisanja i
  parametri pokretanja su nepoznati.
  [OpenAI dokumentacija modela](https://developers.openai.com/api/docs/models/gpt-6-sol)

Obe matrice koriste iste identifikatore testa, zadataka i kompetencija.
Prateći podaci su u [ekspertskom JSON-u](expert.metadata.json) i
[AI JSON-u](llm.metadata.json).

## Rezultat poređenja

| Mera | Rezultat |
|---|---:|
| Upoređene ćelije | 171 |
| Poklapanja | 155 (90,6%) |
| Ekspert 1, AI 0 | 10 |
| Ekspert 0, AI 1 | 6 |
| Zadaci sa potpuno istim redom | 9 od 19 |
| Cohenova kapa | 0,805 |

Najviše razlika je kod atributa `A4` i `A6`, po pet. Rezultat opisuje
slaganje sa objavljenom ekspertskom matricom na ovom testu. Fajl
[differences.csv](generated/differences.csv) navodi svih 16 razlika,
upareno po broju zadatka i oznaci atributa.

## Ispravljena ekspertska matrica (v2)

U objavljenoj Tabeli 2 vrednosti za `A1` i `A2` ne odgovaraju opisima u dva
zadatka. `A1` traži da bar jedan sabirak ima ceo deo, a `A2` da ga imaju oba.

| Zadatak | Izraz | Po opisima `A1`, `A2` | Objavljeno `A1`, `A2` |
|---|---|---|---|
| 5 | `1/2 + 1 (10/7)` | 1, 0 | 0, 1 |
| 16 | `1 (2/5) + 3/5` | 1, 0 | 0, 1 |

U ostalih 17 zadataka vrednosti odgovaraju opisima. Verovatno su u radu
zamenjeni nazivi prva dva reda tabele. CSV je tačno prenet, pa
[objavljena matrica](expert.csv) ostaje nepromenjena.

[Ispravljena matrica](expert-v2.csv) je u grafu kao nova verzija,
`tatsuoka-1992-q-table2-items01-19-v2`, sa `prov:wasRevisionOf` ka objavljenoj.
Menja samo te četiri ćelije i uz svaku čuva obrazloženje. Pripisana je
projektnom timu, a ne autorima rada.

Modeli su ove ćelije popunili prema opisima, pa im je slaganje sa ispravljenom
matricom veće. Poredak modela je isti. Prosek po tri pilot pokretanja:

| Model | Kapa, objavljena | Kapa, ispravljena |
|---|---:|---:|
| GPT-6 Sol | 0,726 | 0,775 |
| Claude Sonnet 5.5 | 0,813 | 0,862 |

```bash
python -m ingest.qmatrix_csv --input examples/ingest/qmatrix/tatsuoka-1992/expert-v2.csv --metadata examples/ingest/qmatrix/tatsuoka-1992/expert-v2.metadata.json --output examples/ingest/qmatrix/tatsuoka-1992/generated/expert-v2-package.json
python -m ksgraph.qmatrix_package examples/ingest/qmatrix/tatsuoka-1992/generated/expert-v2-package.json --out-dir data/tatsuoka-1992 --lang sr --labels examples/ingest/qmatrix/tatsuoka-1992/labels.json
python tools/compare.py tatsuoka-1992-q-table2-items01-19-v2 tatsuoka-1992-q-claude-sonnet-5-5-pilot-r01
```

Čitljivi nazivi matrica, testa i šeme atributa su u [labels.json](labels.json).
Paket v0.1 ih nema, pa ih konverter čita odatle (`--labels`).

## Paketi za predaju

Priloženi su validirani [ekspertski paket](generated/expert-package.json) i
[AI paket](generated/llm-package.json). Provereni su i lokalnom konverzijom
u RDF pomoću postojećih funkcija projekta. Ponovno čitanje iz grafa vratilo
je iste vrednosti po zadatku i atributu.

Za ponovnu pripremu pokreni ove komande iz korena repozitorijuma, nakon
instalacije zavisnosti prema [uputstvu za čitač](../../../../ingest/README.md).

```powershell
$sourceDir = 'examples/ingest/qmatrix/tatsuoka-1992'
$outputDir = Join-Path $env:TEMP 'tatsuoka-1992-paketi'
foreach ($kind in @('expert', 'llm')) {
    .\.venv\Scripts\python.exe -m ingest.qmatrix_csv --input "$sourceDir/$kind.csv" --metadata "$sourceDir/$kind.metadata.json" --output "$outputDir/$kind-package.json"
}
.\.venv\Scripts\python.exe ingest/contracts/qmatrix_v0_1/proveri.py "$outputDir/expert-package.json" "$outputDir/llm-package.json"
```

## Pilot poređenje

U seriji od 13. decembra 2026. nalaze se tri pokretanja GPT-6 Sol i tri
pokretanja Claude Sonnet 5.5. Sačuvani su [izvorni CSV fajlovi](runs/source/)
sa završnim beleškama o pokretanju. [Pripremljeni CSV fajlovi i metapodaci](runs/)
sadrže tabelu odvojeno od zapisa o poreklu. JSON zapis čuva putanju i SHA-256
izvornog fajla, a [paketi v0.1](runs/generated/) čuvaju i SHA-256
pripremljene tabele. Datum pokretanja potiče iz beleške u izvornom fajlu.
Vreme pripreme paketa beleži se posebno. Član tima je proverio da su tri
Claude izlaza iz zasebnih razgovora.

RDF je uključen u zajedničko skladište preko `data/**/*.trig`. Za ponovnu
konverziju i poređenje iz korena repozitorijuma pokreni sledeće komande.

```powershell
$pilotDir = 'examples/ingest/qmatrix/tatsuoka-1992/runs'
$pilotPackages = @(Get-ChildItem "$pilotDir/generated/*-package.json" | ForEach-Object FullName)
.\.venv\Scripts\python.exe -m ksgraph.qmatrix_package @pilotPackages --out-dir data/tatsuoka-1992 --lang sr --labels examples/ingest/qmatrix/tatsuoka-1992/labels.json

$expert = 'tatsuoka-1992-q-table2-items01-19'
$gpt = 1..3 | ForEach-Object { 'tatsuoka-1992-q-gpt-6-sol-pilot-r{0:D2}' -f $_ }
$claude = 1..3 | ForEach-Object { 'tatsuoka-1992-q-claude-sonnet-5-5-pilot-r{0:D2}' -f $_ }
.\.venv\Scripts\python.exe tools/compare.py $expert @gpt @claude
.\.venv\Scripts\python.exe tools/compare.py @gpt --fleiss
.\.venv\Scripts\python.exe tools/compare.py @claude --fleiss
```

Prvo poređenje meri slaganje sa ekspertom za svako pokretanje. Dve komande
sa `--fleiss` mere slaganje tri pokretanja unutar svakog modela. Raniji
GPT-6 Sol izlaz iz `llm.csv` ima zaseban identifikator i izostavljen je iz
proseka serije. [Rezultati pilot poređenja](../../../../docs/izvestaj.md#ekspert-naspram-llm-a)
