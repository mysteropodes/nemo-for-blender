"""Interface en français ou en anglais, selon la langue de Blender. Le code est écrit en français ; en anglais, les textes sont remplacés au chargement
des modules, d'après en.json. Les noms rangés dans les fichiers (nœuds, matières, réglages) restent les mêmes dans les deux langues."""
import ast
import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import marshal
import os
import re
import sys

try:
    from . import machine
except ImportError:                                     # lu par langues/anglais.py, hors de Blender
    import machine

HERE = os.path.dirname(os.path.abspath(__file__))
V = "1"
ASIS = {"langue", "machine", "pelure_pleine", "net", "gfx", "fx_geo", "fx_build", "fx_bend", "fx_path", "fx_comp", "fx_color", "fx_under", "fx_rope", "fx_more", "fx_rough", "fx_plus", "fx_edge", "fx_tons", "fx_lentille", "fx_dedans", "fx_papier", "fx_reseau", "fx_maille", "fx_pieces", "fx_audio", "fx_shift", "fx_noeuds", "fx_calques", "fx_grains", "fx_grains_choc", "fx_grains_dessin", "fx_grains_vol", "fx_reste", "fx_rope_suivi", "fx_alpha", "standalone", "fusion", "fusion_ordre", "fusion_tranches", "fusion_ecran", "fusion_vue", "fusion_suivi", "sans_kit", "lecteur", "lettres", "lettres_noeuds", "lettres_pieces", "boite", "boite_forme", "boite_coupe", "boite_pose", "net_nid", "brosse_texture", "text_vertical"}      # que des noms de nœuds
TOP = {"text_noeuds": {"_source", "_tree", "inputs"}, "text_range": {"TEXT", "ANIM", "FIRST", "LAST", "_source", "_finish", "_animator", "_tree", "inputs", "facts", "follow", "build"}, "text_path": {"ROAD", "NAME", "source", "road", "naked", "pose", "tick", "bare", "feed", "first"}, "fx_forme": {"draw"}, "puppet": {"MOD"}, "tremble": {"NAME", "GROUP"}, "fx_turn": {"NAME"}, "fx_grains_vie": {"NAMES"}, "ancien_nom": {"MODIFS"}, "text_anim": {"GROUP"}}
KEEP = {"ui": {"Matériau"}, "brosses_images": {"Image"}, "paint": {"Matière", "Encre", "Couleur"}, "espace": {"Matière", "Encre en volume", "Volume guide"}, "liste_calque": {"Encre"}, "puppet": {"Matière"}, "rig": {"Matière"}, "rig_noeuds": {"Matière"}, "mattes_image": {"Géométrie"}, "fx_lut": {"Image"}, "export_rive_formes": {"Image"}, "export_rive_scene": {"Image"}, "export_rive_rml": {"Image"}, "film_rendu": {"Image"}, "plume_masque": {"Matière", "Matière 2", "Contour progressif", "Rayon"}, "traces2d": {"Remplissage", "Nemo Kit · remplissage"},
        "import_svg": {"Image"}, "ai_images": {"Image"}, "build2d": {"Image"}, "project": {"Images"}, "projet_filtres": {"Images"}, "projet_range": {"Images"}}      # ici, une photo ou un dessin : « Image » en anglais aussi, pas « Frame »
NEVER = {"calque", "ou", "avec", "en", "dans", "images"}                  # clés de réglages, pas des mots affichés
EN, _dico, _back = False, None, None


def dico():
    """{"py": textes du code, "js": bouts de texte des scripts}"""
    global _dico
    if _dico is None:
        try:
            with open(os.path.join(HERE, "en.json"), encoding="utf-8") as f:
                _dico = json.load(f)
        except (OSError, ValueError):
            _dico = {"py": {}, "js": {}}
    return _dico


def back():
    global _back
    if _back is None:
        _back = dict(dico().get("noms", {}))
        for k, v in dico()["py"].items():
            _back.setdefault(v, k)
    return _back


def fr(t):
    """Le nom français d'un réglage : celui des nœuds et des matières, quelle que soit la langue affichée"""
    return back().get(t, t) if EN else t


def other(t):
    """Le même nom dans l'autre langue : une expression écrite en français marche dans un Blender anglais, et l'inverse"""
    return back().get(t, t) if EN else dico()["py"].get(t, t)


def js(t):
    if EN:
        for a, b in dico()["js"].items():
            t = t.replace(a, b)
    return t


def pattern(n):
    """« Calque {} sur {} » : un texte à trous, avec ses trous à part"""
    out, holes = [], []
    for v in n.values:
        if isinstance(v, ast.Constant):
            out.append(v.value.replace("{", "{{").replace("}", "}}"))
        else:
            out.append("{%d}" % len(holes))
            holes.append(v)
    return "".join(out), holes


class Translate(ast.NodeTransformer):
    def __init__(self, name, words):
        self.d, self.name = words, name
        self.keep, self.top = NEVER | KEEP.get(name, set()), TOP.get(name, set())

    def visit_Module(self, n):
        for i, x in enumerate(n.body):
            names = {x.name} if hasattr(x, "name") else {e.id for t in getattr(x, "targets", ()) for e in ast.walk(t) if isinstance(e, ast.Name)}
            if not names & self.top:
                n.body[i] = self.visit(x)
        return n

    def visit_Assign(self, n):
        if self.name != "menus" and isinstance(n.value, ast.Constant) and all(isinstance(t, ast.Attribute) and t.attr in {"name", "label"} for t in n.targets):
            n.targets = [self.visit(t) for t in n.targets]          # la valeur est le nom d'un nœud ; un bouton peut être à gauche
            return n
        return self.generic_visit(n)

    def visit_Call(self, n):
        f = n.func
        if isinstance(f, ast.Attribute) and (f.attr == "new_socket" or f.attr == "get" and isinstance(f.value, ast.Attribute) and f.value.attr == "nodes"):      # le nom d'une prise ou d'un nœud
            f.value = self.visit(f.value)
            return n
        return self.generic_visit(n)

    def visit_Subscript(self, n):
        if isinstance(n.value, ast.Attribute) and n.value.attr in {"nodes", "inputs", "outputs"}:      # les prises des nœuds ne sont jamais traduites
            n.value = self.visit(n.value)
            return n
        return self.generic_visit(n)

    def visit_JoinedStr(self, n):
        t, holes = pattern(n)
        holes = [ast.copy_location(ast.FormattedValue(self.visit(v.value), v.conversion, v.format_spec), v) for v in holes]
        vals = []
        for part in re.split(r"(?<!\{)(\{\d+\})(?!\})", self.d.get(t) or t):
            if re.fullmatch(r"\{\d+\}", part):
                vals.append(holes[int(part[1:-1])])
            elif part:
                vals.append(ast.copy_location(ast.Constant(machine.words(part.replace("{{", "{").replace("}}", "}"))), n))
        return ast.copy_location(ast.JoinedStr(vals), n)

    def visit_Constant(self, n):
        if isinstance(n.value, str):
            t = machine.words(n.value if n.value in self.keep else self.d.get(n.value) or n.value)
            return n if t == n.value else ast.copy_location(ast.Constant(t), n)
        return n


class _Loader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        """Comme Python, garde le résultat à côté du fichier : traduire une fois suffit"""
        path = self.get_filename(fullname)
        src, name = self.get_data(path), fullname.rpartition(".")[2]
        key = hashlib.sha256(b"".join((f"{V} {EN} {machine.MAC}".encode(), importlib.util.MAGIC_NUMBER, _stamp(), path.encode(), src))).digest()
        kept = os.path.join(HERE, "__pycache__", name + (".en" if EN else ".fr") + ("" if machine.MAC else ".ctrl") + ".bin")
        try:
            with open(kept, "rb") as f:
                if f.read(32) == key:
                    return marshal.loads(f.read())
        except (OSError, ValueError, EOFError, TypeError):
            pass
        code = compile(Translate(name, dico()["py"] if EN else {}).visit(ast.parse(src)), path, "exec", dont_inherit=True)
        try:
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            tmp = f"{kept}.{os.getpid()}"
            with open(tmp, "wb") as f:
                f.write(key + marshal.dumps(code))
            os.replace(tmp, kept)
        except OSError:
            pass
        return code


_mark = None


def _stamp():
    global _mark
    if _mark is None:
        with open(os.path.join(HERE, "en.json"), "rb") as f, open(os.path.join(HERE, "langue.py"), "rb") as g:
            _mark = hashlib.sha256(f.read() + g.read()).digest()
    return _mark


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, _path=None, _target=None):
        pack, _, last = name.rpartition(".")
        p = os.path.join(HERE, last + ".py")
        if pack != __package__ or last in ASIS or not os.path.isfile(p):
            return None
        return importlib.util.spec_from_file_location(name, p, loader=_Loader(name, p))


def wanted():
    """Anglais dès que Blender n'est pas en français"""
    import bpy
    return not (bpy.app.translations.locale or "en").startswith("fr")


def stale():
    """La langue de Blender a changé depuis le démarrage"""
    return wanted() != EN


def install():
    global EN
    EN = wanted() and bool(dico()["py"])
    sys.meta_path[:] = [f for f in sys.meta_path if not (type(f).__name__ == "_Finder" and type(f).__module__ == __name__)]
    if EN or not machine.MAC:                           # hors du Mac, même en français : les textes disent Ctrl au lieu de Cmd
        sys.meta_path.insert(0, _Finder())
