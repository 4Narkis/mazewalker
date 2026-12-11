# Änderungen – MazeWalker

## 0.7.0 – 11.12.2026 – Feinschliff, Teil 1
- **Alles auf Deutsch und Englisch:** auch Hilfe, Tasten unten, Gerätetabelle, Heim-VPN-Werkzeuge (netcheck, Ping, Log), Meldungen beim Ein-/Ausschalten. Ein Test passt auf, dass kein Text nur in einer Sprache dazukommt.
- **Desktop-Meldung**, solange MazeWalker offen ist: wenn eine Verbindung ausfällt („Company: Problem bei Schritt 1“ + Ursache) und wenn sie wieder geht („geht wieder – war 3 min gestört“). Keine Meldung für Dinge, die du selbst tust (ein-/ausschalten) und nicht beim Start. Braucht `notify-send` (Paket libnotify), sonst erscheint die Meldung im Fenster. Aus: `MAZEWALKER_NOTIFY=0`.
- `install.sh`: letzte Zeile nennt den richtigen Befehl `mazewalker` (klein).

## 0.6.1 – 11.12.2026
- `install.sh` legt einen **Starter-Eintrag** an (`~/.local/share/applications/mazewalker.desktop`): MazeWalker erscheint in Walker / im App-Menü und öffnet sich im Terminal. Nur den Eintrag neu schreiben: `bash install.sh --desktop`.

## 0.6.0 – 11.12.2026 – tiefere Diagnose
- **„Warum?“-Zeilen** unter Schritt 1, wenn der Server nie antwortet: Router antwortet? · Internet **ohne** VPN geht? (wenn nicht: es liegt nicht am VPN) · Servername wird gefunden? Die Ursache steht unten neben „Problem bei Schritt …“.
- **Daten in beide Richtungen:** neuer Schritt – „Daten gehen raus, nichts kommt zurück“ = Server verwirft deine Daten (Weiterleitung / NAT).
- **DNS im Tunnel:** die DNS-Server aus der Konfiguration werden gefragt. Ein toter DNS lässt jede Seite warten.
- **Adresskonflikt:** dein lokales Netz (Café, Hotel) nutzt denselben Bereich wie das VPN → wird angezeigt, mit genauer /32-Lösung für deine Ziele.
- **Tiefentest (t, ~30 s):** größte Paketgröße, die durchkommt (MTU-Vorschlag), und Hänger-Muster („gleiche Konfiguration auf einem anderen Gerät“).
- **Ausfälle (h):** wann eine Verbindung gestört war, wie lange, bei welchem Schritt. Letzter Ausfall steht unter den Schritten. Datei `~/.config/mazewalker/history.json` (darf gelöscht werden).
- VPNs merken sich jetzt die Serveradresse (kein Geheimnis). Ältere VPNs: einmal **e** → Speichern.

## 0.5.0 – 11.12.2026 – erste öffentliche Version
- Neuer Name **MazeWalker** (vorher intern „vpn-top“). Alte Liste aus `~/.config/vpn-top` wird beim ersten Start kopiert, alte Exportdateien öffnen weiter.
- **Export (b) / Import (i):** VPN-Liste, Heim-Einstellungen, Ziele – optional mit Konfigurationen (dann Passwort Pflicht). Argon2id (RFC 9106) + ChaCha20-Poly1305. Import fügt nur hinzu, überschreibt nie.
- `install.sh --import DATEI` für unverschlüsselte Einstellungsdateien.
- Lizenz AGPL-3.0.

## 0.4.0 – 11.12.2026
- **Bearbeiten (e):** WireGuard – Name, voller ↔ geteilter Tunnel, DNS, MTU, Ziele; alte Datei bleibt als `.bak-<Zeit>`. Heim-VPN – Anmeldeserver (leer = tailscale.com, oder eigener Headscale), 'up'-Optionen, privater Testname, Ziele.
- Freigegebene Netze statt fester Adressbereiche, Exit-Node wird erkannt.

## 0.3.0 – 11.12.2026
- Aufbau: links alle Verbindungen, rechts die gewählte als nummerierte Schritte – das erste ✗ ist das Problem.
- **Sicherheits-Abschaltung:** voller Tunnel ohne Serverantwort nach 20 s wird wieder ausgeschaltet, damit das Internet weiter geht.
- Ziele: ohne Port = Ping, mit Port = Verbindung; falsche Eingaben werden angezeigt. Vorschläge aus der Konfiguration (DNS-Server).

## 0.2.0 – 11.12.2026
- Beliebig viele WireGuard-VPNs. Hinzufügen aus einer `.conf` ohne Terminal, Root-Befehle (PostUp …) werden angezeigt und standardmäßig entfernt.
- Pro VPN eine exakte sudo-Regel, nie ein Platzhalter. Warnung bei zwei vollen Tunneln.

## 0.1.0
- Erste Version: Tailscale/Headscale-Status + ein WireGuard-VPN.
