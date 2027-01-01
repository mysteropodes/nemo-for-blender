"""Interface en français, en anglais ou en chinois, selon la langue de Blender. Le code est écrit en français ; ailleurs, les textes sont remplacés au
chargement des modules, d'après en.json ou zh.json. Les noms rangés dans les fichiers (nœuds, matières, réglages) restent les mêmes dans toutes les langues."""
import ast
import functools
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
ASIS = {"langue", "fract_noeuds", "fract_ensembles", "fract_figures", "fract_cercles", "fract_3d", "fract_bruit", "modele3d_copie", "fx_juste", "axes_noeuds", "axes_pose", "text_poids", "lettres_3d", "lettres_etirees", "curseur_frappe", "lettres_flou", "lettres_hasard", "paragraphes", "ecrire", "fx_cloneur", "cloneur_espace", "fx_parts", "machine", "pelure_pleine", "net", "gfx", "fx_geo", "fx_build", "fx_bend", "fx_path", "fx_comp", "fx_color", "fx_under", "fx_rope", "fx_more", "fx_rough", "fx_plus", "fx_edge", "fx_flou", "fx_flou_image", "fx_tons", "fx_lentille", "fx_dedans", "fx_papier", "fx_brule", "fx_noir", "fx_encre", "fx_encre_dessin", "fx_lecture", "fx_optique", "fx_verre", "fx_lumieres", "fx_matieres", "fx_plis", "fx_touches", "fx_poussiere", "fx_studio", "fx_feuille", "fx_passages", "fx_volutes", "fx_auras", "fx_pluie", "fx_pluie_eau", "fx_feu", "fx_feu_releve", "fx_cassette", "fx_motifs", "fx_palette", "fx_remue", "fx_trames", "fx_reseau", "fx_maille", "fx_pieces", "fx_audio", "fx_shift", "fx_noeuds", "fx_calques", "fx_grains", "fx_grains_choc", "fx_grains_dessin", "fx_grains_vol", "fx_reste", "fx_rope_suivi", "fx_alpha", "standalone", "fusion", "fusion_ordre", "fusion_tranches", "fusion_ecran", "fusion_vue", "fusion_suivi", "sans_kit", "lecteur", "lettres", "lettres_noeuds", "lettres_pieces", "boite", "boite_forme", "boite_coupe", "boite_pose", "souligne", "souligne_pose", "souligne_anim", "sous_texte", "net_nid", "brosse_texture", "text_vertical", "couleurs_vue", "film_2d", "lit_calculs", "lit_compo", "lit_effets", "lit_etages", "lit_flou_image", "lit_formes", "lit_instants", "lit_lettres", "lit_masques", "mattes_boite", "mattes_halos", "nombres", "mattes_lettres", "mattes_texte", "lit_matieres", "lit_perspective", "lit_pile", "lit_plume", "lit_surface", "lit_video", "place_3d", "tranches_3d", "moteur_2d", "refus_2d", "recettes_2d", "noeuds_2d", "apercu_envoi", "noeuds_ecran_2d"}      # que des noms de nœuds
TOP = {"text_noeuds": {"_source", "_tree", "inputs"}, "text_range": {"TEXT", "ANIM", "FIRST", "LAST", "_source", "_finish", "_pleines", "_animator", "_tree", "inputs", "facts", "follow", "build"}, "text_path": {"ROAD", "NAME", "source", "road", "naked", "pose", "tick", "bare", "feed", "first"}, "fx_forme": {"draw"}, "puppet": {"MOD"}, "tremble": {"NAME", "GROUP"}, "fx_turn": {"NAME"}, "fx_grains_vie": {"NAMES"}, "ancien_nom": {"MODIFS"}, "text_anim": {"GROUP"}}
# Gardés tels quels dans ces modules : le nom d'un nœud ou d'une matière rangé dans le projet ; un mot de Blender ou d'un format de fichier, pareil en français et en anglais mais pas en
# chinois (« Position », « Index »)
KEEP = {"ui": {"Matériau"}, "paint": {"Couleur", "Encre", "Matière"}, "espace": {"Encre en volume", "Matière", "Radius", "Resolution", "Subdivisions", "Volume guide"},
        "liste_calque": {"Encre"}, "puppet": {"Angle", "Matière"}, "rig": {"Matière"}, "rig_noeuds": {"Droite", "Gauche", "Index", "Matière", "Position", "Rotation"}, "mattes_image": {"Distance", "Géométrie", "Position"},
        "fx_lut": {"Image", "Interpolation"}, "fx_table": {"Interpolation"}, "export_rive_formes": {"Image", "Rectangle", "Solo"}, "export_rive_scene": {"Image", "Rectangle", "Solo"}, "export_rive_rml": {"Double", "Ellipse", "Image", "Rectangle", "Solo"},
        "film_rendu": {"Image"}, "plume_masque": {"Contour progressif", "Matière", "Matière 2", "Rayon"}, "traces2d": {"Nemo Kit · remplissage", "Remplissage"},
        "ai_images": {"Exclusion", "Image", "Normal", "Saturation"}, "import_ai": {"Normal"}, "comp": {"Standard"}, "fusion_ecran": {"Standard"}, "legeres_fils": {"Standard"}, "parcours_lecons_3d": {"Standard"}, "parcours_lieux": {"Place"},
        "apercu_fiche": {"Action", "Simulation"}, "export_rive_masques": {"Rectangle"}, "import_psd": {"Type"}, "pdf": {"Index", "Type"}, "keymap": {"Animation"}, "touches_after": {"Animation"},
        "touches_muettes": {"Animation"}, "tremble": {"Index"}, "scripts": {"Scripts"}, "track_points": {"Perspective"}}
PHOTO = {"brosses_images", "build2d", "import_svg", "project", "projet_filtres", "projet_range"}      # ici, « Image » est une photo ou un dessin, pas une image du temps : « Image (photo) » dans les dictionnaires
NEVER = {"calque", "ou", "avec", "en", "dans", "images", "Window"}        # clés de réglages, jeu de raccourcis de Blender : pas des mots affichés
LANGUES = {"fr": ("fr_FR", "Français"), "en": ("en_US", "English"), "zh": ("zh_HANS", "简体中文")}      # la langue de Blender, son nom dans le menu
LANGUE, EN = "fr", False                                # EN : tout ce qui n'est pas le français (nombres à point, aide en anglais)
_dicos, _back, _affiches = {}, {}, {}


def _path(l):
    return os.path.join(HERE, l + ".json")


def dico(l=None):
    """{"py": textes du code, "js": bouts de texte des scripts, "noms": nom affiché d'un réglage → nom français}. Ce qui n'est pas encore traduit ailleurs reste en anglais"""
    l = l or (LANGUE if EN else "en")
    if l not in _dicos:
        try:
            with open(_path(l), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        _dicos[l] = {k: {**(dico("en")[k] if l != "en" and d else {}), **d.get(k, {})} for k in ("py", "js", "noms")}
    return _dicos[l]


def back(l=None):
    """Du texte affiché au texte français"""
    l = l or (LANGUE if EN else "en")
    if l not in _back:
        _back[l] = dict(dico(l)["noms"])
        for k, v in dico(l)["py"].items():
            _back[l].setdefault(v, k)
    return _back[l]


def fr(t):
    """Le nom français d'un réglage : celui des nœuds et des matières, quelle que soit la langue affichée"""
    return back().get(t, t) if EN else t


@functools.cache
def _autres():
    """Les langues dont le dictionnaire est livré"""
    return [l for l in LANGUES if l != "fr" and os.path.isfile(_path(l))]


def affiche(f, l):
    """Ce texte français, dit dans la langue l"""
    if l not in _affiches:
        _affiches[l] = {**{k: n for n, k in dico(l)["noms"].items()}, **dico(l)["py"]}
    return _affiches[l].get(f, f)


@functools.lru_cache(4096)                              # demandé pour chaque réglage d'effet, à chaque expression
def ailleurs(t):
    """Les noms de la même chose dans les autres langues : une expression écrite dans un Blender anglais marche dans un Blender français ou chinois, et l'inverse"""
    L = _autres()
    f = fr(t)
    if f == t and t not in dico("en")["py"]:            # pas un mot de cette langue : un projet venu d'une autre
        f = next((back(l)[t] for l in L if t in back(l)), t)
    return tuple(n for n in dict.fromkeys((f, *(affiche(f, l) for l in L))) if n != t)


def anglais(t):
    """Le même texte en anglais, quand l'interface n'est ni en français ni en anglais : beaucoup connaissent After par ses noms anglais"""
    return "" if LANGUE in {"fr", "en"} else affiche(back().get(t, t), "en")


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


def entree(module, t):
    """Sous quel nom ce texte de ce module est rangé dans les dictionnaires"""
    return t + " (photo)" if t in {"Image", "Images"} and module in PHOTO else t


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
            t = machine.words(n.value if n.value in self.keep else self.d.get(entree(self.name, n.value)) or n.value)
            return n if t == n.value else ast.copy_location(ast.Constant(t), n)
        return n


class _Loader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        """Comme Python, garde le résultat à côté du fichier : traduire une fois suffit"""
        path = self.get_filename(fullname)
        src, name = self.get_data(path), fullname.rpartition(".")[2]
        key = hashlib.sha256(b"".join((f"{V} {LANGUE} {machine.MAC}".encode(), importlib.util.MAGIC_NUMBER, _stamp(), path.encode(), src))).digest()
        kept = os.path.join(HERE, "__pycache__", name + "." + LANGUE + ("" if machine.MAC else ".ctrl") + ".bin")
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
        h = hashlib.sha256()
        for p in (*map(_path, _autres()), os.path.join(HERE, "langue.py")):
            with open(p, "rb") as f:
                h.update(f.read())
        _mark = h.digest()
    return _mark


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, _path=None, _target=None):
        pack, _, last = name.rpartition(".")
        p = os.path.join(HERE, last + ".py")
        if pack != __package__ or last in ASIS or not os.path.isfile(p):
            return None
        return importlib.util.spec_from_file_location(name, p, loader=_Loader(name, p))


def wanted():
    """La langue du kit d'après celle de Blender : l'anglais quand il n'a pas la sienne"""
    import bpy
    l = bpy.app.translations.locale or "en"
    return "fr" if l.startswith("fr") else "zh" if l in {"zh_HANS", "zh_CN"} and "zh" in _autres() else "en"


def offertes():
    """[(langue de Blender, son nom)] : celles que le menu propose"""
    return [LANGUES[l] for l in ("fr", *_autres())]


def stale():
    """La langue de Blender a changé depuis le démarrage"""
    return wanted() != LANGUE


def install():
    global LANGUE, EN
    l = wanted()
    LANGUE = "fr" if l == "fr" else next((x for x in (l, "en") if dico(x)["py"]), "fr")
    EN = LANGUE != "fr"
    sys.meta_path[:] = [f for f in sys.meta_path if not (type(f).__name__ == "_Finder" and type(f).__module__ == __name__)]
    if EN or not machine.MAC:                           # hors du Mac, même en français : les textes disent Ctrl au lieu de Cmd
        sys.meta_path.insert(0, _Finder())
