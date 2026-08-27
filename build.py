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
        m["widget"] = lade_widget(m.get("datei"))
    sportarten = lade_yaml("sportarten.yml")
    sponsoren = lade_yaml("sponsoren.yml")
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
        "beitraege": beitraege,
        "jahr": datetime.now().year,
        "basis_url": BASIS_URL,
    }

    if ZIEL.exists():
        shutil.rmtree(ZIEL)
    ZIEL.mkdir()

    seiten = {"index.html": "index", "sportarten.html": "sportarten"}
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
            for p in ("/", "/sportarten")
        )
        + "</urlset>\n",
        encoding="utf-8",
    )

    aktive = sum(1 for m in config["fussball_de"]["mannschaften"] if m["widget"])
    if config["fussball_de"]["vereinswidget"]:
        aktive += 1
    print(f"\nFertig. {len(sportarten)} Abteilungen, {len(beitraege)} Beiträge, "
          f"{len(sponsoren)} Partner, {aktive} Widgets -> dist/")


if __name__ == "__main__":
    main()
