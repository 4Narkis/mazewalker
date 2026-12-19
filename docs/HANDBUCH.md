# MazeWalker – Handbuch

## Starten
**Installieren auf Arch/Omarchy:** `yay -S mazewalker`, danach einmal `mazewalker --setup`. Updates kommen mit dem normalen System-Update.

`mazewalker` tippen, oder im App-Starter (Walker: Super + Leertaste) „MazeWalker“ suchen. Fehlt der Eintrag: `bash install.sh --desktop` im MazeWalker-Ordner.

## Aufbau
- **Links:** alle Verbindungen. ↑↓ wählen, **Enter** = an/aus. Letzte Zeile „+ VPN hinzufügen“.
- **Rechts:** nur die gewählte Verbindung, als Schritte 1, 2, 3 … Das **erste ✗** ist das Problem, die türkisen Zeilen sagen, was zu tun ist.
- **Sicherheit:** antwortet der Server eines vollen Tunnels 20 s lang nicht, schaltet MazeWalker ihn selbst wieder aus – dein Internet geht weiter.

## Warum geht es nicht? (ab 0.6)
- Antwortet der Server nie, stehen unter Schritt 1 eingerückte **„Warum?“-Zeilen**: Router · Internet ohne VPN · Servername. Geht das Internet auch ohne VPN nicht, liegt es **nicht** am VPN.
- **Daten in beide Richtungen:** „raus ja, zurück nichts“ = der Server verwirft deine Daten → Admin fragen.
- **DNS-Server antwortet nicht:** jede Seite wartet. **e** → DNS-Feld leeren oder Admin fragen.
- **Adresskonflikt:** im Café/Hotel hat das WLAN denselben Bereich wie das VPN. Lösung steht dabei (z. B. `192.168.1.10/32` bei Netze eintragen) oder Handy-Hotspot nutzen.
- **t = Tiefentest** (VPN muss an sein, ~30 s): findet die größte Paketgröße (MTU-Vorschlag) und Hänger. Hänger = meist dieselbe Konfiguration auf zwei Geräten.
- **h = Ausfälle:** Liste, wann es gestört war, wie lange und bei welchem Schritt.

## Sync zwischen Geräten (ab 0.8)
1. Ein **privates Repo** wählen: ein neues leeres oder ein vorhandenes (z. B. dein Dotfiles- oder „arch“-Repo). MazeWalker nutzt darin nur seinen eigenen Branch `mazewalker-sync` – `main` und deine Dateien bleiben unberührt. Die SSH-Adresse steht in Gitea auf der Repo-Seite (Knopf „SSH“), oder in deinem Klon: `git remote get-url origin`.
2. Erstes Gerät: **s** → Git-Adresse eintragen → **Sync starten** → die **24 Wörter aufschreiben** (Papier oder Passwort-Manager).
3. Jedes weitere Gerät: **s** → gleiche Adresse → Wörter eintippen (4 Buchstaben pro Wort reichen) → **Beitreten**.
4. VPNs, die per Sync kommen, zeigen „keine Konfig. hier“: **Enter** → die .conf **für dieses Gerät** wählen. Schlüssel werden nie synchronisiert.
- Danach läuft es von selbst. Kopfzeile `⇅ ! s` = Problem → **s** zeigt, was los ist.
- SSH-Schlüssel mit Passwort: der automatische Sync fragt nie; **s → Jetzt synchronisieren** fragt im Terminal. Mit ssh-agent geht alles automatisch.
- Fehlt dir `resolvconf` (VPN mit DNS-Server), zeigt MazeWalker das vor dem Einschalten – mit dem passenden Befehl für dein System.
- Wörter weg = kein Zugang mehr zum Tresor (deine Geräte behalten ihre Liste). Wörter ansehen: s → „Meine 24 Wörter zeigen“.

## Server antwortet nie? (ab 0.8.3)
- Unter Schritt 1 steht der **öffentliche Schlüssel dieses Geräts**. Am Server suchen: ist er da und aktiv? Nein → aktivieren + Apply Changes (UniFi). Dort ein anderer Schlüssel → du nutzt die falsche Konfiguration (z. B. die vom Handy).
- „Dein Server wird über das VPN X erreicht“ → erst X ausschalten.
- „X geht zum selben Server“ → meist die Konfiguration eines anderen Geräts. Pro Gerät eine eigene nutzen.
- Ziele sind **Geräte** (Router: oft `…​.1`), keine Netze (`/24`, `….0`).

## Meldungen (ab 0.7)
Solange MazeWalker offen ist, kommt eine Desktop-Meldung, wenn eine Verbindung **von selbst** ausfällt oder wieder geht. Was du selbst schaltest, meldet es nicht. Ausschalten: `MAZEWALKER_NOTIFY=0 mazewalker`.

## Bearbeiten (e)
- **WireGuard-VPN:** Name, voller oder geteilter Tunnel (dann Netze eintragen, z. B. `192.168.6.0/24`), DNS, MTU, Ziele. Einmal Passwort zum Lesen, einmal zum Speichern. Die alte Datei bleibt als `.bak-…`.
- **Heim-VPN:** Anmeldeserver (leer = tailscale.com, sonst z. B. dein Headscale), 'up'-Optionen, ein Name, den nur dein privates DNS kennt, Ziele.

## Export / Import
- **b = Export:** alles außer Schlüsseln in eine Datei. Haken „Konfigurationen mitnehmen“ = mit Schlüsseln (für Backup oder Gerätetausch) → Passwort Pflicht.
- **i = Import:** Datei wählen, ggf. Passwort, Übersicht prüfen, bestätigen. Was schon da ist, bleibt wie es ist.
- **Ein Schlüssel pro Gerät:** eine Konfiguration auf einem zweiten Gerät lässt beide hängen. Neues Gerät dazu = beim Admin eine eigene Konfiguration holen.

## Ziele (optional)
Dinge **hinter** dem VPN, die du erreichen willst. `Name=Adresse` → Ping, `Name=Adresse:Port` → Verbindung.
Beispiel: `Router=192.168.6.1, Dateiserver=192.168.6.10:445`. Ändern: VPN wählen, **e**. Vorschläge aus der Konfiguration per Knopf.

## Ein weiteres VPN hinzufügen (ohne Terminal)
1. In MazeWalker **a** drücken.
2. Die `.conf`-Datei wählen (startet in „Downloads“, Backspace = Ordner hoch).
3. MazeWalker zeigt:
   - **voller Tunnel** (gesamter Verkehr läuft darüber) oder **geteilter Tunnel** (nur bestimmte Netze)
   - **Root-Befehle** in der Datei – Haken bleibt drin = werden entfernt (empfohlen)
4. Anzeigename und Kurzname eintragen. Optional Ziele (siehe oben).
5. **Hinzufügen** → einmal Passwort.
6. Die Originaldatei enthält den privaten Schlüssel: sicher aufbewahren oder archivieren.

## Ein- und ausschalten
Links mit ↑↓ wählen, **Enter**. Keine Passwortabfrage mehr.

## Aus der Liste nehmen
VPN wählen, **x**. Die Konfiguration bleibt in `/etc/wireguard/<kurzname>.conf`.

## Was die Anzeigen bedeuten
| Anzeige | Bedeutung | Was tun |
|---|---|---|
| Antwort „never“ (rot) | Server hat nie geantwortet | falscher Schlüssel oder Client am Server nicht aktiv (UniFi: Apply Changes) |
| Antwort älter als 3 min | ruhig oder hängt | wenn Seiten hängen: aus/an |
| Tunnel „voll“ | alles läuft übers VPN | ausschalten, wenn nicht gebraucht |
| Prüfziel NOT reachable | VPN steht, Ziel antwortet nicht | Adresse prüfen, Ziel an?, für diesen Client erlaubt? |
| Lange Hänger, Pings von Sekunden | gleicher Schlüssel auf zwei Geräten | jedes Gerät braucht eigene Konfiguration |
