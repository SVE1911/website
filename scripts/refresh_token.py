#!/usr/bin/env python3
"""
Verlaengert den Instagram-Token.

Der Token laeuft nach etwa 60 Tagen ab. Er muss vorher einmal benutzt und
verlaengert werden, sonst ist er weg und muss von Hand neu erzeugt werden.
Deshalb laeuft dieses Skript woechentlich.

Das Ergebnis wird in GITHUB_OUTPUT geschrieben, der Workflow legt es
anschliessend als neues Secret ab.
"""

import os
import sys

import requests

API = "https://graph.instagram.com/refresh_access_token"


def main():
    tok = os.environ.get("IG_TOKEN", "").strip()
    if not tok:
        sys.exit("FEHLER: IG_TOKEN ist nicht gesetzt.")

    r = requests.get(
        API, params={"grant_type": "ig_refresh_token", "access_token": tok}, timeout=30
    )
    if r.status_code != 200:
        sys.exit(
            "FEHLER: Token konnte nicht verlängert werden "
            f"({r.status_code}): {r.text[:400]}\n"
            "Wenn der Token abgelaufen ist, muss er im Meta-Entwicklerportal "
            "neu erzeugt und als Secret IG_TOKEN eingetragen werden."
        )

    daten = r.json()
    neu = daten.get("access_token")
    tage = int(daten.get("expires_in", 0)) // 86400
    if not neu:
        sys.exit(f"FEHLER: Antwort ohne Token: {daten}")

    print(f"Token verlängert, gültig für weitere {tage} Tage")

    ausgabe = os.environ.get("GITHUB_OUTPUT")
    if ausgabe:
        with open(ausgabe, "a", encoding="utf-8") as f:
            f.write(f"token={neu}\n")
            f.write(f"tage={tage}\n")
    else:
        print("Kein GITHUB_OUTPUT gesetzt. Neuer Token:")
        print(neu)


if __name__ == "__main__":
    main()
