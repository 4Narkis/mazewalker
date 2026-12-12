"""sync.py – sync between your devices with a 24-word code (MazeWalker 0.8).

Does:      the word code (BIP39 word list), keys from the words, the encrypted sync file ("vault"),
           merging per item (newest change wins), applying the result to the local list, the local
           sync settings file, and one sync round over any "way" (Git today; WebDAV etc. later).
Does NOT:  talk to the network itself (a way does: sync_git.py), sync WireGuard keys/configs
           (user decision 12.12.2026: one config per device), touch /etc.
Called by: mazewalker.py (s = sync, setup screens), tests/test_sync.py.

How it works (plain): the 24 words ARE your sync identity. From them come (a) a sync id = which file
is yours and (b) the key that scrambles it. The storage only ever sees scrambled bytes + the time.
Lost words = no way in (by design) – write them down.

Contents:  1 change here · 2 words · 3 keys + vault · 4 items + merge + apply · 5 local settings · 6 one round
"""
from __future__ import annotations

import base64, hashlib, json, os, re, time
from typing import Callable, Protocol

import wgconf

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
# Word list: the standard BIP39 English list (same as Brave/hardware wallets). Any 4 first letters name
# exactly one word, so typing 4 letters per word is enough. The fingerprint below stops a changed list.
WORDLIST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "bip39-english.txt")
WORDLIST_SHA256 = "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
WORD_COUNT = 24             # 24 words = 256 bit (user decision 12.12.2026: strong even against quantum computers)
FORMAT = "mazewalker-sync"
FORMAT_VERSION = 1
# Local sync settings (way, address, the words as hex). 0600, never synced. Env MAZEWALKER_SYNC wins (tests).
SYNC_FILE = "~/.config/mazewalker/sync.json"
# Fields that travel. Whitelist on purpose: a field not listed here never leaves the device.
VPN_FIELDS = ("name", "interface", "type", "full_tunnel", "networks", "dns", "endpoints", "checks", "added", "changed")
HOME_FIELDS = ("name", "login_server", "up_flags", "test_name", "checks", "changed")
# ════════════════════════════════════════════════════════════════════

ENTROPY_BYTES = WORD_COUNT * 11 * 32 // 33 // 8        # BIP39: 24 words = 264 bit = 256 bit + 8 bit checksum


class SyncError(ValueError):
    """code = short code (texts.py SYNC_ERR), where = details (word numbers, git output tail)."""
    def __init__(self, code: str, where: str = ""):
        super().__init__(code); self.code, self.where = code, where


# ═════ 2. words ═════
_words: list[str] = []


def wordlist() -> list[str]:
    """The 2048 words, checked against WORDLIST_SHA256 once."""
    if not _words:
        with open(WORDLIST_FILE, "rb") as f:
            raw = f.read()
        if hashlib.sha256(raw).hexdigest() != WORDLIST_SHA256:
            raise SyncError("SYNC_WORDLIST")
        _words.extend(raw.decode().split())
    return _words


def to_words(entropy: bytes) -> list[str]:
    """32 random bytes → 24 words (BIP39: last 8 bits = start of sha256 = checksum)."""
    wl = wordlist()
    bits = bin(int.from_bytes(entropy, "big"))[2:].zfill(len(entropy) * 8)
    bits += bin(hashlib.sha256(entropy).digest()[0])[2:].zfill(8)[: len(entropy) * 8 // 32]
    return [wl[int(bits[i:i + 11], 2)] for i in range(0, len(bits), 11)]


def new_entropy() -> bytes:
    return os.urandom(ENTROPY_BYTES)


def find_word(typed: str) -> str | None:
    """'aban' / 'abandon' / 'ABANDN' → 'abandon'. The first 4 letters decide (rest may have typos –
    the checksum still catches a wrong word). Words with 3 letters must be typed fully."""
    w = typed.strip().lower()
    if len(w) < 3:
        return None
    for x in wordlist():
        if (len(w) >= 4 and x[:4] == w[:4]) or x == w:
            return x
    return None


def from_words(text: str) -> bytes:
    """Typed words → 32 bytes. Numbers ('1.', '12)') and commas are ignored.
    Errors: SYNC_COUNT (where = how many), SYNC_UNKNOWN (where = word numbers), SYNC_CHECK (a word is wrong/swapped)."""
    parts = [p for p in re.split(r"[\s,;]+", text.strip()) if p and not re.fullmatch(r"\d+[.):]?", p)]
    parts = [re.sub(r"^\d+[.):]", "", p) for p in parts]
    if len(parts) != WORD_COUNT:
        raise SyncError("SYNC_COUNT", str(len(parts)))
    found = [find_word(p) for p in parts]
    bad = [str(n + 1) for n, f in enumerate(found) if f is None]
    if bad:
        raise SyncError("SYNC_UNKNOWN", ", ".join(bad))
    wl = wordlist()
    bits = "".join(bin(wl.index(f))[2:].zfill(11) for f in found)
    n = len(bits) * 32 // 33
    entropy = int(bits[:n], 2).to_bytes(n // 8, "big")
    if to_words(entropy) != found:
        raise SyncError("SYNC_CHECK")
    return entropy


# ═════ 3. keys + vault ═════
def derive(entropy: bytes) -> tuple[str, bytes]:
    """(sync id, key). HKDF-SHA256 with two different labels → two independent values.
    No slow Argon2 here: 256 random bits can't be guessed anyway (Argon2 protects weak passwords)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    def h(label: bytes) -> bytes:
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"mazewalker-sync-v1", info=label).derive(entropy)
    return h(b"sync id").hex(), h(b"vault key")


def file_name(entropy: bytes) -> str:
    """Name of your vault in the storage – reveals nothing but 'some MazeWalker vault'."""
    return f"mazewalker-{derive(entropy)[0][:16]}.sync"


def seal(items: dict, entropy: bytes) -> str:
    """items → file text. ChaCha20-Poly1305 (256-bit key, random nonce): scrambles and detects any change."""
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    sid, key = derive(entropy)
    nonce = os.urandom(12)
    head = {"format": FORMAT, "version": FORMAT_VERSION, "id": sid, "cipher": {"name": "chacha20-poly1305", "nonce": base64.b64encode(nonce).decode()}}
    data = ChaCha20Poly1305(key).encrypt(nonce, json.dumps({"items": items}, sort_keys=True).encode(), json.dumps(head, sort_keys=True).encode())
    return json.dumps({**head, "data": base64.b64encode(data).decode()}, indent=1) + "\n"


def open_vault(text: str, entropy: bytes) -> dict:
    """File text → items. Errors: SYNC_NOT_OURS, SYNC_NEWER, SYNC_BROKEN (changed / not for these words)."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    try:
        f = json.loads(text)
        assert isinstance(f, dict) and f.get("format") == FORMAT
    except (json.JSONDecodeError, AssertionError):
        raise SyncError("SYNC_NOT_OURS")
    if f.get("version", 0) > FORMAT_VERSION:
        raise SyncError("SYNC_NEWER")
    sid, key = derive(entropy)
    head = {k: f[k] for k in ("format", "version", "id", "cipher") if k in f}
    try:
        if f.get("id") != sid:
            raise InvalidTag
        plain = ChaCha20Poly1305(key).decrypt(base64.b64decode(f["cipher"]["nonce"]), base64.b64decode(f["data"]),
                                              json.dumps(head, sort_keys=True).encode())
    except (InvalidTag, KeyError, ValueError, TypeError):
        raise SyncError("SYNC_BROKEN")
    items = json.loads(plain).get("items", {})
    return items if isinstance(items, dict) else {}


# ═════ 4. items + merge + apply ═════
# Item = {"t": change time, "data": {...}} or {"t": time, "deleted": True}. Keys: "vpn:<interface>", "home".
def local_items(profiles: list[dict], home: dict | None, deleted: dict[str, float]) -> dict:
    """What this device has to offer. Entries marked 'removed on another device' are left out, so the
    removal stays – unless you change them again (then 'changed' is newer and they come back everywhere)."""
    items = {f"vpn:{k}": {"t": t, "deleted": True} for k, t in deleted.items()}
    for p in profiles:
        if p.get("removed_elsewhere"):
            continue
        items[f"vpn:{p['interface']}"] = {"t": float(p.get("changed", 0)), "data": {k: p[k] for k in VPN_FIELDS if k in p}}
    if home is not None:
        items["home"] = {"t": float(home.get("changed", 0)), "data": {k: home[k] for k in HOME_FIELDS if k in home}}
    return items


def merge(local: dict, remote: dict) -> dict:
    """Per item the newest change wins. Same time → this device's version."""
    out = dict(remote)
    for k, v in local.items():
        if k not in out or v["t"] >= out[k]["t"]:
            out[k] = v
    return out


def apply(merged: dict, profiles: list[dict], home: dict | None) -> tuple[list[dict], dict | None, dict]:
    """Bring the merged state into the local list. Never deletes a VPN that has a config on this device:
    it is only marked (you decide with x). Returns (profiles, home, report{added, updated, removed, marked, home})."""
    rep = {"added": [], "updated": [], "removed": [], "marked": [], "home": False}
    ps = [dict(p) for p in profiles]
    by = {p["interface"]: p for p in ps}
    for key, it in merged.items():
        if not key.startswith("vpn:"):
            continue
        iface = key[4:]; p = by.get(iface)
        if it.get("deleted"):
            if p and float(p.get("changed", 0)) < it["t"]:
                if p.get("config_here", True):
                    if not p.get("removed_elsewhere"):
                        p["removed_elsewhere"] = True; rep["marked"].append(p.get("name") or iface)
                else:
                    ps.remove(p); del by[iface]; rep["removed"].append(p.get("name") or iface)
            continue
        data = {k: v for k, v in (it.get("data") or {}).items() if k in VPN_FIELDS}
        if data.get("interface") != iface or wgconf.iface_error(iface):
            continue                                  # broken item – the name ends up in sudo commands and /etc paths
        if p is None:
            new = {**data, "config_here": False}; ps.append(new); by[iface] = new; rep["added"].append(data.get("name") or iface)
        elif it["t"] > float(p.get("changed", 0)):
            p.update(data); p.pop("removed_elsewhere", None); rep["updated"].append(data.get("name") or iface)
    h = merged.get("home")
    if h and not h.get("deleted") and (home is None or h["t"] > float(home.get("changed", 0))):
        home = {**(home or {}), **{k: v for k, v in h["data"].items() if k in HOME_FIELDS}}; rep["home"] = True
    return ps, home, rep


def changed_anything(rep: dict) -> bool:
    return bool(rep["added"] or rep["updated"] or rep["removed"] or rep["marked"] or rep["home"])


# ═════ 5. local sync settings (this device only) ═════
INFO = ("MazeWalker sync settings for THIS device. 'entropy' = your 24 words as hex – keep this file private "
        "(0600). 'way'/'remote'/'branch' = where the encrypted vault lives. 'deleted' = removals not yet uploaded. "
        "Delete this file = leave sync on this device (your list stays, the vault stays).")


def _state_path(path: str | None = None) -> str:
    return os.path.expanduser(path or os.environ.get("MAZEWALKER_SYNC") or SYNC_FILE)


def load_state(path: str | None = None) -> dict:
    """{} = sync not set up."""
    try:
        with open(_state_path(path), encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) and s.get("entropy") else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state: dict, path: str | None = None) -> None:
    p = _state_path(path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = f"{p}.tmp-{os.getpid()}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)      # private from the first byte
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"_info": INFO, **{k: v for k, v in state.items() if k != "_info"}}, f, indent=1)
        f.write("\n")
    os.replace(tmp, p)


def remember_delete(interface: str, path: str | None = None) -> None:
    """x on this device: tell the other devices on the next sync (only if sync is set up)."""
    s = load_state(path)
    if s:
        s.setdefault("deleted", {})[interface] = time.time(); save_state(s, path)


# ═════ 6. one sync round over any way ═════
class Way(Protocol):
    """A place for the vault. fetch() → text or None (nothing there yet). push(text) → False if someone
    else pushed in between (then we fetch, merge and try again). Errors: SyncError."""
    def fetch(self, name: str) -> str | None: ...
    def push(self, name: str, text: str) -> bool: ...


def sync_once(way: Way, state: dict, profiles: list[dict], home: dict | None, joining: bool = False,
              save: Callable[[list[dict], dict | None], None] | None = None) -> dict:
    """Fetch → merge → save locally → upload. Returns the report (+ 'pushed'). joining=True: the vault
    must already exist (typed words of an existing sync), else SYNC_EMPTY – nothing is changed then."""
    entropy = bytes.fromhex(state["entropy"]); name = file_name(entropy)
    for _ in range(3):
        text = way.fetch(name)
        if text is None and joining:
            raise SyncError("SYNC_EMPTY")
        remote = open_vault(text, entropy) if text else {}
        merged = merge(local_items(profiles, home, state.get("deleted", {})), remote)
        new_ps, new_home, rep = apply(merged, profiles, home)
        if changed_anything(rep) and save:
            save(new_ps, new_home)
        profiles, home = new_ps, new_home
        rep["pushed"] = False
        if merged == remote or way.push(name, seal(merged, entropy)):
            rep["pushed"] = merged != remote
            state["deleted"] = {}; state["last_sync"] = time.time()
            return rep
    raise SyncError("SYNC_BUSY")
