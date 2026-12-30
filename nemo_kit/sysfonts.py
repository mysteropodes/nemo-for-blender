"""Retrouver sur la machine la police qu'un document demande, d'après la table des noms des fichiers de police."""
import io
import os
import struct
from . import machine

ROOTS = {"ios": ("/System/Library/Fonts", "~/Documents/Fonts"), "darwin": ("/System/Library/Fonts", "/Library/Fonts", "~/Library/Fonts"), "win32": ("C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts")}.get(machine.KIND, ("/usr/share/fonts", "/usr/local/share/fonts", "/var/lib/flatpak/runtime/org.freedesktop.Platform", "~/.local/share/fonts", "~/.fonts"))
GENERIC = {"sans-serif": "helvetica", "serif": "times", "monospace": "menlo", "system-ui": "helvetica", "-apple-system": "helvetica", "arial": "arial"}
if not machine.APPLE:                                     # ni Helvetica ni Menlo ailleurs
    GENERIC.update({"monospace": "consolas" if machine.WIN else "dejavusansmono", "serif": "timesnewroman" if machine.WIN else "liberationserif"})
WEIGHTS = ("thin", "extralight", "ultralight", "light", "regular", "book", "medium", "semibold", "demibold", "bold", "extrabold", "heavy", "black", "italic", "oblique")
_index = None


def sfnt(path):
    """(famille, style, cadre / cadratin) de la première police du fichier, ou de ses octets quand elle est rangée dans le projet"""
    with io.BytesIO(path) if isinstance(path, bytes) else open(path, "rb") as f:
        head = f.read(12)
        base = 0
        if head[:4] == b"ttcf":
            base = struct.unpack(">I", f.read(4))[0]
            f.seek(base)
            head = f.read(12)
        if head[:4] not in (b"\0\1\0\0", b"OTTO", b"true"):
            return None
        n = struct.unpack(">H", head[4:6])[0]
        tables = {t[:4]: struct.unpack(">II", t[8:16]) for t in (f.read(16) for _ in range(min(n, 80))) if len(t) == 16}
        off, ln = tables[b"head"]
        f.seek(off)
        h = f.read(54)
        upem, (y0, y1) = struct.unpack(">H", h[18:20])[0], (struct.unpack(">h", h[k:k + 2])[0] for k in (38, 42))
        off, ln = tables[b"name"]
        f.seek(off)
        d = f.read(min(ln, 1 << 20))
    count, start = struct.unpack(">HH", d[2:6])
    got = {}
    for i in range(count):
        plat, enc, lang, kind, size, at = struct.unpack(">6H", d[6 + 12 * i:18 + 12 * i])
        if kind in (1, 2, 6, 16, 17):
            s = d[start + at:start + at + size]
            s = s.decode("utf-16-be" if plat in (0, 3) else "mac-roman", "replace")
            if kind not in got or lang in (0x409, 0):
                got[kind] = s
    return got.get(16, got.get(1, "")), got.get(17, got.get(2, "")), (y1 - y0) / max(upem, 1), got.get(6, "")


def key(s):
    return "".join(c for c in s.lower() if c.isalnum())


def index():
    global _index
    if _index is None:
        _index = {}
        for root in ROOTS:
            for d, _s, files in os.walk(os.path.expanduser(root)):
                for f in files:
                    if f.lower().endswith((".ttf", ".otf", ".ttc", ".otc")):
                        try:
                            q = sfnt(os.path.join(d, f))
                        except (OSError, struct.error, KeyError, ValueError, IndexError):
                            continue
                        if q and q[0]:
                            _index.setdefault(key(q[0]), []).append((key(q[1]), os.path.join(d, f), q[2]))
                            _index.setdefault(key(q[3]), []).append((key(q[1]), os.path.join(d, f), q[2]))
    return _index


def find(families, bold=False, italic=False):
    """(fichier, cadre / cadratin, est-ce vraiment la police demandée ?) ou None"""
    fonts = index()
    for i, name in enumerate([f.strip(" '\"") for f in families.split(",")] + ["helvetica", "arial", "liberationsans", "dejavusans", "notosans"]):
        k = key(GENERIC.get(name.lower(), name))
        style = ""
        L = fonts.get(k)
        while not L and any(k.endswith(w) and len(k) > len(w) + 2 for w in WEIGHTS):         # « AvenirNext-Bold »
            w = next(w for w in WEIGHTS if k.endswith(w))
            k, style = k[:-len(w)], w + style
            L = fonts.get(k)
        if L:
            slant = italic or "italic" in style or "oblique" in style
            want = style.replace("italic", "").replace("oblique", "") or ("bold" if bold else "regular")

            def far(q):
                s = q[0]
                tilt = "italic" in s or "oblique" in s
                s = s.replace("italic", "").replace("oblique", "") or "regular"
                return (tilt != slant, s != want, not (want == "regular" and s in ("roman", "book", "normal", "medium")), "condensed" in s, len(s))
            q = min(L, key=far)
            if want == "bold" and "bold" not in q[0] and k.startswith("helvetica") and fonts.get("arial"):      # la graisse est rangée dans un fichier que Blender ne lit qu'en partie : Arial a le même dessin
                return min(fonts["arial"], key=far)[1:3] + (False,)
            return q[1], q[2], i < len(families.split(",")) and (name.lower() not in GENERIC or name.lower() == "arial")
    return None
