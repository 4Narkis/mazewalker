# Änderungen – MazeWalker

## 0.8.4 – 19.12.2026 – AUR-Paket
- **Installieren auf Arch / Omarchy: `yay -S mazewalker`** (nach der ersten Veröffentlichung). Updates kommen mit dem normalen System-Update. Nutzt Archs eigene Python-Pakete (Textual, cryptography) – keine eigene Python-Umgebung.
- **`mazewalker --setup`**: der Teil pro Benutzer (sudo-Regel je VPN, Tailscale ohne sudo) – nach der Paket-Installation einmal ausführen. **`mazewalker --version`** zeigt die Version.
- `install.sh --system` für Pakete; der bisherige Weg (`git clone` + `install.sh`) bleibt für alle anderen Distributionen.
- Für Entwickler: `tools/release.sh` (Versions-Tag, verweigert ohne Changelog/Tests/Push), `tools/aur-publish.sh` (baut + testet das Paket auf Arch, lädt es hoch). CI baut das Paket bei jedem Push in einem Arch-Container mit `makepkg` und startet es.
- Test-Runner prüft jetzt die Syntax **aller** Shell-Skripte (vorher nur das erste).
- Nach dem ersten CI-Lauf: Paket hängt jetzt auch von `python-rich` und `hicolor-icon-theme` ab (Hinweise von namcap); Paket-Test braucht kein git mehr (lief in den Distro-Containern nicht).

## 0.8.3 – 19.12.2026 – schneller zur Ursache (Fall Laptop 18.12.)
- **Öffentlicher Schlüssel dieses Geräts** steht unter „Server antwortet? NIE“ – am Server (UniFi: VPN-Server → Clients) vergleichen: fehlt/aus → aktivieren + Apply Changes; dort ein anderer → falsche Konfiguration. Ältere VPNs: einmal e → Speichern.
- **Neue „Warum?“-Zeile:** „Dein Server wird über das VPN X erreicht“ – ein anderes VPN (voller Tunnel) trägt den Handshake mit, der Server antwortet dann nicht. Lösung: erst X ausschalten.
- **Zwei VPNs zum selben Server** → Hinweis „meist zwei Geräte – nur die eigene Konfiguration nutzen“. Zwei eingeschaltete VPNs mit demselben Netz → Hinweis „nur eins bekommt den Verkehr“.
- **Netze als Ziele** (`192.168.9.0/24`, `0.0.0.0/24`, `….0`) werden nicht mehr angenommen; schon eingetragene zeigen „ist ein Netz, kein Gerät“ statt „nicht erreichbar“.

## 0.8.2 – 17.12.2026 – Heim-VPN verbinden auf weiteren Geräten
- **Fehler behoben (Laptop):** u brach ab mit „requires mentioning all non-default flags“, weil MazeWalker seine gespeicherten Optionen mitschickte und das Gerät schon andere hatte (z. B. `--accept-dns=false`). Jetzt: ein schon angemeldetes Gerät verbindet mit nacktem `tailscale up` – Tailscale nimmt seine eigenen gespeicherten Einstellungen. Anmeldeserver und Optionen gelten nur noch beim ersten Anmelden.
- **Falsche Meldung behoben:** dieser Fehler wurde als „Dieses Gerät anmelden“ angezeigt (der Text enthielt einen Link). Jetzt: Fehler = Fehler, mit Erklärung; „anmelden“ nur bei einem echten Anmelde-Link.

## 0.8.1 – 12.12.2026 – jedes Repo, jede Distribution
- **Sync in jedem Repo:** MazeWalker legt den Tresor auf einen **eigenen Branch `mazewalker-sync`** – ohne gemeinsame Geschichte mit deinen Branches. Ein vorhandenes Repo (Dotfiles, dein „arch“-Repo) geht also: `main`, deine Dateien und deine Geschichte bleiben unberührt. Branch im Einrichten-Fenster änderbar. Ein Sync aus 0.8.0 behält seinen Branch.
- Holt nur den neuesten Stand (schnell auch bei großen Repos). Geschützter Branch / Server-Regel → klare Meldung statt „gleichzeitig synchronisiert“.
- **Andere Distributionen:** Installationshinweise passen zum System (pacman, dnf, rpm-ostree für Fedora Atomic/Bazzite, apt, zypper). sudo-Regeln nutzen den echten Pfad von `wg-quick`/`wg`.
- **Neuer Check vor dem Einschalten:** setzt ein VPN einen DNS-Server und dein System hat kein `resolvconf`, sagt MazeWalker das vorher (mit Lösung) – sonst bricht `wg-quick` mittendrin ab (z. B. Debian ohne resolvconf).
- Tests laufen jetzt auch in Arch, Fedora, Debian, Ubuntu und openSUSE (GitHub Actions).

## 0.8.0 – 12.12.2026 – Sync zwischen deinen Geräten
- **s = Sync.** Erstes Gerät: Git-Adresse eines privaten Repos → „Sync starten“ → **24 Wörter** (aufschreiben!). Weitere Geräte: „Beitreten“ → gleiche Adresse → die Wörter. Die ersten 4 Buchstaben pro Wort reichen, Tippfehler danach sind egal, falsche Wörter werden erkannt.
- **Was synchronisiert wird:** VPN-Liste (Name, Netze, DNS, Server, Ziele) und Heim-VPN-Einstellungen. **Nie Schlüssel/Konfigurationen** – eine Konfiguration pro Gerät.
- Verschlüsselt auf dem Gerät (ChaCha20-Poly1305, 256 bit); das Git-Repo sieht nur unlesbare Daten, Zeit und Größe. Commits heißen „MazeWalker“, nicht du.
- Automatisch: beim Start, alle 5 min, nach jeder Änderung – leise, fragt nie nach einem Passwort. Braucht dein SSH-Schlüssel ein Passwort: **s → Jetzt synchronisieren** fragt es im Terminal ab (oder ssh-agent nutzen). Kopfzeile zeigt `⇅ 14:02` oder `⇅ ! s` bei einem Problem.
- Pro Eintrag gewinnt die neueste Änderung. Per Sync gekommene VPNs zeigen **„keine Konfig. hier“** – Enter fügt die eigene .conf hinzu (Name, Kurzname, Ziele schon ausgefüllt).
- Auf einem Gerät entfernt (x) → auf den anderen weg; wo eine Konfiguration liegt, nur **markiert** („Auf einem anderen Gerät entfernt“ – du entscheidest).
- Sync beenden: s → „Sync auf diesem Gerät beenden“ (Liste und Tresor bleiben).
- Import ohne Konfigurationen: die VPNs zeigen jetzt ebenfalls „keine Konfig. hier“.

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
