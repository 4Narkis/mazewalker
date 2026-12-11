"""vault.py – export/import file: your VPN list, home VPN settings and (optional) the configs.

Does:      pack() → file content, unpack() → data, plan() → what an import would add/skip.
           With a password: Argon2id (slow, memory-hard) → key → ChaCha20-Poly1305 (encrypts + detects any change).
           Without a password: plain JSON – only allowed when NO configs (= no private keys) are inside.
Does NOT:  read /etc/wireguard or write anything (mazewalker.py does that), keep passwords anywhere.
Called by: mazewalker.py (export/import screens), install.sh (--import of a plain settings file), tests.
Change here: KDF cost (box below). Needs: python package 'cryptography' (installed by install.sh) – only for encrypted files.
"""
from __future__ import annotations

import base64, json, os, time

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
FORMAT = "mazewalker-export"
OLD_FORMATS = ("vpn-top-export",)   # files from before the rename still open
FORMAT_VERSION = 1
# Argon2id cost – RFC 9106 §4, second recommended option: 64 MiB memory, 3 passes, 4 lanes.
# Higher = slower to guess passwords, but also slower to open on a weak device (~0.3–1 s on a PC).
KDF_MEMORY_KIB = 65536
KDF_ITERATIONS = 3
KDF_LANES = 4
MIN_PASSWORD_CHARS = 10
FILE_SUFFIX = ".vpnx"
# ════════════════════════════════════════════════════════════════════


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _key(password: str, salt: bytes, mem: int, it: int, lanes: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
    return Argon2id(salt=salt, length=32, iterations=it, lanes=lanes, memory_cost=mem).derive(password.encode())


def pack(home: dict | None, profiles: list[dict], configs: dict[str, str] | None, password: str) -> str:
    """File content. configs = {interface: config text} or None. Error codes: VAULT_NEED_PASSWORD, VAULT_SHORT_PASSWORD."""
    if configs and not password:
        raise ValueError("VAULT_NEED_PASSWORD")
    if password and len(password) < MIN_PASSWORD_CHARS:
        raise ValueError("VAULT_SHORT_PASSWORD")
    body = {"created": time.strftime("%Y-%m-%d %H:%M"), "home": home, "profiles": profiles}
    if configs:
        body["configs"] = configs
    if not password:
        return json.dumps({"format": FORMAT, "version": FORMAT_VERSION, "encrypted": False, **body}, indent=2, ensure_ascii=False) + "\n"
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    salt, nonce = os.urandom(16), os.urandom(12)
    head = {"format": FORMAT, "version": FORMAT_VERSION, "encrypted": True,
            "kdf": {"name": "argon2id", "memory_kib": KDF_MEMORY_KIB, "iterations": KDF_ITERATIONS, "lanes": KDF_LANES, "salt": _b64(salt)},
            "cipher": {"name": "chacha20-poly1305", "nonce": _b64(nonce)}}
    aad = json.dumps(head, sort_keys=True).encode()          # header can't be changed without the file failing to open
    key = _key(password, salt, KDF_MEMORY_KIB, KDF_ITERATIONS, KDF_LANES)
    data = ChaCha20Poly1305(key).encrypt(nonce, json.dumps(body).encode(), aad)
    return json.dumps({**head, "data": _b64(data)}, indent=2) + "\n"


def is_encrypted(text: str) -> bool:
    try:
        return bool(json.loads(text).get("encrypted"))
    except (json.JSONDecodeError, AttributeError):
        return False


def unpack(text: str, password: str = "") -> dict:
    """{'home', 'profiles', 'configs'?, 'created'}. Error codes: VAULT_NOT_OURS, VAULT_NEWER, VAULT_PASSWORD."""
    try:
        f = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("VAULT_NOT_OURS")
    if not isinstance(f, dict) or f.get("format") not in (FORMAT, *OLD_FORMATS):
        raise ValueError("VAULT_NOT_OURS")
    if f.get("version", 0) > FORMAT_VERSION:
        raise ValueError("VAULT_NEWER")
    if not f.get("encrypted"):
        if f.get("configs"):
            raise ValueError("VAULT_NOT_OURS")          # we never write keys unencrypted – someone edited this file
        return {k: f.get(k) for k in ("created", "home", "profiles")}
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    head = {k: f[k] for k in ("format", "version", "encrypted", "kdf", "cipher")}
    k = f["kdf"]
    key = _key(password, base64.b64decode(k["salt"]), k["memory_kib"], k["iterations"], k["lanes"])
    try:
        body = ChaCha20Poly1305(key).decrypt(base64.b64decode(f["cipher"]["nonce"]), base64.b64decode(f["data"]),
                                             json.dumps(head, sort_keys=True).encode())
    except InvalidTag:
        raise ValueError("VAULT_PASSWORD")              # wrong password OR file changed – can't tell which, by design
    return json.loads(body)


def plan(data: dict, have_ifaces: list[str], have_home: bool) -> dict:
    """What an import would do. Nothing is overwritten: existing VPNs are skipped, home only if none set yet."""
    new = [p for p in data.get("profiles") or [] if p.get("interface") and p["interface"] not in have_ifaces]
    skip = [p for p in data.get("profiles") or [] if p.get("interface") in have_ifaces]
    configs = data.get("configs") or {}
    return {"add": new, "skip": skip,
            "configs": {p["interface"]: configs[p["interface"]] for p in new if p["interface"] in configs},
            "home": data.get("home") if data.get("home") and not have_home else None,
            "home_skipped": bool(data.get("home")) and have_home}
