#!/usr/bin/env python3
"""
Holt die letzten Instagram-Beitraege und legt sie samt Bildern ins Repository.

Warum die Bilder heruntergeladen werden:
Die Bild-URLs von Instagram sind nur wenige Tage gueltig. Wer sie direkt
verlinkt, hat spaeter leere Kacheln auf der Website. Ausserdem wuerden die
Besucher dabei Daten an Meta senden, was ein Cookie-Banner noetig machen wuerde.

Braucht die Umgebungsvariable IG_TOKEN (in GitHub als Secret hinterlegt).

Aufruf:  python scripts/fetch_instagram.py
Ergebnis: data/instagram.json und static/img/instagram/*.jpg
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ANZAHL = 9                      # so viele Beitraege zeigt das Karussell maximal
WURZEL = Path(__file__).resolve().parent.parent
ZIEL_JSON = WURZEL / "data" / "instagram.json"
ZIEL_BILDER = WURZEL / "static" / "img" / "instagram"
API = "https://graph.instagram.com"

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def token():
    t = os.environ.get("IG_TOKEN", "").strip()
    if not t:
        sys.exit("FEHLER: Umgebungsvariable IG_TOKEN ist nicht gesetzt.")
    return t


def hole_beitraege(tok):
    felder = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp"
    r = requests.get(
        f"{API}/me/media",
        params={"fields": felder, "limit": ANZAHL * 2, "access_token": tok},
        timeout=30,
    )
    if r.status_code != 200:
        sys.exit(f"FEHLER beim Abruf ({r.status_code}): {r.text[:400]}")
    return r.json().get("data", [])


def titel_aus_caption(caption):
    """Erste sinnvolle Zeile, Hashtags am Ende weg, auf Kachellaenge gekuerzt."""
    if not caption:
        return "Neuer Beitrag"
    zeilen = [z.strip() for z in caption.splitlines() if z.strip()]
    text = next((z for z in zeilen if not z.startswith("#")), zeilen[0])
    woerter = [w for w in text.split() if not w.startswith("#")]
    text = " ".join(woerter)
    if len(text) > 110:
        text = text[:107].rsplit(" ", 1)[0] + "…"
    return text


def datum_anzeige(iso):
    d = datetime.fromisoformat(iso.replace("+0000", "+00:00"))
    return f"{d.day}. {MONATE[d.month - 1]}"


def lade_bild(url, ziel):
    """Nur laden, was noch nicht da ist. Spart Laufzeit und Commits."""
    if ziel.exists() and ziel.stat().st_size > 0:
        return True
    try:
        r = requests.get(url, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"  WARNUNG: Bild nicht geladen ({e})")
        return False
    ziel.write_bytes(r.content)
    return True


def main():
    tok = token()
    roh = hole_beitraege(tok)
    print(f"{len(roh)} Beiträge von der API erhalten")

    ZIEL_BILDER.mkdir(parents=True, exist_ok=True)
    beitraege, behalten = [], set()

    for p in roh:
        if len(beitraege) >= ANZAHL:
            break
        # Bei Videos und Reels gibt es ein Vorschaubild statt der Videodatei
        bild_url = p.get("thumbnail_url") or p.get("media_url")
        if not bild_url:
            continue

        name = f"{p['id']}.jpg"
        if not lade_bild(bild_url, ZIEL_BILDER / name):
            continue
        behalten.add(name)

        beitraege.append({
            "id": p["id"],
            "titel": titel_aus_caption(p.get("caption")),
            "datum": p["timestamp"][:10],
            "datum_anzeige": datum_anzeige(p["timestamp"]),
            "bild": f"/img/instagram/{name}",
            "link": p.get("permalink", ""),
        })

    if not beitraege:
        sys.exit("FEHLER: keine verwertbaren Beiträge. Alte Daten bleiben stehen.")

    # Bilder geloeschter Beitraege entfernen, damit das Repo nicht zulaeuft
    for datei in ZIEL_BILDER.glob("*.jpg"):
        if datei.name not in behalten:
            datei.unlink()
            print(f"  entfernt: {datei.name}")

    ZIEL_JSON.write_text(
        json.dumps(
            {
                "abgerufen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "konto": "eintrachtosterwieck",
                "beitraege": beitraege,
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(f"Fertig: {len(beitraege)} Beiträge geschrieben")


if __name__ == "__main__":
    main()
