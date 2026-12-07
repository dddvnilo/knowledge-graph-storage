# Ekspertska i AI Q-matrica za sabiranje razlomaka

Poređenje koristi 19 zadataka i devet atributa (`A1`–`A9)) iz istog testa.

- [Ekspertski CSV](expert.csv) prenosi vrednosti iz Tabele 2 izveštaja
  Kikumi K. Tatsuoke i Mauricea M. Tatsuoke iz 1992. godine. Original ima zadatke
  u kolonama, a CSV ih ima u redovima. Vrednosti su prenete za direktno
  objavljene zadatke 1–19. Izrazi zadataka potiču iz Dodatka I.
  [Tabela 2](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=32) ·
  [Dodatak I](https://files.eric.ed.gov/fulltext/ED352386.pdf#page=49)
- [AI CSV](llm.csv) je dostavljeni odgovor na prompt sa istim zadacima i
  opisima atributa. Za ovo pokretanje je korisnik naknadno naveo model
  **GPT-6 Sol**, sa javnim identifikatorom `gpt-6-sol`. [Izvorni zapis
  porekla](ai-qmatrica-provenijencija.json) čuva prompt i stanje pre dopune
  naziva modela. Vreme generisanja i parametri pokretanja su nepoznati.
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
