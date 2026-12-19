"""texts.py – screen texts for the VPN-profile parts of MazeWalker, English + German.

Does:      L(en, de) picks the language; T[code] maps short error codes to plain text.
Does NOT:  decide anything. Short labels written as L("…", "…") right in mazewalker.py are fine;
           every NEW or longer text goes here. Since 0.7 no screen text is English-only.
Change here: language choice (box below).
"""
import os

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# "en" or "de". Empty = follow the system (LANG=de_… → German). Env MAZEWALKER_LANG wins.
LANGUAGE = os.environ.get("MAZEWALKER_LANG", "")
# ════════════════════════════════════════════════════════════════════

DE = (LANGUAGE or os.environ.get("LANG", "")).lower().startswith("de")


def L(en: str, de: str) -> str:
    return de if DE else en


T = {
    "CONF_NO_INTERFACE": L("This is not a WireGuard config (no [Interface] part).",
                           "Das ist keine WireGuard-Konfiguration (kein [Interface]-Teil)."),
    "CONF_NO_PEER": L("The config has no [Peer] part – no server to connect to.",
                      "Die Konfiguration hat keinen [Peer]-Teil – kein Server zum Verbinden."),
    "CONF_NO_KEY": L("The config has no PrivateKey – ask the admin for the full file.",
                     "Die Konfiguration hat keinen PrivateKey – den Admin nach der vollständigen Datei fragen."),
    "CONF_READ": L("Can't read this file.", "Diese Datei kann nicht gelesen werden."),
    "IFACE_EMPTY": L("Give the connection a short name.", "Der Verbindung einen kurzen Namen geben."),
    "IFACE_TOO_LONG": L("Short name: max 15 characters.", "Kurzname: höchstens 15 Zeichen."),
    "IFACE_CHARS": L("Short name: only letters, digits, - _ . (no spaces).",
                     "Kurzname: nur Buchstaben, Ziffern, - _ . (keine Leerzeichen)."),
    "PROFILE_EXISTS": L("A VPN with this short name is already in the list.",
                        "Ein VPN mit diesem Kurznamen ist schon in der Liste."),
    "ROOT_EXISTS": L("/etc/wireguard already has a config with this short name – pick another name.",
                     "In /etc/wireguard gibt es schon eine Konfiguration mit diesem Kurznamen – anderen Namen wählen."),
    "ROOT_RULE": L("The permission rule failed the safety check – nothing was changed.",
                   "Die Berechtigungsregel hat die Sicherheitsprüfung nicht bestanden – nichts wurde geändert."),
    "ROOT_FAILED": L("Saving failed (wrong password?) – nothing was added.",
                     "Speichern fehlgeschlagen (falsches Passwort?) – nichts wurde hinzugefügt."),
}

ADD_TITLE = L("Add a VPN – step 1: pick the .conf file", "VPN hinzufügen – Schritt 1: .conf-Datei wählen")
ADD_HINT = L("↑↓ move · Enter open folder / pick file · Esc cancel",
             "↑↓ bewegen · Enter Ordner öffnen / Datei wählen · Esc abbrechen")
CHECK_TITLE = L("Add a VPN – step 2: check and name it", "VPN hinzufügen – Schritt 2: prüfen und benennen")
NAME_LABEL = L("Display name (anything):", "Anzeigename (beliebig):")
IFACE_LABEL = L("Short name (max 15, no spaces – becomes /etc/wireguard/<name>.conf):",
                "Kurzname (max. 15, keine Leerzeichen – wird /etc/wireguard/<name>.conf):")
CHECKS_LABEL = L("Your targets behind the VPN (optional). Name=address → ping · Name=address:port → connection.\n"
                 "e.g.  Router=192.168.6.1, File server=192.168.6.10:445",
                 "Deine Ziele hinter dem VPN (optional). Name=Adresse → Ping · Name=Adresse:Port → Verbindung.\n"
                 "z. B.  Router=192.168.6.1, Dateiserver=192.168.6.10:445")
SUGGEST_BTN = L("Use suggestions from the config", "Vorschläge aus der Konfiguration übernehmen")
SUGGEST_LABEL = L("Suggestions from the config: ", "Vorschläge aus der Konfiguration: ")
NO_SUGGEST = L("No suggestions in the config (it names no DNS server). Leave empty if unsure – steps 1 and 2 work without targets.",
               "Keine Vorschläge in der Konfiguration (kein DNS-Server genannt). Leer lassen, wenn unsicher – Schritt 1 und 2 gehen ohne Ziele.")
BAD_TARGETS = L("Can't use: {bad} – write Name=address or Name=address:port, with a device (192.168.9.1), not a network (192.168.9.0/24)",
                "Nicht verwendbar: {bad} – so schreiben: Name=Adresse oder Name=Adresse:Port, mit einem Gerät (192.168.9.1), nicht einem Netz (192.168.9.0/24)")
EDIT_TITLE = L("Targets for {name}", "Ziele für {name}")
SAVE = L("Save", "Speichern")
NO_ANSWER_FIX = L("This device's key isn't active on the server (UniFi: Apply Changes) or was replaced\n"
                  "Same config on another device that is online right now? One config per device\n"
                  "Server at the place you are now? Connecting from inside to your own public address often fails – test on mobile data\n"
                  "This network blocks VPN (UDP) – hotel/guest Wi-Fi",
                  "Der Schlüssel dieses Geräts ist am Server nicht aktiv (UniFi: Apply Changes) oder wurde ersetzt\n"
                  "Gleiche Konfiguration auf einem anderen Gerät, das gerade online ist? Eine Konfiguration pro Gerät\n"
                  "Server an dem Ort, wo du gerade bist? Von innen an die eigene öffentliche Adresse geht oft nicht – mit mobilen Daten testen\n"
                  "Dieses Netz sperrt VPN (UDP) – Hotel/Gast-WLAN")
SAFETY_OFF = L("No answer from the server within {s} s – switched off again so your internet works.",
               "Keine Antwort vom Server in {s} s – wieder ausgeschaltet, damit dein Internet geht.")
FULL_ON_NOTE = L("(full tunnel: ALL your internet goes through it. No server answer within {s} s → MazeWalker switches it off again.)",
                 "(voller Tunnel: dein GESAMTES Internet läuft darüber. Keine Serverantwort in {s} s → MazeWalker schaltet es wieder aus.)")
HOOKS_WARN = L("⚠ This config wants to run these commands AS ROOT every time the VPN goes on/off:",
               "⚠ Diese Konfiguration will bei jedem Ein-/Ausschalten diese Befehle ALS ROOT ausführen:")
HOOKS_STRIP = L("Remove these commands (recommended – only keep them if you know what they do)",
                "Diese Befehle entfernen (empfohlen – nur behalten, wenn du weißt, was sie tun)")
HOOKS_NONE = L("✓ No root commands in this config.", "✓ Keine Root-Befehle in dieser Konfiguration.")
FULL = L("Full tunnel: when on, ALL internet traffic goes through this VPN.",
         "Voller Tunnel: wenn an, läuft der GESAMTE Internetverkehr über dieses VPN.")
SPLIT = L("Split tunnel: only these networks go through the VPN: ",
          "Geteilter Tunnel: nur diese Netze laufen über das VPN: ")
SAVE_BTN = L("Add (asks your password once)", "Hinzufügen (fragt einmal dein Passwort)")
CANCEL_BTN = L("Cancel", "Abbrechen")
SUDO_ASK = L("Adding the VPN – sudo asks for your password once:",
             "VPN wird hinzugefügt – sudo fragt einmal nach deinem Passwort:")
ADDED = L("Added. Switch it on with Enter in the VPN list.\nThe original file still contains the private key – keep it somewhere safe or archive it.",
          "Hinzugefügt. Einschalten mit Enter in der VPN-Liste.\nDie Originaldatei enthält noch den privaten Schlüssel – sicher aufbewahren oder archivieren.")
REMOVE_ASK = L("Remove '{name}' from the list?\nThe config stays in /etc/wireguard/{iface}.conf (nothing is deleted).",
               "'{name}' aus der Liste nehmen?\nDie Konfiguration bleibt in /etc/wireguard/{iface}.conf (nichts wird gelöscht).")
NO_PROFILES = L("No VPN yet – press a to add one from a .conf file.",
                "Noch kein VPN – a drücken, um eins aus einer .conf-Datei hinzuzufügen.")
SECOND_FULL = L("'{other}' is already on as a full tunnel. Two full tunnels fight over your traffic.\nSwitch '{name}' on anyway?",
                "'{other}' ist schon als voller Tunnel an. Zwei volle Tunnel streiten um deinen Verkehr.\nTrotzdem '{name}' einschalten?")

# ── home VPN (Tailscale / Headscale) ──
HOME_LOGIN_FIX = L("Enter = switch on → it shows a login link or key → open it / register it on your server\n"
                   "Headscale: headscale nodes register --key <key> --user <user> · tailscale.com: open the link",
                   "Enter = einschalten → zeigt einen Anmelde-Link oder Schlüssel → öffnen / am Server registrieren\n"
                   "Headscale: headscale nodes register --key <key> --user <user> · tailscale.com: Link öffnen")
HOME_APPROVE_FIX = L("approve this device on your server (Headscale: headscale nodes list / approve · tailscale.com: admin console)",
                     "dieses Gerät am Server freigeben (Headscale: headscale nodes list / approve · tailscale.com: Admin-Konsole)")
HOME_REGISTER = L("Open the link, or on Headscale: headscale nodes register --key <key above> --user <user>",
                  "Link öffnen, oder bei Headscale: headscale nodes register --key <Schlüssel oben> --user <Benutzer>")
HOME_DNS_FIX = L("your private DNS isn't used: is MagicDNS / 'Override local DNS' on at the server? Or a resolved rule missing · sudo resolvectl flush-caches",
                 "dein privater DNS wird nicht benutzt: MagicDNS / 'lokales DNS überschreiben' am Server an? Oder resolved-Regel fehlt · sudo resolvectl flush-caches")
HOME_ACL_FIX = L("VPN fine, target not answering: target off, or the server's access rules (ACL) don't allow this device",
                 "VPN ok, Ziel antwortet nicht: Ziel aus, oder die Zugriffsregeln (ACL) am Server erlauben dieses Gerät nicht")

# ── edit forms ──
EDIT_VPN_TITLE = L("Edit {name}", "{name} bearbeiten")
EDIT_READ = L("Reading the config – sudo asks for your password:", "Konfiguration wird gelesen – sudo fragt nach deinem Passwort:")
EDIT_WRITE = L("Saving the config – the old one is kept as .bak:", "Konfiguration wird gespeichert – die alte bleibt als .bak:")
EDIT_FULL = L("Full tunnel – ALL internet traffic goes through this VPN", "Voller Tunnel – GESAMTER Internetverkehr läuft über dieses VPN")
EDIT_NETS = L("Split tunnel: networks that go through the VPN (comma separated), e.g. 192.168.6.0/24",
              "Geteilter Tunnel: Netze, die über das VPN laufen (mit Komma), z. B. 192.168.6.0/24")
EDIT_DNS = L("DNS servers while on (empty = keep your normal DNS):", "DNS-Server solange an (leer = dein normales DNS bleibt):")
EDIT_MTU = L("MTU (empty = automatic, 1280 helps on bad networks):", "MTU (leer = automatisch, 1280 hilft in schlechten Netzen):")
EDIT_MULTI = L("This config has several servers ([Peer]) – tunnel networks can't be changed here, only DNS/MTU/targets.",
               "Diese Konfiguration hat mehrere Server ([Peer]) – Tunnel-Netze hier nicht änderbar, nur DNS/MTU/Ziele.")
EDIT_RESTART = L("Saved. {name} is on – switch it off and on now so the change applies?",
                 "Gespeichert. {name} ist an – jetzt aus- und einschalten, damit die Änderung gilt?")
EDIT_FAILED = L("Saving failed – nothing changed.", "Speichern fehlgeschlagen – nichts geändert.")
EDIT_NO_READ = L("Couldn't read the config (wrong password?).", "Konfiguration konnte nicht gelesen werden (falsches Passwort?).")
T.update({
    "EDIT_NET": L("A network is not valid – write it like 192.168.6.0/24.", "Ein Netz ist ungültig – so schreiben: 192.168.6.0/24."),
    "EDIT_NO_NET": L("Split tunnel needs at least one network.", "Geteilter Tunnel braucht mindestens ein Netz."),
    "EDIT_DNS": L("DNS: addresses separated by commas, no spaces inside.", "DNS: Adressen mit Komma getrennt, ohne Leerzeichen darin."),
    "EDIT_MTU": L("MTU: a number between 576 and 9000, or empty.", "MTU: eine Zahl zwischen 576 und 9000, oder leer."),
})
HOME_TITLE = L("Edit home VPN (Tailscale)", "Heim-VPN bearbeiten (Tailscale)")
HOME_NAME_L = L("Display name:", "Anzeigename:")
HOME_SERVER_L = L("Login server (empty = tailscale.com; your own Headscale e.g. https://hs.example.org):",
                  "Anmeldeserver (leer = tailscale.com; eigener Headscale z. B. https://hs.example.org):")
HOME_FLAGS_L = L("'up' options (default --accept-routes = use networks other devices share):",
                 "'up'-Optionen (Standard --accept-routes = von anderen Geräten freigegebene Netze nutzen):")
HOME_TEST_L = L("A name only your private DNS knows (optional, e.g. nas.home.lan):",
                "Ein Name, den nur dein privates DNS kennt (optional, z. B. nas.home.lan):")
HOME_RECONNECT = L("Saved. Login server and options are used when a device registers. An already registered device keeps its own Tailscale settings (change them: tailscale set …).",
                   "Gespeichert. Anmeldeserver und Optionen gelten, wenn sich ein Gerät anmeldet. Ein schon angemeldetes Gerät behält seine eigenen Tailscale-Einstellungen (ändern: tailscale set …).")
HOME_FLAGS_MISMATCH = L("Tailscale on this device already has other options than MazeWalker's home settings. MazeWalker now connects registered devices without options (Tailscale keeps its own) – if you see this, press u again. To change options: tailscale set …",
                        "Tailscale auf diesem Gerät hat schon andere Optionen als MazeWalkers Heim-Einstellungen. MazeWalker verbindet angemeldete Geräte jetzt ohne Optionen (Tailscale behält seine eigenen) – falls du das siehst, nochmal u drücken. Optionen ändern: tailscale set …")

# ── export / import ──
EXP_TITLE = L("Export – VPN list, home settings, targets", "Export – VPN-Liste, Heim-Einstellungen, Ziele")
EXP_CONFIGS = L("Include the configs (private keys) – for a backup or when replacing a device",
                "Konfigurationen mitnehmen (private Schlüssel) – für ein Backup oder beim Gerätetausch")
EXP_KEY_WARN = L("⚠ A config on two devices = same key twice → stalls, only one works at a time. Use it to REPLACE a device, not to add one.",
                 "⚠ Eine Konfiguration auf zwei Geräten = gleicher Schlüssel doppelt → Hänger, nur eins geht. Zum ERSETZEN eines Geräts, nicht zum Dazunehmen.")
EXP_PW = L("Password (min. {n} characters). Empty = not encrypted – only allowed without configs:",
           "Passwort (mind. {n} Zeichen). Leer = unverschlüsselt – nur ohne Konfigurationen erlaubt:")
EXP_PW2 = L("Password again:", "Passwort nochmal:")
EXP_FILE = L("Save as:", "Speichern als:")
EXP_BTN = L("Export", "Exportieren")
EXP_DONE = L("Saved: {path}\n{what}\nKeep it safe. Lost password = file can't be opened (by design).",
             "Gespeichert: {path}\n{what}\nGut aufbewahren. Passwort vergessen = Datei nicht mehr zu öffnen (gewollt).")
EXP_READ = L("Reading the configs – sudo asks for your password:", "Konfigurationen werden gelesen – sudo fragt nach deinem Passwort:")
IMP_TITLE = L("Import – pick the export file", "Import – Export-Datei wählen")
IMP_PW = L("This file is encrypted. Password:", "Diese Datei ist verschlüsselt. Passwort:")
IMP_OPEN = L("Open", "Öffnen")
IMP_SUMMARY = L("Import from {created}:", "Import vom {created}:")
IMP_ADD = L("will be added: ", "kommt dazu: ")
IMP_SKIP = L("already here, skipped (nothing is overwritten): ", "schon da, übersprungen (nichts wird überschrieben): ")
IMP_HOME = L("home VPN settings: will be set", "Heim-VPN-Einstellungen: werden gesetzt")
IMP_HOME_SKIP = L("home VPN settings: you already have some – kept yours", "Heim-VPN-Einstellungen: du hast schon welche – deine bleiben")
IMP_CONF = L("configs included for: {names} (root commands inside are removed) – asks your password once",
             "Konfigurationen dabei für: {names} (Root-Befehle darin werden entfernt) – fragt einmal dein Passwort")
IMP_NOCONF = L("No configs inside: VPNs without a config in /etc/wireguard show as 'off' – add the .conf with 'a' or ask the admin.",
               "Keine Konfigurationen dabei: VPNs ohne Konfiguration in /etc/wireguard bleiben 'aus' – .conf mit 'a' hinzufügen oder Admin fragen.")
IMP_NOTHING = L("Nothing new in this file.", "Nichts Neues in dieser Datei.")
IMP_BTN = L("Import", "Importieren")
IMP_DONE = L("Imported: {n} VPN(s).", "Importiert: {n} VPN(s).")
IMP_ROOT = L("Installing the configs – sudo asks for your password once:", "Konfigurationen werden eingerichtet – sudo fragt einmal dein Passwort:")
T.update({
    "VAULT_NEED_PASSWORD": L("Configs contain private keys – a password is required.", "Konfigurationen enthalten private Schlüssel – Passwort ist Pflicht."),
    "VAULT_SHORT_PASSWORD": L("Password too short.", "Passwort zu kurz."),
    "VAULT_PW_MISMATCH": L("The two passwords are different.", "Die beiden Passwörter sind verschieden."),
    "VAULT_NOT_OURS": L("This is not a MazeWalker export file (or it was changed).", "Das ist keine MazeWalker-Exportdatei (oder sie wurde verändert)."),
    "VAULT_NEWER": L("This file comes from a newer MazeWalker – update first.", "Diese Datei stammt von einem neueren MazeWalker – erst aktualisieren."),
    "VAULT_PASSWORD": L("Wrong password, or the file was changed.", "Falsches Passwort, oder die Datei wurde verändert."),
    "VAULT_NO_LIB": L("Encryption needs the 'cryptography' package – run: mazewalker --setup (package install: install python-cryptography).",
                      "Verschlüsselung braucht das Paket 'cryptography' – ausführen: mazewalker --setup (Paket-Installation: python-cryptography installieren)."),
    "VAULT_WRITE": L("Can't write the file there.", "Datei kann dort nicht geschrieben werden."),
})

# ── 0.6 deeper diagnosis (diagnose.py) – "why?" rows under a failed step ──
WHY_NO_ROUTER = L("Why? This device has no way out (no default route)", "Warum? Dieses Gerät hat keinen Weg nach draußen (keine Standardroute)")
WHY_NO_ROUTER_FIX = L("not connected to Wi-Fi / cable – it's not the VPN", "nicht mit WLAN / Kabel verbunden – es liegt nicht am VPN")
WHY_ROUTER_OK = L("Your router answers ({gw})", "Dein Router antwortet ({gw})")
WHY_ROUTER_SILENT = L("Your router ({gw}) doesn't answer ping", "Dein Router ({gw}) antwortet nicht auf Ping")
WHY_ROUTER_SILENT_DETAIL = L("some routers ignore ping – only a problem if the next line fails too",
                             "manche Router ignorieren Ping – nur ein Problem, wenn die nächste Zeile auch scheitert")
WHY_NET_OK = L("Internet without the VPN works → the problem is the VPN", "Internet ohne VPN geht → das Problem ist das VPN")
WHY_NET_FAIL = L("Internet without the VPN does NOT work either → it's not the VPN",
                 "Internet ohne VPN geht auch NICHT → es liegt nicht am VPN")
WHY_NET_FAIL_FIX = L("fix the normal internet first (Wi-Fi login page? router? provider?)",
                     "erst das normale Internet reparieren (WLAN-Anmeldeseite? Router? Anbieter?)")
WHY_NET_UNTESTABLE = L("Internet without the VPN: can't test while the full tunnel is on (the safety switch-off will tell)",
                       "Internet ohne VPN: nicht prüfbar, solange der volle Tunnel an ist (die Sicherheits-Abschaltung zeigt es)")
WHY_EP_OK = L("Server name {host} resolves → {ip}", "Servername {host} wird gefunden → {ip}")
WHY_EP_FAIL = L("Server name {host} does NOT resolve", "Servername {host} wird NICHT gefunden")
WHY_EP_FAIL_FIX = L("typo in Endpoint, or the name (dynamic DNS) is gone – ask the admin for the current address",
                    "Tippfehler im Endpoint, oder der Name (DynDNS) ist weg – Admin nach der aktuellen Adresse fragen")
WHY_EP_UNKNOWN = L("Server name: not known yet (VPN added before 0.6)", "Servername: noch unbekannt (VPN vor 0.6 hinzugefügt)")
WHY_EP_UNKNOWN_FIX = L("press e and Save once – MazeWalker then remembers the server address",
                       "e drücken und einmal Speichern – dann merkt sich MazeWalker die Serveradresse")
WHY_CAUSE = L("cause: ", "Ursache: ")

DATA_OK = L("Data flows both ways", "Daten fließen in beide Richtungen")
DATA_QUIET = L("Data: quiet right now (nothing sent)", "Daten: gerade ruhig (nichts gesendet)")
DATA_OUT_ONLY = L("Data goes OUT, nothing comes BACK", "Daten gehen RAUS, nichts kommt ZURÜCK")
DATA_DETAIL = L("since last check: ↓ {rx} B  ↑ {tx} B", "seit letzter Prüfung: ↓ {rx} B  ↑ {tx} B")
DATA_OUT_ONLY_FIX = L("the server answers the handshake but drops your data – ask the admin: forwarding / NAT / AllowedIPs for this client on the server",
                      "der Server antwortet beim Handshake, verwirft aber deine Daten – Admin fragen: Weiterleitung / NAT / AllowedIPs für diesen Client am Server")

DNS_OK = L("DNS server {ip} answers", "DNS-Server {ip} antwortet")
DNS_SILENT = L("DNS server {ip} does NOT answer", "DNS-Server {ip} antwortet NICHT")
DNS_SILENT_DETAIL = L("every name lookup waits for it → pages load very slowly or not at all",
                      "jede Namensabfrage wartet darauf → Seiten laden sehr langsam oder gar nicht")
DNS_SILENT_FIX = L("e → empty the DNS field (uses your normal DNS), or ask the admin which DNS this VPN should use",
                   "e → DNS-Feld leeren (nutzt dein normales DNS), oder Admin fragen, welcher DNS für dieses VPN gilt")
DNS_REFUSED = L("DNS server {ip} answers but refuses this device", "DNS-Server {ip} antwortet, lehnt dieses Gerät aber ab")
DNS_REFUSED_FIX = L("the DNS server only allows certain addresses – ask the admin to allow the VPN range",
                    "der DNS-Server erlaubt nur bestimmte Adressen – Admin bitten, den VPN-Bereich zu erlauben")

CLASH = L("Address clash: your local network {lan} uses the same range as this VPN",
          "Adresskonflikt: dein lokales Netz {lan} nutzt denselben Bereich wie dieses VPN")
CLASH_DETAIL = L("typical in cafés / hotels – addresses in that range go to the local network, not into the VPN",
                 "typisch in Cafés / Hotels – Adressen in dem Bereich gehen ins lokale Netz, nicht ins VPN")
CLASH_FIX = L("use another network (phone hotspot), or ask the admin to move the VPN to a less common range",
              "anderes Netz nutzen (Handy-Hotspot), oder Admin bitten, das VPN in einen selteneren Bereich zu legen")
CLASH_FIX_HOSTS = L("e → networks: add {nets} (exact routes beat the local network)",
                    "e → Netze: {nets} hinzufügen (genaue Routen schlagen das lokale Netz)")
CLASH_FIX_FULL = L("use another network (phone hotspot), or switch to split tunnel and add your targets as /32",
                   "anderes Netz nutzen (Handy-Hotspot), oder auf geteilten Tunnel umstellen und Ziele als /32 eintragen")

DEEP_TITLE = L("Deep test", "Tiefentest")
DEEP_RUNNING = L("Deep test runs (~30 s): packet size + stall pattern …", "Tiefentest läuft (~30 s): Paketgröße + Hänger-Muster …")
DEEP_NEEDS_ON = L("Deep test needs the VPN on and the server answering (step 1).",
                  "Tiefentest braucht das VPN an und eine Serverantwort (Schritt 1).")
DEEP_HINT = L("t = deep test (packet size, stalls)", "t = Tiefentest (Paketgröße, Hänger)")
MTU_NO_TARGET = L("No address inside the tunnel to test with – add a target (e)",
                  "Keine Adresse im Tunnel zum Testen – ein Ziel eintragen (e)")
MTU_NO_ANSWER = L("{t} doesn't answer ping – can't test the packet size", "{t} antwortet nicht auf Ping – Paketgröße nicht prüfbar")
MTU_NO_ANSWER_FIX = L("add a target that answers ping (e.g. the VPN's router)", "ein Ziel eintragen, das auf Ping antwortet (z. B. den Router im VPN)")
MTU_OK = L("Packet size: full {mtu} bytes get through to {t}", "Paketgröße: volle {mtu} Bytes kommen bei {t} an")
MTU_SMALL = L("Packet size: only {best} of {mtu} bytes get through", "Paketgröße: nur {best} von {mtu} Bytes kommen durch")
MTU_SMALL_FIX = L("e → MTU = {best}. Big packets get lost on the way: small things work, big downloads / pages hang",
                  "e → MTU = {best}. Große Pakete gehen unterwegs verloren: Kleines geht, große Downloads / Seiten hängen")
STALL_STATS = L("{n}/{sent} replies · fastest {lo:.0f} ms · middle {med:.0f} ms · slowest {hi:.0f} ms",
                "{n}/{sent} Antworten · schnellste {lo:.0f} ms · Mitte {med:.0f} ms · langsamste {hi:.0f} ms")
STALL_OK = L("No stalls", "Keine Hänger")
STALL_FOUND = L("Stalls: most replies fast, some take seconds", "Hänger: meist schnelle Antworten, manche brauchen Sekunden")
STALL_FIX = L("typical when the SAME config runs on another device too – one config per device (ask the admin for a second one)\n"
              "less often: very weak Wi-Fi",
              "typisch, wenn DIESELBE Konfiguration auch auf einem anderen Gerät läuft – eine Konfiguration pro Gerät (Admin nach einer zweiten fragen)\n"
              "seltener: sehr schwaches WLAN")
STALL_LOSS = L("Packets get lost", "Pakete gehen verloren")
STALL_LOSS_FIX = L("weak Wi-Fi or a busy line – test on cable / mobile data", "schwaches WLAN oder volle Leitung – mit Kabel / mobilen Daten testen")
STALL_DEAD = L("{t}: no reply at all", "{t}: gar keine Antwort")

HIST_TITLE = L("Drop history – {name}", "Ausfälle – {name}")
HIST_NONE = L("No drops recorded.", "Keine Ausfälle aufgezeichnet.")
HIST_LAST = L("Last drop: {start} · {dur} · step {step}", "Letzter Ausfall: {start} · {dur} · Schritt {step}")
HIST_NOW = L("still broken", "noch gestört")
HIST_UNKNOWN = L("end unknown (MazeWalker was closed)", "Ende unbekannt (MazeWalker war zu)")
HIST_HINT = L("h = drop history", "h = Ausfälle")

# ── 0.7 – the older dashboard texts, now in both languages ──
YES_BTN = L("Yes (y)", "Ja (y)")
NO_BTN = L("No (n)", "Nein (n)")
VIEW_HINT = L("↑↓ scroll · Esc = close", "↑↓ blättern · Esc = schließen")
NEVER = L("never", "nie")
AGO = L("{t} ago", "vor {t}")
IN = L("in {t}", "in {t}")
KEY = {"on": L("on/off", "an/aus"), "add": L("add VPN", "VPN dazu"), "edit": L("edit", "bearbeiten"), "remove": L("remove", "entfernen"),
       "export": L("export", "Export"), "import": L("import", "Import"), "check": L("check now", "prüfen"), "deep": L("deep test", "Tiefentest"),
       "drops": L("drops", "Ausfälle"), "netcheck": "netcheck", "ping": "ping", "operator": L("no sudo", "ohne sudo"), "log": "Log",
       "max": L("max", "groß"), "help": L("help", "Hilfe"), "quit": L("quit", "beenden"), "yes": L("yes", "ja"), "no": L("no", "nein"),
       "close": L("close", "schließen"), "cancel": L("cancel", "abbrechen"), "up": L("folder up", "Ordner hoch"),
       "sync": L("sync", "Sync")}
G_IN = L("↓ in  ", "↓ rein ")
G_OUT = L("↑ out ", "↑ raus ")
G_PEAK = L("  peak ", "  Spitze ")
COL = {"device": L("device", "Gerät"), "user": L("user", "Benutzer"), "vpn ip": L("vpn ip", "VPN-IP"),
       "connection": L("connection", "Verbindung"), "handshake": L("handshake", "Handshake")}
DIRECT = L("direct", "direkt")
RELAY = L("relay {r}", "Relay {r}")
SHARES_HOME = L(" ⇄ home", " ⇄ Heim")
HOME_STATE = L("VPN state: {state}", "VPN-Zustand: {state}")
SERVICE_STATE = L("state: {s}", "Zustand: {s}")
LOG_NO_READ = L("Can't read the log (no permission?). Try: journalctl -u tailscaled",
                "Log nicht lesbar (keine Berechtigung?). Versuch: journalctl -u tailscaled")
LOG_EMPTY = L("(no log / no permission)", "(kein Log / keine Berechtigung)")
CHECKING = L("Checking …", "Prüfe …")
DONE = L("done", "erledigt")
FAILED = L("FAILED", "FEHLGESCHLAGEN")
FAILED_SHORT = L("failed", "fehlgeschlagen")
FAILED_SEE_ABOVE = L("failed – see the messages above", "fehlgeschlagen – siehe Meldungen oben")
NOT_ALLOWED = L("not allowed", "nicht erlaubt")
NEEDS_ROOT = L("Needs root. Press o once to allow your user to switch the VPN without sudo.",
               "Braucht Root. Einmal o drücken, dann darf dein Benutzer das VPN ohne sudo schalten.")
HOME_DOWN_ASK = L("Disconnect the VPN? (home servers unreachable until you connect again)",
                  "VPN trennen? (Heim-Server sind dann nicht erreichbar, bis du wieder verbindest)")
WG_MISSING = L("WireGuard isn't installed – {how}", "WireGuard ist nicht installiert – {how}")
HOW_GENERIC = L("install the package {pkg} with your package manager", "Paket {pkg} mit deinem Paketmanager installieren")
RESOLVCONF_MISSING = L("This VPN sets a DNS server, but your system has no 'resolvconf' – switching on would fail",
                       "Dieses VPN setzt einen DNS-Server, aber dein System hat kein 'resolvconf' – Einschalten würde scheitern")
RESOLVCONF_FIX = L("{how} – or e → empty the DNS field (then your normal DNS is used)",
                   "{how} – oder e → DNS-Feld leeren (dann gilt dein normales DNS)")
RESOLVCONF_GENERIC = L("install a resolvconf provider (openresolv, or your distro's systemd-resolved/resolvconf package)",
                       "einen resolvconf-Anbieter installieren (openresolv, oder das systemd-resolved/resolvconf-Paket deiner Distribution)")
WG_SUDO_START = L("Starting {name} – sudo asks for your password:", "{name} wird eingeschaltet – sudo fragt nach deinem Passwort:")
WG_SUDO_STOP = L("Stopping {name} – sudo asks for your password:", "{name} wird ausgeschaltet – sudo fragt nach deinem Passwort:")
WG_NOW_ON = L("{name} on.", "{name} an.")
WG_NOW_OFF = L("{name} off.", "{name} aus.")
OPERATOR_ASK = L("Allow user '{user}' to connect/disconnect the VPN without sudo? (once, asks your password)",
                 "Benutzer '{user}' darf das VPN ohne sudo verbinden/trennen? (einmal, fragt dein Passwort)")
OPERATOR_DONE = L("Done – u/d work without sudo now.", "Erledigt – u/d gehen jetzt ohne sudo.")
NETCHECK_RUN = L("Running netcheck (a few seconds) …", "netcheck läuft (ein paar Sekunden) …")
NETCHECK_TITLE = L("netcheck – what this network allows", "netcheck – was dieses Netz erlaubt")
NETCHECK_HELP = L("UDP true = direct connections possible (fast). UDP false = only relays (DERP) – slower.\n"
                  "Nearest DERP = the relay used when devices can't talk directly. Latency = round trip in ms.",
                  "UDP true = direkte Verbindungen möglich (schnell). UDP false = nur über Relays (DERP) – langsamer.\n"
                  "Nearest DERP = das Relay, wenn Geräte nicht direkt reden können. Latency = Hin und zurück in ms.")
PING_SELECT = L("Select a device first (panel ²).", "Erst ein Gerät wählen (Bereich ²).")
PING_RUN = L("Pinging {ip} through the VPN …", "Ping an {ip} durch das VPN …")
PING_HELP = L("'via DERP(xyz)' = through a relay · 'via 1.2.3.4:41641' = direct · pong = reachable",
              "'via DERP(xyz)' = über ein Relay · 'via 1.2.3.4:41641' = direkt · pong = erreichbar")
TARGETS_PLACEHOLDER = L("Router=192.168.6.1, File server=192.168.6.10:445", "Router=192.168.6.1, Dateiserver=192.168.6.10:445")
HELP_TITLE = L("Help – MazeWalker {v}", "Hilfe – MazeWalker {v}")
HELP = L("""[bold]How it is built[/]
  LEFT   all your connections (home VPN + every WireGuard VPN) and the total traffic
  RIGHT  only the connection you selected, as numbered steps in a fixed order.
         [bold]The first ✗ is where the problem is.[/] Cyan lines = what to do.
         Home VPN selected → its devices and log are shown too.

[bold]Keys[/]   ↑↓ select · Enter on/off (or add, on the "+" row) · a add VPN · e edit · x remove from list
       c check now · t deep test · h drop history · s sync · m maximize · ? help · q quit
       home VPN: n netcheck · p ping device · l log · o no sudo

[bold]WireGuard steps[/]
  1 Server answers?        the server must answer within ~1 s. Full tunnel without answer for {s} s
                           → switched off again automatically, so your internet keeps working
     └ why?               if the server never answers: does your router answer, does the internet work
                           WITHOUT the VPN (then it's the VPN), does the server name resolve
  2 Data both ways         data goes out but nothing comes back = server drops it (forwarding / NAT)
  3 Internet through it?   (full tunnel) or which networks go through it (split tunnel)
    Address clash          only shown when your local network (café, hotel) uses the VPN's range
    DNS in the tunnel      the config's DNS servers answer? A dead one makes every page wait
  + Your targets           optional. Name=address → ping · Name=address:port → connection

[bold]Deep test[/] (t, ~30 s, VPN on): biggest packet that gets through (suggests an MTU) and the stall pattern
  (fast replies mixed with seconds-long ones = same config on another device, one config per device).
[bold]Drop history[/] (h): when a connection broke, for how long, at which step.
[bold]Notifications[/]: while MazeWalker is open, a desktop message tells you when a connection breaks and when it works again.

[bold]Targets[/] = things BEHIND the VPN you want to reach (router, file server, intranet).
  You don't need any – steps 1 and 2 work alone. Suggestions come from the config (its DNS server).

[bold]Edit[/] (e)  WireGuard: name, full ↔ split tunnel, DNS, MTU, targets (old config kept as .bak).
         Home VPN: login server (empty = tailscale.com, or your Headscale), 'up' options, a private test name, targets.

[bold]Export / import[/]  b = export: VPN list + home settings + targets into one file; tick "configs" for a backup or
  device swap (then a password is required – keys inside). i = import: adds what's new, never overwrites.
  One config per device: a config moved to a second device makes both stall.

[bold]Sync[/] (s): your list, targets and home VPN settings on all your devices – never keys. Needs a private Git repo
  (your Gitea, GitHub …) – a new one or an existing one like your dotfiles: MazeWalker uses its own branch. First device: Start → you get 24 words. Other devices: Join → same Git address → the words.
  Then it syncs by itself (at start, every 5 min, after each change). A VPN that came by sync shows "no config here":
  Enter adds this device's own .conf. Removed on one device → gone on the others (only marked where a config exists).

[bold]Add a VPN[/] (a): pick the .conf → MazeWalker shows full/split, server and any ROOT commands
  (removed by default) → short name → your password once. Config: /etc/wireguard/<short name>.conf, root only.""",
"""[bold]Aufbau[/]
  LINKS   alle Verbindungen (Heim-VPN + jedes WireGuard-VPN) und der gesamte Verkehr
  RECHTS  nur die gewählte Verbindung, als nummerierte Schritte in fester Reihenfolge.
          [bold]Das erste ✗ ist das Problem.[/] Türkise Zeilen = was zu tun ist.
          Heim-VPN gewählt → seine Geräte und das Log werden auch gezeigt.

[bold]Tasten[/]  ↑↓ wählen · Enter an/aus (oder hinzufügen, in der „+“-Zeile) · a VPN dazu · e bearbeiten · x aus der Liste
        c jetzt prüfen · t Tiefentest · h Ausfälle · s Sync · m groß · ? Hilfe · q beenden
        Heim-VPN: n netcheck · p Gerät anpingen · l Log · o ohne sudo

[bold]WireGuard-Schritte[/]
  1 Server antwortet?       der Server muss in ~1 s antworten. Voller Tunnel ohne Antwort für {s} s
                            → wird automatisch wieder ausgeschaltet, damit dein Internet weiter geht
     └ warum?              antwortet der Server nie: antwortet dein Router, geht das Internet OHNE VPN
                            (dann liegt es am VPN), wird der Servername gefunden
  2 Daten in beide Richtungen  raus ja, zurück nichts = der Server verwirft sie (Weiterleitung / NAT)
  3 Internet darüber?       (voller Tunnel) oder welche Netze darüber laufen (geteilter Tunnel)
    Adresskonflikt          nur wenn dein lokales Netz (Café, Hotel) den Bereich des VPNs nutzt
    DNS im Tunnel           antworten die DNS-Server der Konfiguration? Ein toter lässt jede Seite warten
  + Deine Ziele             optional. Name=Adresse → Ping · Name=Adresse:Port → Verbindung

[bold]Tiefentest[/] (t, ~30 s, VPN an): größte Paketgröße, die durchkommt (MTU-Vorschlag), und Hänger-Muster
  (schnelle Antworten gemischt mit sekundenlangen = dieselbe Konfiguration auf einem anderen Gerät).
[bold]Ausfälle[/] (h): wann eine Verbindung gestört war, wie lange, bei welchem Schritt.
[bold]Meldungen[/]: solange MazeWalker offen ist, sagt eine Desktop-Meldung, wenn eine Verbindung ausfällt und wenn sie wieder geht.

[bold]Ziele[/] = Dinge HINTER dem VPN, die du erreichen willst (Router, Dateiserver, Intranet).
  Brauchst du nicht – Schritte 1 und 2 gehen allein. Vorschläge kommen aus der Konfiguration (ihr DNS-Server).

[bold]Bearbeiten[/] (e)  WireGuard: Name, voller ↔ geteilter Tunnel, DNS, MTU, Ziele (alte Datei bleibt als .bak).
         Heim-VPN: Anmeldeserver (leer = tailscale.com, oder dein Headscale), 'up'-Optionen, privater Testname, Ziele.

[bold]Export / Import[/]  b = Export: VPN-Liste + Heim-Einstellungen + Ziele in eine Datei; Haken „Konfigurationen“ für Backup
  oder Gerätetausch (dann Passwort Pflicht – Schlüssel drin). i = Import: fügt Neues hinzu, überschreibt nie.
  Eine Konfiguration pro Gerät: auf einem zweiten Gerät hängen beide.

[bold]Sync[/] (s): Liste, Ziele und Heim-VPN-Einstellungen auf allen Geräten – nie Schlüssel. Braucht ein privates Git-Repo
  (dein Gitea, GitHub …) – ein neues oder ein vorhandenes wie deine Dotfiles: MazeWalker nutzt einen eigenen Branch. Erstes Gerät: Starten → du bekommst 24 Wörter. Andere Geräte: Beitreten → gleiche Git-Adresse → die Wörter.
  Danach synchronisiert es von selbst (beim Start, alle 5 min, nach jeder Änderung). Ein VPN, das per Sync kam, zeigt
  „keine Konfig. hier“: Enter fügt die eigene .conf dieses Geräts hinzu. Auf einem Gerät entfernt → auf den anderen weg
  (nur markiert, wo eine Konfiguration liegt).

[bold]VPN hinzufügen[/] (a): .conf wählen → MazeWalker zeigt voll/geteilt, Server und ROOT-Befehle
  (standardmäßig entfernt) → Kurzname → einmal Passwort. Konfiguration: /etc/wireguard/<Kurzname>.conf, nur root.""")

# ── 0.7 desktop notifications (notify.py) ──
NOTE_DROP = L("{name}: problem at step {step}", "{name}: Problem bei Schritt {step}")
NOTE_BACK = L("{name} works again", "{name} geht wieder")
NOTE_BACK_BODY = L("was broken for {dur}", "war {dur} gestört")

# ── 0.8 sync (sync.py, sync_git.py) ──
SYNC_ERR = {
    "SYNC_COUNT": L("Need 24 words – you typed {where}.", "Es braucht 24 Wörter – du hast {where} eingegeben."),
    "SYNC_UNKNOWN": L("Word number {where} is not on the list – check the spelling (the first 4 letters are enough).",
                      "Wort Nummer {where} steht nicht in der Liste – Schreibweise prüfen (die ersten 4 Buchstaben reichen)."),
    "SYNC_CHECK": L("All words are known, but one is wrong or two are swapped.", "Alle Wörter bekannt, aber eins ist falsch oder zwei sind vertauscht."),
    "SYNC_WORDLIST": L("The word list file was changed – install MazeWalker again.", "Die Wortliste wurde verändert – MazeWalker neu installieren."),
    "SYNC_NOT_OURS": L("The sync file in the repo is not from MazeWalker.", "Die Sync-Datei im Repo ist nicht von MazeWalker."),
    "SYNC_NEWER": L("The sync file was written by a newer MazeWalker – update this one.", "Die Sync-Datei ist von einem neueren MazeWalker – diesen aktualisieren."),
    "SYNC_BROKEN": L("The sync file can't be opened with your words (changed by someone, or other words).",
                     "Die Sync-Datei lässt sich mit deinen Wörtern nicht öffnen (verändert, oder andere Wörter)."),
    "SYNC_EMPTY": L("No sync data for these words in this repo – check the words and the Git address.",
                    "Keine Sync-Daten für diese Wörter in diesem Repo – Wörter und Git-Adresse prüfen."),
    "SYNC_BUSY": L("Another device synced at the same moment several times – try again.", "Ein anderes Gerät hat mehrmals gleichzeitig synchronisiert – nochmal versuchen."),
    "SYNC_AUTH": L("Git login failed – s → Sync now (asks your key passphrase), or check your access to the repo.",
                   "Git-Anmeldung fehlgeschlagen – s → Jetzt synchronisieren (fragt dein Schlüssel-Passwort), oder Zugriff aufs Repo prüfen."),
    "SYNC_NET": L("Git server not reachable – network or VPN down?", "Git-Server nicht erreichbar – Netz oder VPN weg?"),
    "SYNC_NO_REPO": L("Git repo not found – check the address (create an empty private repo first).",
                      "Git-Repo nicht gefunden – Adresse prüfen (vorher ein leeres privates Repo anlegen)."),
    "SYNC_GIT": L("Git error: {where}", "Git-Fehler: {where}"),
    "SYNC_NO_GIT": L("git is not installed – {where}", "git ist nicht installiert – {where}"),
    "SYNC_PROTECTED": L("The Git server refuses the push (protected branch or a server rule): {where}",
                        "Der Git-Server lehnt das Hochladen ab (geschützter Branch oder Server-Regel): {where}"),
}
SYNC_TITLE = L("Sync between your devices", "Sync zwischen deinen Geräten")
SYNC_INTRO = L("Syncs your VPN list, targets and home VPN settings – never keys (each device needs its own config).\n"
               "Everything is encrypted on this device; the Git repo only sees scrambled data and the time.\n"
               "Your 24 words are the only way in.",
               "Synchronisiert VPN-Liste, Ziele und Heim-VPN-Einstellungen – nie Schlüssel (jedes Gerät braucht seine eigene Konfiguration).\n"
               "Alles wird auf diesem Gerät verschlüsselt; das Git-Repo sieht nur unlesbare Daten und die Uhrzeit.\n"
               "Deine 24 Wörter sind der einzige Zugang.")
SYNC_NEW = L("Start sync (first device – you get 24 new words)", "Sync starten (erstes Gerät – du bekommst 24 neue Wörter)")
SYNC_JOIN = L("Join (I already have the 24 words)", "Beitreten (ich habe die 24 Wörter schon)")
SYNC_REMOTE_LABEL = L("SSH address of a private Git repo – a new empty one or an existing one (e.g. your dotfiles). Same on every device.",
                      "SSH-Adresse eines privaten Git-Repos – ein neues leeres oder ein vorhandenes (z. B. deine Dotfiles). Auf jedem Gerät gleich.")
SYNC_REMOTE_EXAMPLE = "ssh://git@gitea.example.org:2222/you/dotfiles.git"
SYNC_BRANCH_LABEL = L("Branch (MazeWalker's own – never touches your other branches; same on every device)",
                      "Branch (MazeWalkers eigener – berührt deine anderen Branches nie; auf jedem Gerät gleich)")
SYNC_WORDS_LABEL = L("Your 24 words (spaces between them – the first 4 letters per word are enough)",
                     "Deine 24 Wörter (Leerzeichen dazwischen – die ersten 4 Buchstaben pro Wort reichen)")
SYNC_GO = L("Go", "Los")
SYNC_NEED_REMOTE = L("Enter the Git address first.", "Erst die Git-Adresse eingeben.")
SYNC_WORDS_TITLE = L("Your 24 words – write them down", "Deine 24 Wörter – aufschreiben")
SYNC_WORDS_NOTE = L("These words are the ONLY way in – lost words = lost sync (your devices keep their list).\n"
                    "Anyone with them can read your list (no keys inside). Paper or password manager – no photo, no cloud.\n"
                    "On another device: s → Join → same Git address → these words.",
                    "Diese Wörter sind der EINZIGE Zugang – Wörter weg = Sync weg (deine Geräte behalten ihre Liste).\n"
                    "Wer sie hat, kann deine Liste lesen (keine Schlüssel drin). Papier oder Passwort-Manager – kein Foto, keine Cloud.\n"
                    "Auf einem anderen Gerät: s → Beitreten → gleiche Git-Adresse → diese Wörter.")
SYNC_WORDS_DONE = L("I wrote them down", "Habe ich aufgeschrieben")
SYNC_MENU_NOW = L("Sync now", "Jetzt synchronisieren")
SYNC_MENU_WORDS = L("Show my 24 words", "Meine 24 Wörter zeigen")
SYNC_MENU_LEAVE = L("Leave sync on this device", "Sync auf diesem Gerät beenden")
SYNC_MENU_INFO = L("Git: {remote}\nLast sync: {last}", "Git: {remote}\nLetzter Sync: {last}")
SYNC_SHOW_WORDS_ASK = L("Show your 24 words on screen? (anyone looking can read them)", "Deine 24 Wörter anzeigen? (wer mitschaut, kann sie lesen)")
SYNC_LEAVE_ASK = L("Leave sync on this device? Your list stays here, the vault stays in Git. To join again you need the 24 words.",
                   "Sync auf diesem Gerät beenden? Deine Liste bleibt hier, der Tresor bleibt im Git. Zum erneuten Beitreten brauchst du die 24 Wörter.")
SYNC_LEFT = L("Sync ended on this device.", "Sync auf diesem Gerät beendet.")
SYNC_RUNNING = L("Syncing …", "Synchronisiere …")
SYNC_PASSPHRASE = L("Sync – git may ask for your SSH key passphrase:", "Sync – git fragt evtl. nach dem Passwort deines SSH-Schlüssels:")
SYNC_NOTHING = L("Synced – nothing new.", "Synchronisiert – nichts Neues.")
SYNC_DONE = L("Synced: {what}", "Synchronisiert: {what}")
SYNC_ADDED = L("{n} new (add their configs here)", "{n} neu (Konfigurationen hier hinzufügen)")
SYNC_UPDATED = L("{n} changed", "{n} geändert")
SYNC_REMOVED = L("{n} removed", "{n} entfernt")
SYNC_MARKED = L("{n} removed on another device", "{n} auf anderem Gerät entfernt")
SYNC_HOME = L("home VPN settings", "Heim-VPN-Einstellungen")
SYNC_FAILED = L("Sync failed", "Sync fehlgeschlagen")
NOCONF_STATE = L("no config here", "keine Konfig. hier")
NOCONF_ROW = L("No config on this device yet", "Noch keine Konfiguration auf diesem Gerät")
NOCONF_DETAIL = L("came by sync – the list syncs, keys never do", "kam per Sync – die Liste wird synchronisiert, Schlüssel nie")
NOCONF_FIX = L("Enter = add this device's own .conf (one config per device – ask the admin for one)",
               "Enter = eigene .conf für dieses Gerät hinzufügen (eine Konfiguration pro Gerät – Admin fragen)")
REMOVED_ELSEWHERE = L("Removed on another device", "Auf einem anderen Gerät entfernt")
REMOVED_ELSEWHERE_FIX = L("x = remove it here too · e = keep it (any change brings it back on all devices)",
                          "x = hier auch entfernen · e = behalten (jede Änderung bringt es auf allen Geräten zurück)")

# ── 0.8.3 – checks from the field case 18.12.2026 ──
PUBKEY_ROW = L("This device's public key: {key}", "Öffentlicher Schlüssel dieses Geräts: {key}")
PUBKEY_DETAIL = L("the server must list exactly this key as an active client", "der Server muss genau diesen Schlüssel als aktiven Client führen")
PUBKEY_FIX = L("compare it on the server (UniFi: VPN server → clients): missing or off → activate + Apply Changes; another key there → this is the wrong config",
               "am Server vergleichen (UniFi: VPN-Server → Clients): fehlt oder aus → aktivieren + Apply Changes; dort ein anderer Schlüssel → falsche Konfiguration")
PUBKEY_UNKNOWN = L("This device's public key: not known yet (VPN added before 0.8.3)", "Öffentlicher Schlüssel dieses Geräts: noch unbekannt (VPN vor 0.8.3 hinzugefügt)")
PUBKEY_UNKNOWN_FIX = L("press e and Save once – then MazeWalker shows it here", "e drücken und einmal Speichern – dann zeigt MazeWalker ihn hier")
VIA_OTHER_VPN = L("Your server is reached through the VPN {name}", "Dein Server wird über das VPN {name} erreicht")
VIA_OTHER_VPN_DETAIL = L("{ip} → {dev}: this VPN's handshake goes into the other tunnel and arrives from inside – servers usually don't answer that",
                         "{ip} → {dev}: der Handshake dieses VPNs geht in den anderen Tunnel und kommt von innen an – darauf antworten Server meist nicht")
VIA_OTHER_VPN_FIX = L("switch {name} off first, then this one", "erst {name} ausschalten, dann dieses")
SAME_SERVER = L("{name} goes to the same server", "{name} geht zum selben Server")
SAME_SERVER_FIX = L("two configs for one server are usually two devices (laptop / phone) – use only this device's own config, the same key on two devices makes both stall",
                    "zwei Konfigurationen für einen Server sind meist zwei Geräte (Laptop / Handy) – nur die eigene dieses Geräts nutzen, derselbe Schlüssel auf zwei Geräten lässt beide hängen")
SAME_NETS = L("{name} is on and also carries {nets}", "{name} ist an und trägt auch {nets}")
SAME_NETS_FIX = L("only one VPN gets that traffic – switch {name} off", "nur ein VPN bekommt diesen Verkehr – {name} ausschalten")
TARGET_IS_NETWORK = L("{name}  {target}  is a network, not a device – it never answers", "{name}  {target}  ist ein Netz, kein Gerät – das antwortet nie")
TARGET_IS_NETWORK_FIX = L("e → targets: a device, e.g. the router (often .1)", "e → Ziele: ein Gerät, z. B. der Router (oft .1)")
