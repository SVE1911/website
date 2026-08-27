# Website SV Eintracht 1911 Osterwieck e.V.

Statische Website ohne Server, ohne Datenbank, ohne laufende Kosten.
Inhalte kommen aus drei Quellen:

| Inhalt | Quelle | Pflegeaufwand |
|---|---|---|
| Neuigkeiten | Instagram, automatisch 4×/Tag | keiner |
| Spielplan, Tabelle, Ergebnisse | fussball.de-Widgets | keiner |
| Trainingszeiten, Abteilungen, Partner | `data/*.yml` | ~1×/Saison |

## Wo ändere ich was?

| Ich will … | Datei |
|---|---|
| Trainingszeit oder Ansprechpartner ändern | `data/sportarten.yml` |
| Vereinsfarbe ändern | `data/config.yml` → `design.vereinsfarbe` |
| Text der schwarzen Leiste oben ändern | `data/config.yml` → `hinweisleiste` |
| Sponsor hinzufügen | `data/sponsoren.yml` |
| fussball.de-Widget einsetzen | `data/config.yml` → `fussball_de` |
| Kopfbild austauschen | `static/img/kopfbild.jpg` überschreiben |
| Layout ändern | `templates/*.html`, `static/css/site.css` |

**Trainingszeiten stehen genau an einer Stelle.** Sie erscheinen daraus
gleichzeitig auf der Startseite (Kacheln) und auf `/sportarten`.

## Lokal bauen und ansehen

```bash
pip install -r requirements.txt
python build.py
cd dist && python -m http.server 8000
# dann http://localhost:8000 im Browser öffnen
```

Wichtig: **Nicht** die Datei direkt im Browser öffnen. Die Seite benutzt
absolute Pfade wie `/css/site.css`, das funktioniert nur über einen Server.

Der Build bricht mit einer Meldung ab, wenn in `sportarten.yml` ein Feld
fehlt oder ein `status` falsch geschrieben ist. Das ist Absicht – so geht
kein kaputter Stand online.

## Bei Cloudflare Pages einrichten

1. Repository bei GitHub anlegen und hochladen
2. Cloudflare → Workers & Pages → Create → Pages → Connect to Git
3. Einstellungen:
   - **Build command:** `pip install -r requirements.txt && python build.py`
   - **Build output directory:** `dist`
4. Nach dem ersten Deploy unter *Custom domains* zunächst
   `neu.eintracht-osterwieck.de` hinzufügen und den angezeigten
   CNAME-Eintrag beim Registrar setzen

Falls Cloudflare kein Python bereitstellt: `python build.py` stattdessen im
Workflow `build.yml` laufen lassen, `dist/` mit committen und in Cloudflare
als Build command `echo skip` eintragen.

## Benötigte Secrets in GitHub

Unter *Settings → Secrets and variables → Actions*:

| Name | Wofür | Pflicht |
|---|---|---|
| `IG_TOKEN` | Instagram-Zugriff | ja, für den Abruf |
| `GH_PAT` | damit der Token sich selbst erneuern kann | nein, aber empfohlen |

Ohne `GH_PAT` muss der Token alle 60 Tage von Hand ersetzt werden. Das
vergisst man garantiert – dann steht das Karussell still.

## Instagram einrichten

1. Konto auf **Business oder Creator** umstellen (kostenlos, umkehrbar).
   Creator, falls Musik in Reels wichtig ist.
2. In `developers.facebook.com` eine App anlegen, Instagram-Produkt hinzufügen,
   Anmeldeweg *Instagram API with Instagram Login*
3. Vereinskonto als Tester hinzufügen, Einladung in Instagram annehmen
4. Long-lived Token erzeugen und als Secret `IG_TOKEN` eintragen
5. Workflow „Instagram-Beiträge holen" einmal per Hand starten

Bilder werden dabei **herunterladen und ins Repository gelegt**, nicht
verlinkt. Zwei Gründe: Die Bild-URLs von Instagram verfallen nach wenigen
Tagen, und verlinkte Bilder würden Besucherdaten an Meta senden – damit
wäre ein Cookie-Banner nötig.

## fussball.de-Widgets

1. Auf `next.fussball.de/widgets` einloggen, Widget erstellen
2. Bei „Website" die Domain **exakt** eintragen, mit `https://`, ohne Pfad
3. „Code anzeigen", Code in `data/config.yml` einsetzen

Das Widget funktioniert nur auf der dort registrierten Domain. Lokal bleibt
es leer, das ist kein Fehler. Die Widgets laden erst auf Klick des Besuchers –
deshalb braucht die Seite kein Cookie-Banner.

Zeitfenster beachten: Das Vereinswidget zeigt alle Mannschaften, aber nur
drei Tage zurück und vier Tage vorwärts.

## Wenn etwas nicht funktioniert

| Symptom | Ursache |
|---|---|
| Build bricht ab mit „Feld fehlt" | Tippfehler in `data/sportarten.yml`, Meldung nennt die Zeile |
| Karussell leer | `IG_TOKEN` fehlt oder abgelaufen; Workflow-Protokoll ansehen |
| Widget bleibt leer | Domain im Widget-Center falsch, oder Zeitfenster leer |
| Seite ohne Gestaltung | Datei direkt geöffnet statt über einen Server |
| Bilder fehlen | Platzhalter aus `static/img/` wurden noch nicht ersetzt |

## Noch zu tun

- [ ] Echte Vereinsfarbe in `data/config.yml`
- [ ] Logo in Originalgröße nach `static/img/logo.png`
- [ ] Kopfbild und neun Sportarten-Bilder ersetzen (Platzhalter zeigen das Format)
- [ ] Trainingszeiten für Fußball Herren, Jugend und Darts ergänzen
- [ ] Mannschaftsliste in `data/config.yml` an den tatsächlichen Spielbetrieb anpassen
- [ ] `_redirects` um die restlichen alten Wix-Adressen ergänzen
- [ ] Seiten `/impressum` und `/datenschutz` anlegen (im Fußbereich verlinkt)
- [ ] Rollenadressen statt privater Nummern erwägen, z. B. `tischtennis@…`

## Rechtliches, kurz

Impressum und Datenschutzerklärung müssen eigene Seiten bleiben und aus dem
Fußbereich erreichbar sein. In der Datenschutzerklärung gehören genannt:
Hosting bei Cloudflare, die Einbettung von fussball.de nach Klick, und die
Schriftart von Google Fonts. Letztere lässt sich vermeiden, indem die beiden
Schriftdateien lokal nach `static/` gelegt werden – dann fällt der Punkt weg.
