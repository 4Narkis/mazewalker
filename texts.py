"""texts.py – screen texts for the VPN-profile parts of MazeWalker, English + German.

Does:      L(en, de) picks the language; T[code] maps short error codes to plain text.
Does NOT:  hold the older dashboard texts yet (still inside mazewalker.py, move later).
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
BAD_TARGETS = L("Can't use: {bad} – write Name=address or Name=address:port",
                "Nicht verwendbar: {bad} – so schreiben: Name=Adresse oder Name=Adresse:Port")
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
HOME_RECONNECT = L("Saved. New login server / options apply the next time you switch it on.",
                   "Gespeichert. Neuer Anmeldeserver / Optionen gelten beim nächsten Einschalten.")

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
    "VAULT_NO_LIB": L("Encryption needs the 'cryptography' package – run install.sh again.", "Verschlüsselung braucht das Paket 'cryptography' – install.sh nochmal ausführen."),
    "VAULT_WRITE": L("Can't write the file there.", "Datei kann dort nicht geschrieben werden."),
})
