# Firmen-Anreicherung (HQ-Land, Beschreibung & Mitarbeiteranzahl)

Eine kleine Webseite, mit der du eine Excel-Liste von Unternehmen hochlädst und
eine angereicherte Excel zurückbekommst – mit:

- **HQ-Land** (Land des Hauptsitzes)
- **Kurzbeschreibung** des Unternehmens
- **Mitarbeiteranzahl** (per Suchmaschinen-/LinkedIn-Snippet-Auswertung)

Die Daten stammen ausschließlich aus **kostenlosen Quellen** (Firmenwebseite +
DuckDuckGo-Suche), es wird **kein API-Key** benötigt.

## Eingabe-Excel

Die hochgeladene Datei braucht mindestens eine dieser Spalten:

| Name              | Webseite          |
|-------------------|-------------------|
| Beispiel GmbH     | beispiel.de       |
| Muster AG         | https://muster.com|

Erkannt werden auch alternative Spaltennamen wie `Unternehmen`, `Firma`,
`Company` bzw. `Website`, `URL`, `Homepage`.

## Lokal starten

```bash
# 1. Abhängigkeiten installieren (einmalig)
pip install -r requirements.txt

# 2. App starten
python app.py

# 3. Im Browser öffnen
#    http://127.0.0.1:5000
```

Excel hochladen → Fortschritt abwarten → Ergebnis-Excel herunterladen.

## Ergebnis-Excel

| Name | Webseite | HQ-Land | Beschreibung | Mitarbeiteranzahl | Hinweis |
|------|----------|---------|--------------|-------------------|---------|

Die Spalte **Hinweis** zeigt an, falls ein Wert nicht ermittelt werden konnte
(z. B. „Mitarbeiterzahl nicht gefunden").

## Wichtiger Hinweis zur Genauigkeit

LinkedIn blockiert direktes Scraping aktiv. Diese App wertet daher nur
öffentliche Such-Snippets aus. Die Ergebnisse sind **Richtwerte** und sollten
stichprobenartig geprüft werden. Für höhere Genauigkeit ließe sich die
Anreicherung später auf eine API (z. B. Claude API) umstellen.
