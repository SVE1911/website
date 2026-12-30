#!/usr/bin/env python3
"""
Baut die Website aus den Dateien in data/ und templates/ nach dist/.

Aufruf:  python build.py
Ergebnis: dist/index.html, dist/sportarten.html, dist/css/, dist/img/

Es gibt keinen Zwischenschritt und keine Datenbank. Wer die Seite aendern
will, aendert eine Datei in data/ und laesst diesen Befehl laufen. Auf
Cloudflare Pages passiert das automatisch bei jedem Commit.
"""

import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

WURZEL = Path(__file__).parent
DATEN = WURZEL / "data"
ZIEL = WURZEL / "dist"

BASIS_URL = "https://www.eintracht-osterwieck.de"


def lade_yaml(name):
    pfad = DATEN / name
    if not pfad.exists():
        sys.exit(f"FEHLER: {pfad} fehlt.")
    with pfad.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def lade_widget(dateiname):
    """Liest einen fussball.de-Widget-Code aus data/widgets/.

    Der Code ist mehrzeiliges HTML und laesst sich in YAML nur mit strenger
    Einrueckung unterbringen. Deshalb liegt er in eigenen Dateien: einfach
    hineinkopieren, fertig. Fehlt die Datei oder steht nur ein Kommentar
    darin, gilt das Widget als nicht hinterlegt.
    """
    if not dateiname:
        return ""
    pfad = DATEN / "widgets" / dateiname
    if not pfad.exists():
        return ""
    inhalt = pfad.read_text(encoding="utf-8")
    ohne_kommentare = re.sub(r"<!--.*?-->", "", inhalt, flags=re.S).strip()
    return inhalt.strip() if ohne_kommentare else ""


WIDGET_SEITE = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="robots" content="noindex">
<style>
  html,body{margin:0;padding:0;background:#fff;
    font-family:'Inter',Helvetica,Arial,sans-serif;font-size:16px;color:#222}
</style>
</head><body>
%s
</body></html>
"""


def schreibe_widget_seiten(fb, ziel):
    """Jedes Widget bekommt eine eigene Miniseite unter /widget/.

    Grund: Das Ladeskript von fussball.de durchsucht das Dokument nur beim
    Seitenaufbau nach Behaeltern. Wird der Behaelter spaeter per Klick
    eingesetzt, bleibt er leer. In einer eigenen Seite, die erst nach dem
    Klick in einem Rahmen geladen wird, laeuft das Skript normal ab - und
    ohne Klick geht weiterhin keine Anfrage an fussball.de.
    """
    ordner = ziel / "widget"
    ordner.mkdir(parents=True, exist_ok=True)
    geschrieben = 0

    def eine(name, code):
        nonlocal geschrieben
        if not code:
            return ""
        (ordner / f"{name}.html").write_text(WIDGET_SEITE % code, encoding="utf-8")
        geschrieben += 1
        return f"/widget/{name}.html"

    fb["vereinswidget_url"] = eine("verein", fb.get("vereinswidget", ""))
    for i, m in enumerate(fb.get("mannschaften", [])):
        # Eine Mannschaft kann mehrere Widgets haben, etwa Spiele, Kader
        # und Spielberichte. Jedes bekommt eine eigene Miniseite.
        ansichten = []
        for j, w in enumerate(m.get("widgets") or []):
            url = eine(f"team-{i}-{j}", w.get("code", ""))
            if url:
                ansichten.append({"titel": w.get("titel", "Spiele"), "url": url})
        m["ansichten"] = ansichten
        m["url"] = ansichten[0]["url"] if ansichten else ""

    # Solange keine Mannschaftsdatei gefuellt ist, bleibt der ganze
    # Umschalter aus dem Layout. Er kommt automatisch zurueck, sobald
    # eine Datei unter data/widgets/ Inhalt hat.
    fb["hat_teamwidgets"] = any(m.get("url") for m in fb.get("mannschaften", []))
    return geschrieben


STUFEN = [
    ("premium", "Hauptpartner"),
    ("partner", "Partner"),
    ("bande", "Bandenpartner"),
    ("eintracht100", "Eintracht 100 · Förderpool Jugend"),
    ("", "Partner"),
]


def gruppieren(sponsoren):
    """Ordnet die Partner nach den Stufen aus dem Sponsorenkonzept.

    Gibt nur belegte Gruppen zurueck. Ist alles in einer Gruppe, wird sie
    ohne Ueberschrift gezeigt - dann wirkt die Seite nicht unnoetig
    verschachtelt, solange die Stufen noch nicht zugeordnet sind.
    """
    gruppen = []
    for schluessel, titel in STUFEN:
        drin = [s for s in sponsoren if (s.get("stufe") or "") == schluessel]
        if drin:
            gruppen.append({"schluessel": schluessel, "titel": titel, "partner": drin})
    unbekannt = [s for s in sponsoren
                 if (s.get("stufe") or "") not in {k for k, _ in STUFEN}]
    if unbekannt:
        namen = ", ".join(s.get("name", "?") for s in unbekannt)
        print(f"  WARNUNG: unbekannte Stufe bei {namen}")
        gruppen.append({"schluessel": "", "titel": "Partner", "partner": unbekannt})
    return gruppen


def lade_instagram():
    """Fehlt die Datei oder ist sie kaputt, baut die Seite trotzdem."""
    pfad = DATEN / "instagram.json"
    if not pfad.exists():
        print("  Hinweis: data/instagram.json fehlt, Abschnitt bleibt leer.")
        return []
    try:
        with pfad.open(encoding="utf-8") as f:
            return json.load(f).get("beitraege", [])
    except (json.JSONDecodeError, OSError) as e:
        print(f"  WARNUNG: instagram.json nicht lesbar ({e}), Abschnitt bleibt leer.")
        return []


def pruefe(sportarten):
    """Findet Tippfehler in den Daten, bevor sie online gehen."""
    probleme = []
    erlaubt = {"spielbetrieb", "training", "kurse", "aufbau"}
    ids = set()
    for s in sportarten:
        for feld in ("id", "name", "status", "status_text", "kurz", "text", "bild"):
            if not s.get(feld):
                probleme.append(f"{s.get('id', '?')}: Feld '{feld}' fehlt")
        for team in s.get("teams") or []:
            for feld in ("name", "zeiten"):
                if not team.get(feld):
                    probleme.append(
                        f"{s.get('id')}: Team '{team.get('name', '?')}' ohne '{feld}'")
        if s.get("status") not in erlaubt:
            probleme.append(f"{s.get('id')}: status '{s.get('status')}' unbekannt")
        if s.get("id") in ids:
            probleme.append(f"id '{s.get('id')}' doppelt vergeben")
        ids.add(s.get("id"))
    return probleme


def main():
    config = lade_yaml("config.yml")
    fb = config["fussball_de"]
    fb["vereinswidget"] = lade_widget(fb.get("vereinswidget_datei"))
    for m in fb.get("mannschaften", []):
        # je Mannschaft koennen mehrere Widgets hinterlegt sein
        for w in m.get("widgets") or []:
            w["code"] = lade_widget(w.get("datei"))
    sportarten = lade_yaml("sportarten.yml")
    sponsoren = lade_yaml("sponsoren.yml")
    verein = lade_yaml("verein.yml")
    ratsgarten = lade_yaml("ratsgarten.yml")
    beitraege = lade_instagram()

    probleme = pruefe(sportarten)
    if probleme:
        print("Fehler in data/sportarten.yml:")
        for p in probleme:
            print("  -", p)
        sys.exit(1)

    env = Environment(
        loader=FileSystemLoader(WURZEL / "templates"),
        undefined=StrictUndefined,
        autoescape=False,   # Widget-Code von fussball.de muss durchgereicht werden
        trim_blocks=True,
        lstrip_blocks=True,
    )

    gemeinsam = {
        "v": config["verein"],
        "design": config["design"],
        "hinweis": config.get("hinweisleiste") or {"text": ""},
        "kopf": config["kopfbereich"],
        "fb": config["fussball_de"],
        "sportarten": sportarten,
        "sponsoren": sponsoren,
        **verein,
        **ratsgarten,
        "sponsorengruppen": gruppieren(sponsoren),
        "beitraege": beitraege,
        "jahr": datetime.now().year,
        "basis_url": BASIS_URL,
    }

    if ZIEL.exists():
        shutil.rmtree(ZIEL)
    ZIEL.mkdir()

    anzahl_widgets = schreibe_widget_seiten(config["fussball_de"], ZIEL)

    seiten = {"index.html": "index", "sportarten.html": "sportarten",
              "impressum.html": "impressum", "datenschutz.html": "datenschutz",
              "verein.html": "verein",
              "ratsgarten.html": "ratsgarten"}
    for datei, kennung in seiten.items():
        html = env.get_template(datei).render(seite=kennung, **gemeinsam)
        (ZIEL / datei).write_text(html, encoding="utf-8")
        print(f"  {datei:20} {len(html):>7} Zeichen")

    shutil.copytree(WURZEL / "static", ZIEL, dirs_exist_ok=True)
    for extra in ("_redirects", "_headers"):
        if (WURZEL / extra).exists():
            shutil.copy(WURZEL / extra, ZIEL / extra)

    (ZIEL / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {BASIS_URL}/sitemap.xml\n", encoding="utf-8"
    )
    heute = datetime.now().strftime("%Y-%m-%d")
    (ZIEL / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(
            f"  <url><loc>{BASIS_URL}{p}</loc><lastmod>{heute}</lastmod></url>\n"
            for p in ("/", "/sportarten", "/verein", "/ratsgarten")
        )
        + "</urlset>\n",
        encoding="utf-8",
    )

    print(f"\nFertig. {len(sportarten)} Abteilungen, {len(beitraege)} Beiträge, "
          f"{len(sponsoren)} Partner, {anzahl_widgets} Widgets -> dist/")


if __name__ == "__main__":
    main()
