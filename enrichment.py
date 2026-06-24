"""
Anreicherung von Firmendaten per kostenlosem Web-Scraping.

Pro Firma werden ermittelt:
  - Land des Headquarters (HQ-Land)
  - Kurze Beschreibung des Unternehmens
  - Mitarbeiteranzahl

Quellen (alle kostenlos, kein API-Key noetig):
  1. Wikipedia (Action-/REST-API) -> liefert strukturierte Firmendaten
     (Mitarbeiterzahl, Hauptsitz, Beschreibung). Hauptquelle.
  2. Firmenwebseite (meta-description, sichtbarer Text) -> Fallback fuer
     Beschreibung und Land.
  3. Top-Level-Domain der Webadresse -> letzter Fallback fuers Land.

Hinweis: LinkedIn blockiert direktes Scraping aktiv und liefert keine
zuverlaessigen Ergebnisse. Wikipedia nennt die offiziellen Mitarbeiterzahlen
der Unternehmen, was dem gewuenschten Wert entspricht. Alle Ergebnisse sind
Richtwerte und sollten stichprobenartig geprueft werden.
"""

import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "de,en;q=0.9",
}

REQUEST_TIMEOUT = 12  # Sekunden pro HTTP-Anfrage


# ---------------------------------------------------------------------------
# Laender-Normalisierung (englisch/deutsch -> deutscher Name)
# ---------------------------------------------------------------------------

COUNTRY_TERMS = {
    "germany": "Deutschland", "deutschland": "Deutschland", "german": "Deutschland",
    "austria": "Österreich", "österreich": "Österreich", "oesterreich": "Österreich",
    "switzerland": "Schweiz", "schweiz": "Schweiz", "suisse": "Schweiz",
    "united states": "USA", "u.s.": "USA", "usa": "USA",
    "united states of america": "USA",
    "united kingdom": "Vereinigtes Königreich", "u.k.": "Vereinigtes Königreich",
    "england": "Vereinigtes Königreich", "great britain": "Vereinigtes Königreich",
    "britain": "Vereinigtes Königreich",
    "france": "Frankreich", "frankreich": "Frankreich",
    "italy": "Italien", "italien": "Italien",
    "spain": "Spanien", "spanien": "Spanien",
    "netherlands": "Niederlande", "niederlande": "Niederlande", "holland": "Niederlande",
    "belgium": "Belgien", "belgien": "Belgien",
    "luxembourg": "Luxemburg", "luxemburg": "Luxemburg",
    "denmark": "Dänemark", "dänemark": "Dänemark",
    "sweden": "Schweden", "schweden": "Schweden",
    "norway": "Norwegen", "norwegen": "Norwegen",
    "finland": "Finnland", "finnland": "Finnland",
    "poland": "Polen", "polen": "Polen",
    "czech republic": "Tschechien", "czechia": "Tschechien", "tschechien": "Tschechien",
    "ireland": "Irland", "irland": "Irland",
    "portugal": "Portugal",
    "canada": "Kanada", "kanada": "Kanada",
    "china": "China",
    "japan": "Japan",
    "india": "Indien", "indien": "Indien",
    "australia": "Australien", "australien": "Australien",
    "brazil": "Brasilien", "brasilien": "Brasilien",
    "mexico": "Mexiko", "mexiko": "Mexiko",
    "russia": "Russland", "russland": "Russland",
    "turkey": "Türkei", "türkei": "Türkei",
    "south korea": "Südkorea", "südkorea": "Südkorea",
    "singapore": "Singapur", "singapur": "Singapur",
    "hong kong": "Hongkong", "hongkong": "Hongkong",
    "israel": "Israel",
    "greece": "Griechenland", "griechenland": "Griechenland",
    "hungary": "Ungarn", "ungarn": "Ungarn",
    "romania": "Rumänien", "rumänien": "Rumänien",
    "ukraine": "Ukraine",
    "united arab emirates": "Vereinigte Arabische Emirate",
    "south africa": "Südafrika", "südafrika": "Südafrika",
    "new zealand": "Neuseeland", "neuseeland": "Neuseeland",
}

TLD_COUNTRY = {
    "de": "Deutschland", "at": "Österreich", "ch": "Schweiz", "us": "USA",
    "uk": "Vereinigtes Königreich", "co.uk": "Vereinigtes Königreich",
    "fr": "Frankreich", "it": "Italien", "es": "Spanien", "nl": "Niederlande",
    "be": "Belgien", "lu": "Luxemburg", "dk": "Dänemark", "se": "Schweden",
    "no": "Norwegen", "fi": "Finnland", "pl": "Polen", "cz": "Tschechien",
    "ie": "Irland", "pt": "Portugal", "ca": "Kanada", "cn": "China",
    "jp": "Japan", "in": "Indien", "au": "Australien", "br": "Brasilien",
    "mx": "Mexiko", "ru": "Russland", "tr": "Türkei", "kr": "Südkorea",
    "sg": "Singapur", "il": "Israel", "gr": "Griechenland", "hu": "Ungarn",
    "ro": "Rumänien", "ua": "Ukraine", "za": "Südafrika", "nz": "Neuseeland",
}


def _find_country_in_text(text):
    """Findet bekannte Laendernamen im Text und gibt den deutschen Namen zurueck."""
    if not text:
        return None
    low = " " + text.lower() + " "
    for term in sorted(COUNTRY_TERMS, key=len, reverse=True):
        if re.search(r"(?<![a-zäöü])" + re.escape(term) + r"(?![a-zäöü])", low):
            return COUNTRY_TERMS[term]
    return None


def _country_from_url(website):
    if not website:
        return None
    host = urllib.parse.urlparse(_normalize_url(website)).netloc.lower().split(":")[0]
    parts = host.split(".")
    if len(parts) >= 2 and ".".join(parts[-2:]) in TLD_COUNTRY:
        return TLD_COUNTRY[".".join(parts[-2:])]
    if parts and parts[-1] in TLD_COUNTRY:
        return TLD_COUNTRY[parts[-1]]
    return None


# ---------------------------------------------------------------------------
# HTTP-Hilfsfunktionen
# ---------------------------------------------------------------------------

def _normalize_url(url):
    url = (url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _domain(url):
    host = urllib.parse.urlparse(_normalize_url(url)).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _get_json(url, params):
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            return resp.json()
    except (requests.RequestException, ValueError):
        return None
    return None


# ---------------------------------------------------------------------------
# Wikipedia
# ---------------------------------------------------------------------------

def _clean_wikitext(s):
    """Entfernt Wiki-Markup (refs, Vorlagen, Links, Formatierung) aus einem Wert."""
    if not s:
        return ""
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^>]*/>", "", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", ", ", s, flags=re.I)
    # Vorlagen {{...}} mehrfach (verschachtelt) entfernen, Inhalt einfacher
    # Vorlagen wie {{nowrap|110,650}} aber behalten.
    s = re.sub(r"\{\{\s*(?:nowrap|nobr)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.I)
    for _ in range(4):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    # [[Link|Text]] -> Text  bzw. [[Text]] -> Text
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"'''?", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s).strip().strip(",").strip()
    return s


def _infobox_field(wikitext, keys):
    """Liest ein Infobox-Feld (erstes passendes Schluesselwort) aus Wikitext."""
    for key in keys:
        m = re.search(
            r"\|\s*" + re.escape(key) + r"\s*=\s*((?:[^\n]|\n(?!\s*[|}]))*)",
            wikitext, flags=re.I,
        )
        if m:
            val = _clean_wikitext(m.group(1))
            if val:
                return val
    return None


def _wiki_search_title(name, lang):
    """Sucht den besten Wikipedia-Artikel-Titel fuer eine Firma."""
    data = _get_json(
        f"https://{lang}.wikipedia.org/w/api.php",
        {"action": "query", "list": "search", "srsearch": name,
         "format": "json", "srlimit": 3},
    )
    if not data:
        return []
    return [h["title"] for h in data.get("query", {}).get("search", [])]


def _wiki_summary(title, lang):
    """REST-API-Zusammenfassung (Beschreibungstext)."""
    try:
        resp = requests.get(
            f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/"
            + urllib.parse.quote(title.replace(" ", "_")),
            headers=HEADERS, timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json().get("extract", "")
    except (requests.RequestException, ValueError):
        return ""
    return ""


def _wiki_infobox(title, lang):
    """Liefert den Wikitext der Einleitungs-Section (mit Infobox)."""
    data = _get_json(
        f"https://{lang}.wikipedia.org/w/api.php",
        {"action": "parse", "page": title, "prop": "wikitext",
         "section": 0, "format": "json"},
    )
    if not data or "parse" not in data:
        return ""
    return data["parse"]["wikitext"]["*"]


def _wiki_lookup(name, website, lang):
    """
    Sucht den passenden Wikipedia-Artikel und extrahiert Beschreibung, HQ-Land
    und Mitarbeiterzahl. Bevorzugt Treffer, deren Webseite zur Firma passt.
    Gibt (description, country, employees, matched_bool) zurueck.
    """
    titles = _wiki_search_title(name, lang)
    if not titles:
        return "", None, None, False

    dom = _domain(website) if website else ""
    chosen = None
    chosen_wt = ""

    for title in titles:
        wt = _wiki_infobox(title, lang)
        if dom:
            site_field = _infobox_field(wt, ["website", "homepage", "url", "Webpräsenz"])
            if site_field and dom in site_field.lower():
                chosen, chosen_wt = title, wt
                break
        if chosen is None:  # ersten Treffer als Fallback merken
            chosen, chosen_wt = title, wt

    matched = bool(dom) and dom in chosen_wt.lower()

    description = _wiki_summary(chosen, lang)

    # HQ-Land: direkte Laenderfelder, sonst aus Sitz/Standort ableiten.
    country = _infobox_field(chosen_wt, [
        "hq_location_country", "location_country", "country", "Staat",
    ])
    country = _find_country_in_text(country) if country else None
    if not country:
        loc = _infobox_field(chosen_wt, [
            "hq_location", "location", "headquarters", "Sitz",
            "hq_location_city", "locations",
        ])
        country = _find_country_in_text(loc) if loc else None

    employees = _infobox_field(chosen_wt, [
        "num_employees", "employees", "Mitarbeiterzahl", "Mitarbeiter",
    ])
    if employees:
        employees = employees[:60].strip()

    return description, country, employees, matched


# ---------------------------------------------------------------------------
# Firmenwebseite (Fallback fuer Beschreibung + Land)
# ---------------------------------------------------------------------------

def fetch_website_data(website):
    """Laedt die Firmenwebseite -> (meta-Beschreibung, sichtbarer Text)."""
    if not website:
        return "", ""
    try:
        resp = requests.get(_normalize_url(website), headers=HEADERS,
                            timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return "", ""
        html = resp.text
    except requests.RequestException:
        return "", ""

    soup = BeautifulSoup(html, "lxml")

    description = ""
    meta = (soup.find("meta", attrs={"name": "description"})
            or soup.find("meta", attrs={"property": "og:description"}))
    if meta and meta.get("content"):
        description = meta["content"].strip()
    if not description:
        for p in soup.find_all("p"):
            txt = p.get_text(" ", strip=True)
            if len(txt) > 60:
                description = txt
                break

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    return description[:500].strip(), text[:20000]


# ---------------------------------------------------------------------------
# Haupt-Einstiegspunkt pro Firma
# ---------------------------------------------------------------------------

def enrich_company(name, website):
    """
    Reichert eine Firma an und gibt ein Dict mit den Ergebnisfeldern zurueck.
    Wirft keine Exceptions nach aussen – Probleme landen in 'Hinweis'.
    """
    name = (name or "").strip()
    website = (website or "").strip()
    result = {"HQ-Land": "", "Beschreibung": "", "Mitarbeiteranzahl": "", "Hinweis": ""}
    if not name and not website:
        result["Hinweis"] = "Kein Name/keine Webseite angegeben"
        return result

    notes = []
    description = country = employees = None
    matched = False

    # 1) Wikipedia: erst Deutsch (schoenere Beschreibung), dann Englisch.
    query = name or _domain(website)
    if query:
        for lang in ("de", "en"):
            try:
                d, c, e, m = _wiki_lookup(query, website, lang)
            except Exception:
                d, c, e, m = "", None, None, False
            description = description or d
            country = country or c
            employees = employees or e
            matched = matched or m
            if description and country and employees:
                break

    # 2) Firmenwebseite als Fallback fuer Beschreibung + Land.
    if not description or not country:
        web_desc, web_text = fetch_website_data(website)
        if not description:
            description = web_desc
        if not country:
            country = _find_country_in_text(web_text)

    # 3) TLD als letzter Fallback fuers Land.
    if not country:
        country = _country_from_url(website)

    result["Beschreibung"] = (description or "")[:500].strip()
    result["HQ-Land"] = country or ""
    result["Mitarbeiteranzahl"] = employees or ""

    if not result["Beschreibung"]:
        notes.append("Beschreibung nicht gefunden")
    if not result["HQ-Land"]:
        notes.append("HQ-Land nicht gefunden")
    if not result["Mitarbeiteranzahl"]:
        notes.append("Mitarbeiterzahl nicht gefunden")
    if name and not matched and (employees or country):
        notes.append("Wikipedia-Treffer ungeprüft – bitte verifizieren")

    result["Hinweis"] = "; ".join(notes)
    return result
