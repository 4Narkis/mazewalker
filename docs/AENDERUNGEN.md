# Änderungen – MazeWalker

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
