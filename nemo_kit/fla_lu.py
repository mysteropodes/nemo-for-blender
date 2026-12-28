"""Un .fla ouvert : son archive, ses scènes, ses symboles, ses calques et ses images clés, tels qu'ils sont écrits. Rien de Blender ici.
Un .fla récent est une archive zip de fichiers XML : la scène, un fichier par symbole de la bibliothèque, et les images à part.
Les formes ne sont lues qu'à la demande (fla_formes.py) : un long projet en contient des milliers, et toutes ne servent pas."""
import io
import os
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from .shapes2d import IDENT

MOST = 1 << 30                                          # octets lus dans un seul fichier de l'archive : au-delà, il est piégé ou abîmé
LAST = 16000                                            # images : la timeline du logiciel s'arrête là
NOTHING = "Ce fichier .fla est abîmé ou incomplet"


# ---------------------------------------------------------------- l'archive
class Archive:
    def __init__(self, path):
        with open(path, "rb") as f:
            b = bytearray(f.read())
        if b[:4] == b"\xd0\xcf\x11\xe0":
            raise ValueError("Ce .fla date d'avant 2010 et ne se lit pas ici : l'ouvrir dans son logiciel et l'enregistrer à nouveau en .fla")
        i = b.rfind(b"PK\x05\x06")
        if b[:2] != b"PK" or i < 0 or i + 20 > len(b):
            raise ValueError(NOTHING)
        size, at = struct.unpack("<II", b[i + 12:i + 20])
        if at < i and at + size != i and b[at:at + 4] == b"PK\x01\x02":       # le sommaire annonce souvent 54 octets de trop, et Python refuse alors l'archive
            b[i + 12:i + 16] = struct.pack("<I", i - at)
        try:
            self.zip = zipfile.ZipFile(io.BytesIO(bytes(b)))
        except (zipfile.BadZipFile, ValueError) as e:
            raise ValueError(NOTHING) from e
        self.names = {n.replace("\\", "/"): n for n in self.zip.namelist()}

    def get(self, name):
        """Les octets d'un fichier de l'archive, ou None"""
        n = self.names.get(name)
        if n is None or self.zip.getinfo(n).file_size > MOST:
            return None
        try:
            return self.zip.read(n)
        except (zipfile.BadZipFile, RuntimeError, OSError, EOFError, NotImplementedError, ValueError) as e:
            print(f"Import .fla : {name} illisible ({e})")
            return None
        except Exception as e:                          # zlib.error n'a pas de famille commune avec les autres
            print(f"Import .fla : {name} illisible ({e})")
            return None

    def xml(self, name):
        b = self.get(name)
        if b is None:
            return None
        if re.search(rb"<!(DOCTYPE|ENTITY)", b[:4096], re.I):       # jamais écrit par le logiciel, et de quoi remplir la mémoire
            return None
        try:
            root = ET.fromstring(b)
        except ET.ParseError:
            return None
        for e in root.iter():                           # tout est dans le même espace de noms : l'oublier
            e.tag = e.tag.rpartition("}")[2] if isinstance(e.tag, str) else ""
        return root


# ---------------------------------------------------------------- lire une valeur
def num(e, name, default=0.0):
    try:
        v = float(e.get(name, default))
    except (TypeError, ValueError):
        return default
    return v if abs(v) < 1e9 else default               # écarte aussi NaN


def whole(e, name, default=0):
    return int(num(e, name, default))


def yes(e, name, default=False):
    v = e.get(name)
    return default if v is None else v == "true"


def inside(e, *names):
    """Les enfants d'une liste rangée dans cet élément, sans se plaindre si elle manque"""
    for n in names:
        e = e.find(n) if e is not None else None
    return list(e) if e is not None else []


def matrix(e):
    """La matrice d'un élément, en pixels"""
    m = e.find("matrix/Matrix")
    return IDENT if m is None else (num(m, "a", 1.0), num(m, "b"), num(m, "c"), num(m, "d", 1.0), num(m, "tx"), num(m, "ty"))


def rgb(text):
    """« #rrvvbb » → trois nombres de 0 à 1"""
    s = str(text or "").lstrip("#")
    s = "".join(c * 2 for c in s) if len(s) == 3 else s
    try:
        return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(s) == 6 else (0.0, 0.0, 0.0)
    except ValueError:
        return 0.0, 0.0, 0.0


# ---------------------------------------------------------------- la timeline
@dataclass
class Key:
    """Une image clé, tenue pendant n images"""
    at: int
    n: int
    node: object                                        # son XML
    items: list                                         # ce qu'elle montre, du fond vers le devant

    @property
    def tween(self):
        return {"motion": "MOVE", "shape": "SHAPE", "motion object": "OBJECT"}.get(self.node.get("tweenType"), "")


@dataclass
class Layer:
    name: str
    kind: str                                           # normal, guide, mask, folder
    up: int                                             # rang de son dossier, de son masque ou de son guide, ou -1
    seen: bool
    locked: bool
    color: tuple
    keys: list
    alpha: float = 1.0
    mode: str = "NORMAL"


@dataclass
class Timeline:
    """Une scène, ou l'intérieur d'un symbole. Le premier calque est celui du dessus"""
    name: str
    layers: list

    @property
    def long(self):
        return max((k.at + k.n for c in self.layers for k in c.keys), default=1)


@dataclass
class Fla:
    archive: Archive
    w: float
    h: float
    fps: float
    back: tuple
    scenes: list
    symbols: dict                                       # {nom : (genre, timeline)}
    images: dict                                        # {nom : fichier dans l'archive}
    notes: Counter = field(default_factory=Counter)


# modes de fusion du logiciel → ceux du document neutre (modes.py)
MODES = {"multiply": "MULTIPLY", "screen": "SCREEN", "add": "ADD", "overlay": "OVERLAY", "darken": "DARKEN", "lighten": "LIGHTEN", "hardlight": "HARD_LIGHT", "difference": "DIFFERENCE", "subtract": "SUBTRACT"}


def mode(name, notes):
    """« layer » compose le calque d'un bloc avant de le poser : c'est déjà ce que fait une compo posée"""
    if name in (None, "", "normal", "layer"):
        return "NORMAL"
    if name not in MODES:
        notes["modes de fusion sans équivalent (inverser, alpha, effacer), laissés de côté"] += 1
    return MODES.get(name, "NORMAL")


def flat(items):
    """Un groupe n'est qu'un rangement : ses matrices sont déjà dans ce qu'il contient"""
    out = []
    for e in items:
        if e.tag == "DOMGroup":
            out += flat(inside(e, "members"))
        else:
            out.append(e)
    return out


def layer(e, notes):
    keys, end = [], 0
    for f in sorted((f for f in inside(e, "frames") if f.tag == "DOMFrame"), key=lambda f: whole(f, "index")):
        a, n = max(0, whole(f, "index")), max(1, whole(f, "duration", 1))
        if a < end or a + n > LAST:                     # deux clés sur la même image : la première reste
            continue
        end = a + n
        keys.append(Key(a, n, f, flat(inside(f, "elements"))))
        if f.get("soundName"):
            notes["sons, laissés de côté"] += 1
        if f.find("Actionscript") is not None:
            notes["scripts, laissés de côté"] += 1
    kind = e.get("layerType", "normal")
    al = [num(c, "alphaMultiplier", 1.0) for c in inside(e, "color") if c.tag == "Color"]
    return Layer(e.get("name") or "Calque", kind if kind in {"guide", "mask", "folder"} else "normal", whole(e, "parentLayerIndex", -1), yes(e, "visible", True), yes(e, "locked"), rgb(e.get("color")), keys,
                 max(0.0, min(1.0, al[0])) if al else 1.0, mode(e.get("blendMode"), notes))


def timeline(e, notes):
    return Timeline(e.get("name") or "Scène", [layer(c, notes) for c in inside(e, "layers") if c.tag == "DOMLayer"])


def read(path):
    """→ Fla"""
    z = Archive(path)
    root = z.xml("DOMDocument.xml")
    if root is None or root.tag != "DOMDocument":
        raise ValueError(NOTHING)
    notes = Counter()
    F = Fla(z, max(1.0, num(root, "width", 550.0)), max(1.0, num(root, "height", 400.0)), max(1.0, min(120.0, num(root, "frameRate", 24.0))), rgb(root.get("backgroundColor", "#FFFFFF")), [], {}, {}, notes)
    F.scenes = [timeline(t, notes) for t in inside(root, "timelines") if t.tag == "DOMTimeline"]
    for q in inside(root, "symbols"):
        s = z.xml("LIBRARY/" + q.get("href", "")) if q.tag == "Include" else None
        t = s.find("timeline/DOMTimeline") if s is not None else None
        if t is None:
            notes["symboles introuvables dans le fichier"] += q.tag == "Include"
            continue
        F.symbols[s.get("name") or os.path.splitext(q.get("href", ""))[0]] = s.get("symbolType", "movie clip"), timeline(t, notes)
    for q in inside(root, "media"):
        if q.tag == "DOMBitmapItem":
            F.images[q.get("name")] = "bin/" + q.get("bitmapDataHRef", "")
        elif q.tag == "DOMVideoItem":
            notes["vidéos incluses, laissées de côté"] += 1
    notes += Counter()                                  # oublie les zéros
    return F
