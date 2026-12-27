"""Travailler à plusieurs : rendre sans danger ce qui arrive d'une autre machine. Un fichier .blend peut porter du code Python (textes lancés à l'ouverture, pilotes, styles Freestyle), des chemins qui feraient lire ou écrire ailleurs sur ce disque, et des liens vers d'autres fichiers.
Tout est vérifié avant l'ouverture (octets) puis avant de servir (contenu). L'exécution automatique de scripts de Blender n'est jamais allumée."""
import contextlib
import functools
import json
import os
import re
import struct
import traceback
import unicodedata
import bpy
from . import expr_sur, footage
from .rive_options import CLE

SORTES = ("objects", "scenes", "collections", "meshes", "curves", "grease_pencils", "armatures", "cameras", "lights", "speakers", "lattices", "materials", "worlds", "node_groups", "images", "sounds", "fonts", "texts", "actions", "shape_keys",
          "movieclips", "masks", "textures", "brushes", "palettes", "particles", "volumes", "cache_files", "metaballs", "hair_curves", "pointclouds", "linestyles", "annotations", "lightprobes", "paint_curves", "workspaces", "screens")
FICHIERS = (b"IM\0\0", b"SO\0\0", b"MC\0\0", b"VF\0\0", b"CF\0\0", b"VO\0\0")        # les blocs qui citent un fichier
RESEAU = re.compile(rb"\\[\\/]|/\\")                 # le début d'un chemin vers une autre machine
POLICES = (".ttf", ".otf", ".ttc", ".otc", ".pfb", ".woff", ".woff2")
SONS = {"ak_son", "ak_de"}                             # où le kit note le chemin d'un son
MEDIAS = frozenset(footage.IMG + footage.MOV + footage.SND + POLICES)
MATHS = set(dir(__import__("math"))) | {"min", "max", "pow", "round", "abs", "int", "float", "bool", "frame", "lerp", "clamp", "smoothstep", "True", "False", "noise"}


class Refuse(ValueError):
    pass


class TropGros(Refuse):
    pass


# ---------------------------------------------------------------- avant l'ouverture
def _blocs(b):
    """(sorte, début, fin) des blocs d'un fichier .blend non compressé"""
    if b[:7] != b"BLENDER":
        raise Refuse("ce n'est pas un fichier de Blender")
    if b[7:8] in b"-_":                                 # avant Blender 5 : pas le format qu'écrit le kit
        raise Refuse("fichier d'un autre Blender")
    i, n = int(b[7:9]), len(b)
    while i + 32 <= n:
        sorte, _sdna, _old, t, _nr = struct.unpack_from("<4siQqq", b, i)
        i += 32
        if t < 0 or i + t > n:
            raise Refuse("fichier abîmé")
        yield sorte, i, i + t
        i += t
        if sorte == b"ENDB":
            return
    raise Refuse("fichier abîmé")


def octets(b):
    """Vérifie un fichier reçu sans l'ouvrir. Un chemin vers une autre machine y est désarmé : sous Windows, le lire suffirait à y envoyer l'identité de la session. b : bytearray, corrigé sur place"""
    try:
        for sorte, i, j in _blocs(b):
            if sorte in {b"LI\0\0", b"ID\0\0"}:
                raise Refuse("ce fichier en lit d'autres")
            if sorte in FICHIERS:
                b[i:j] = RESEAU.sub(b"__", bytes(b[i:j]))
    except (struct.error, ValueError) as e:
        raise e if isinstance(e, Refuse) else Refuse("fichier abîmé") from e
    return b


def nom_sur(nom):
    """Un nom de fichier reçu, sans rien qui puisse sortir du dossier. Lève Refuse si ce n'est pas un média"""
    n = unicodedata.normalize("NFC", str(nom))[-120:].replace("\\", "/").rpartition("/")[2]
    n = re.sub(r'[\x00-\x1f<>:"|?*%]', "_", "".join(c if c.isprintable() else "_" for c in n)).strip(". ")
    base, ext = os.path.splitext(n)
    if not base or ext.lower() not in MEDIAS:
        raise Refuse("sorte de fichier refusée")
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", base.partition(".")[0]):
        base = "_" + base
    return base + ext


# ---------------------------------------------------------------- avant de servir
def _pilotes(x):
    """Un pilote dont l'expression n'est pas un simple calcul est remplacé par zéro"""
    ad, n = getattr(x, "animation_data", None), 0
    if isinstance(x, bpy.types.Action):                 # un pilote caché dans une action : Blender n'en écrit jamais
        for la in x.layers:
            for st in la.strips:
                for g in st.channelbags:
                    for f in [f for f in g.fcurves if f.driver is not None]:
                        g.fcurves.remove(f)
                        n += 1
    for d in ad.drivers if ad is not None else ():
        q = d.driver
        if q.use_self:
            q.use_self = False
        if q.type != "SCRIPTED":
            continue
        got = expr_sur._prep(q.expression) if len(q.expression) < 5000 else False
        permis = MATHS | {v.name for v in q.variables}
        if not got or not got[1] <= permis:
            q.expression, n = "0", n + 1
    return n


@functools.cache
def _menent():
    """Les sortes de données de Blender où se trouve un chemin de fichier, à n'importe quelle profondeur. Lu dans Blender lui-même : une sorte nouvelle n'est pas oubliée"""
    T = {k: t for k in dir(bpy.types) if isinstance(t := getattr(bpy.types, k), type) and issubclass(t, bpy.types.bpy_struct) and hasattr(t, "bl_rna")}
    sous, vers, bons = {}, {}, set()
    for t in T.values():
        b = t.bl_rna
        while b is not None:                            # un réglage annoncé « modificateur » peut être n'importe lequel d'entre eux
            sous.setdefault(b.identifier, set()).add(t.bl_rna.identifier)
            b = b.base
    for t in T.values():
        P = t.bl_rna.properties
        vers[t.bl_rna.identifier] = {p.fixed_type.identifier for p in P if p.type in {"POINTER", "COLLECTION"} and p.identifier != "rna_type" and not _bloc(p)}
        if any(p.type == "STRING" and p.subtype in {"FILE_PATH", "DIR_PATH"} for p in P):
            bons.add(t.bl_rna.identifier)
    while True:
        plus = {k for k, L in vers.items() if k not in bons and any(sous.get(x, {x}) & bons for x in L)}
        if not plus:
            return frozenset(k for k, L in sous.items() if L & bons)
        bons |= plus


def _bloc(p):
    """Un bloc de Blender se nettoie pour lui-même. Un arbre de nœuds rangé dans un autre bloc aussi (nettoie)"""
    b = p.fixed_type
    while b.base is not None:
        b = b.base
    return b.identifier == "ID"


def _chemins(x, medias, vus=None):
    """Aucun réglage ne garde un chemin hors du dossier des médias du partage"""
    vus = set() if vus is None else vus
    if (x.as_pointer(), x.bl_rna.identifier) in vus:
        return
    vus.add((x.as_pointer(), x.bl_rna.identifier))
    for p in x.bl_rna.properties:
        if p.type == "STRING" and p.subtype in {"FILE_PATH", "DIR_PATH"} and not p.is_readonly and p.identifier != "filepath_raw":
            v = getattr(x, p.identifier)
            if v and not medias.permis(v):
                vide = "//" if p.subtype == "DIR_PATH" or p.identifier == "filepath" and isinstance(x, bpy.types.RenderSettings) else ""
                if v != vide:
                    setattr(x, p.identifier, vide)
        elif p.type in {"POINTER", "COLLECTION"} and p.identifier != "rna_type" and p.fixed_type.identifier in _menent() and not _bloc(p):
            q = getattr(x, p.identifier)
            for k in (q if p.type == "COLLECTION" else (q,)):
                if k is not None:
                    _chemins(k, medias, vus)
    if isinstance(x, bpy.types.PointCache):
        _bouts(x, "name")


def _bouts(x, *noms):
    """Ces réglages finissent dans un nom de fichier écrit plus tard : aucun ne fait changer de dossier"""
    for k in noms:
        v = getattr(x, k)
        if re.search(r"[\\:]|^/|\.\.", v):
            setattr(x, k, re.sub(r"[\\/:]|\.\.+", "_", v))


def _notes(x, medias):
    """Les chemins que le kit écrit lui-même sur un calque ou une piste"""
    for k in [k for k in x.keys() if k.startswith("ak_")]:
        if isinstance(x[k], bytes) or k in SONS and not isinstance(x[k], str):       # le kit n'en écrit jamais
            del x[k]
        elif k in SONS and x[k] and not medias.permis(x[k]):
            x[k] = os.path.join(medias.dossier, "absent" + os.path.splitext(x[k])[1])
        elif k.startswith("ak_fx") and k.endswith("_fichier") and isinstance(x[k], str):       # d'où venait une table de couleurs, déjà rangée dans le projet
            x[k] = re.split(r"[/\\]", x[k])[-1]


def _coeur(x, medias):
    n = _pilotes(x)
    if isinstance(x, bpy.types.Image) and x.packed_file and not medias.permis(x.filepath):
        x.filepath_raw = "//" + os.path.basename(x.filepath.replace("\\", "/"))
    for q in x.packed_files if isinstance(x, bpy.types.Image) else ():
        q.filepath = "//" + re.split(r"[/\\]", q.filepath)[-1]       # là où il se rangerait en sortant du projet
    if CLE in x:
        _rive(x, medias)
    if isinstance(x, bpy.types.Text):
        x.use_module, x.filepath = False, ""
    if not isinstance(x, bpy.types.VectorFont) and not (isinstance(x, bpy.types.Image) and x.packed_file):       # rangée dans le projet, son chemin n'est qu'un souvenir ; celui d'une police ne s'écrit pas, octets() l'a déjà désarmé
        _chemins(x, medias)
    if isinstance(x, bpy.types.Scene):
        for v in x.render.views:
            _bouts(v, "file_suffix", "camera_suffix")
        for vl in x.view_layers:
            f = vl.freestyle_settings
            f.mode = "EDITOR"
            for m in f.modules:
                m.use, m.script = False, None
    if isinstance(x, bpy.types.NodeTree):
        for q in x.nodes:
            if q.bl_idname == "ShaderNodeScript":
                q.mode, q.filepath, q.script = "INTERNAL", "", None
            if q.bl_idname == "CompositorNodeOutputFile":
                _bouts(q, "file_name")
                for i in q.file_output_items:
                    _bouts(i, "name")
            if q.bl_idname.startswith("GeometryNodeImport"):       # un chemin écrit ailleurs et amené par un fil : ce nœud lit dès que le calque s'affiche
                for i in q.inputs:
                    while i.is_linked:
                        x.links.remove(i.links[0])
    _notes(x, medias)
    return n


def _rive(x, medias):
    """La fiche d'un calque Rive : son numéro nomme un dossier, son fichier serait lu"""
    try:
        d = json.loads(x[CLE])
        juste = isinstance(d["src"], str) and re.fullmatch(r"[0-9a-f]{10}", d["id"])
    except (TypeError, ValueError, KeyError, RecursionError):
        juste = False
    if not juste:
        del x[CLE]
    elif d["src"] and not medias.permis(d["src"]):
        x[CLE] = json.dumps({**d, "src": ""}, ensure_ascii=False)


def _polices(L, medias):
    """Une police reçue ne se lit que dans le dossier du partage, ou là d'où elle va venir ; sinon celle de Blender prend sa place"""
    for x in [x for x in L if isinstance(x, bpy.types.VectorFont) and not x.packed_file and x.filepath not in {"", "<builtin>"}]:
        if os.path.splitext(x.filepath)[1].lower() not in POLICES or not medias.permis(x.filepath) and not medias.attendue(x.filepath):
            x.user_remap(bpy.data.fonts.load("<builtin>", check_existing=True))
            L.remove(x)
            bpy.data.fonts.remove(x)


@contextlib.contextmanager
def muet(ouvre=False):
    """Pendant qu'on lit un fichier reçu, personne n'est prévenu. ouvre : c'est un projet entier, celui d'ici se ferme. Rend de quoi prévenir, après, ceux qui attendaient cette ouverture"""
    H = bpy.app.handlers
    tenus = {k: [f for f in v if not ouvre or hasattr(f, "_bpy_persistent")] for k in dir(H) if isinstance(v := getattr(H, k), list)}

    def appelle(k, chemin):
        for f in tenus[k]:
            try:
                f(chemin) if getattr(getattr(f, "__code__", None), "co_argcount", 2) == 1 else f(chemin, None)       # comme le fait Blender
            except Exception:                           # celui d'un autre greffon, peut-être : les suivants doivent passer
                traceback.print_exc()

    def reprend(chemin):
        appelle("load_post", chemin)
    if ouvre:
        appelle("load_pre", bpy.data.filepath)
    for k in tenus:
        getattr(H, k).clear()
    try:
        yield reprend
    finally:
        for k, v in tenus.items():
            getattr(H, k)[:] = v


def nettoie(L, medias):
    """Désarme ces blocs de Blender, et ce qu'ils contiennent → nombre de pilotes refusés"""
    n = 0
    _polices(L, medias)
    for x in L:
        if x.library is None:
            n += _coeur(x, medias)
            for q in (getattr(x, "node_tree", None), getattr(x, "compositing_node_group", None)):
                if q is not None and q.is_embedded_data:
                    n += _coeur(q, medias)
            for st in x.sequence_editor.strips_all if isinstance(x, bpy.types.Scene) and x.sequence_editor else ():
                for q in getattr(st, "elements", ()):
                    q.filename = os.path.basename(q.filename.replace("\\", "/"))
                _notes(st, medias)
    return n


def ouvre(chemin, avant):
    """Ouvre un projet reçu. avant() le désarme dès qu'il est en mémoire : Blender prévient avant le premier calcul, celui qui lirait les fichiers dont un nœud ou un modificateur parle. À appeler sous muet(True)"""
    fini = []

    def _charge(*_a):
        try:
            avant()
            fini.append(None)
        except Exception as e:                          # à moitié désarmé, il ne se calcule pas
            fini.append(e)
            bpy.data.batch_remove([*bpy.data.objects, *bpy.data.node_groups])
    H = bpy.app.handlers.load_post
    H.append(bpy.app.handlers.persistent(_charge))
    try:
        bpy.ops.wm.open_mainfile(filepath=chemin, load_ui=False, use_scripts=False)
    finally:
        H.clear()
    if fini != [None]:
        raise Refuse("le projet reçu n'a pas pu être vérifié") from (fini or [None])[0]


def tout():
    """Tous les blocs du projet ouvert"""
    return [x for k in SORTES if hasattr(bpy.data, k) for x in getattr(bpy.data, k)]
