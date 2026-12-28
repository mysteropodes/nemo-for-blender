"""Les objets d'une scène 3D dans la timeline de la compo qui la montre : sous le calque de la scène, chacun a sa ligne, ses propriétés et ses clés.
Rien n'est copié : la ligne règle l'objet lui-même, dans sa scène. Ceux qu'un parent porte sont rangés sous lui, et un dossier de la scène reste un dossier."""
import bpy
from . import decor_duree_lue as lue, decor_marques, fx_pile
from .decor_marques import MARQUE, PROF, ailleurs, du
from .reperes import OPA, ROT, T, fr

OUVERT, DEPLIES = "ak_decor_ouvert", "ak_decor_deplies"  # sur le calque : montre-t-il ses objets ; ceux dont les enfants se voient, et les dossiers ouverts
LIGNE = "\x00D3"                                        # une ligne de la timeline sans propriété, comme celles des os
OBJ, COL = LIGNE + "O", LIGNE + "C"                    # suivi de « + » s'il y a quelque chose à déplier dessous
SIENNES = {"LIGHT": ("data.energy", "Intensité"), "CAMERA": ("data.lens", "Focale")}
NOMS = dict(SIENNES.values())
TETE = "data."                                          # ces propriétés-là sont dans la donnée de l'objet, et leurs clés aussi


# ---------------------------------------------------------------- la scène, rangée
def scene3d(c):
    """La scène 3D que montre cette compo, ou None"""
    s = c.get(MARQUE)
    return s if isinstance(s, bpy.types.Scene) else None


def _ranges(c, s):
    """(objets sans parent, par dossier ; enfants de chacun)"""
    ici, L = set(c.objects), [o for o in s.objects if o is not None]
    L = [o for o in L if o not in ici]
    decor_marques._loin.clear()
    decor_marques._loin.update(o.session_uid for o in L)
    la, enfants = set(L), {}
    for o in L:
        enfants.setdefault(o.parent if o.parent in la else None, []).append(o)
    return set(enfants.pop(None, ())), enfants


def _cle(x):
    return ("C:" if isinstance(x, bpy.types.Collection) else "O:") + x.name


def deplies(k):
    return set(k.get(DEPLIES, "").split("\n")) - {""}


def deplie(k, x, oui):
    """Montre ou cache ce qui est rangé sous cet objet, ou dans ce dossier"""
    q = deplies(k)
    q = q | {_cle(x)} if oui else q - {_cle(x)}
    k[DEPLIES] = "\n".join(sorted(q))


def lignes(c, cherche=""):
    """[(objet ou dossier, sa ligne, retrait)] sous le calque de la scène 3D. cherche : le mot tapé en haut de la liste"""
    k, s = du(c), scene3d(c)
    if k is None or s is None:
        decor_marques._loin.clear()
        return []
    seuls, enfants = _ranges(c, s)
    ouverts, vus, dit = deplies(k), set(), lambda x: not cherche or cherche in x.name.lower()

    def objet(o, d, su):
        """su : un nom au-dessus porte le mot cherché"""
        su, L = su or dit(o), enfants.get(o, ())
        dessous = [q for e in L for q in objet(e, d + 1, su and bool(cherche))]
        if not su and not dessous:
            return []
        montre = _cle(o) in ouverts or bool(cherche) and not dit(o)
        return [(o, OBJ + "+" * bool(L), d)] + (dessous if montre else [])

    def dossier(l, d, titre):
        """Les objets d'abord, puis les dossiers rangés dedans"""
        out = []
        for o in l.collection.objects:
            if o in seuls and o not in vus:
                vus.add(o)
                out += objet(o, d + titre, False)
        for q in l.children:
            out += dossier(q, d + titre, True) if not q.exclude else []
        if not titre:
            return out
        ouvert = _cle(l.collection) in ouverts or bool(cherche)
        return [(l.collection, COL + "+", d)] + (out if ouvert else []) if out else []
    haut = s.view_layers[0].layer_collection
    if len(haut.children) == 1 and not haut.children[0].children and not haut.children[0].exclude:      # un seul dossier : son titre n'apprendrait rien
        return dossier(haut, 0, False) + dossier(haut.children[0], 0, False)
    return dossier(haut, 0, False)


def ouvert(c):
    k = du(c)
    return k is not None and bool(k.get(OUVERT))


def ouvre(k, oui=None):
    k[OUVERT] = int(not k.get(OUVERT) if oui is None else oui)


def trouve(c, nom):
    """Le calque de ce nom, ou l'objet de la scène 3D"""
    o = c.objects.get(nom)
    if o is None and MARQUE in c:
        o = bpy.data.objects.get(nom)
        return o if o is not None and ailleurs(o) else None
    return o


# ---------------------------------------------------------------- choisir
def _couche(c):
    return scene3d(c).view_layers[0]


def pris(c):
    """Les objets 3D choisis. Un calque choisi passe avant eux : on ne règle qu'une chose à la fois"""
    if MARQUE not in c or not ouvert(c) or scene3d(c) is None or T().picked_layers(bpy.context):
        return []
    return [o for o in _couche(c).objects.selected if ailleurs(o)]


def choisis(context):
    """Ce que visent les raccourcis de la timeline : les calques choisis, sinon les objets 3D choisis"""
    return T().picked_layers(context) or pris(context.scene)


def vises(context):
    """Ce que visent les effets : les calques choisis, sinon les objets 3D choisis"""
    return list(context.selected_objects) or pris(context.scene)


def vise(context):
    """Celui dont on montre les réglages : le dernier objet 3D choisi, sinon le calque actif"""
    L = pris(context.scene)
    return L[-1] if L else context.object


def choisir(c, L, plus=False):
    """Choisit ces objets dans leur scène : ils le sont encore quand on l'ouvre"""
    v = _couche(c)
    for o in list(v.objects.selected) if not plus else ():
        if o not in L:
            o.select_set(False, view_layer=v)
    for o in L:
        o.select_set(True, view_layer=v)
    if L:
        v.objects.active = L[-1]


def lache(c):
    """Plus aucun objet 3D choisi : sinon, le calque lâché ensuite ferait réapparaître un choix oublié"""
    if MARQUE in c and scene3d(c) is not None:
        choisir(c, [])


def montres(c):
    """Les objets dont une propriété se voit dans la timeline : les seuls dont une clé peut y être choisie"""
    return [o for o, p, _d in lignes(c) if p.startswith(OBJ) and T().shown(o)] if ouvert(c) else []


def porteurs(context):
    """Tout ce qui a des clés dans la timeline : les calques, et les objets 3D dépliés"""
    return [*T().layers(context), *montres(context.scene)]


# ---------------------------------------------------------------- ses propriétés
def proprietes(o):
    """Ce que montre le triangle d'un objet 3D"""
    tour, la = T().rotation_of(o), SIENNES.get(o.type)
    return ["location", tour] + ([la[0]] if la and hasattr(o.data, la[0][5:]) else [] if la else ["scale"]) + ([OPA] if OPA[2:-2] in o else []) + fx_pile.paths(o)


def animees(o):
    """Ce qui bouge dans cet objet, dans l'ordre de la timeline"""
    P = {f.data_path for f in T().curves_of(o)} | {TETE + f.data_path for f in T().curves_of(o.data) if TETE + f.data_path in NOMS}
    return [p for p in proprietes(o) if p in P] + sorted(p for p in P if p not in proprietes(o) and T().value_cells(o, p))


def porte(o, p):
    """(le bloc où vit cette propriété, son chemin là-bas)"""
    return (o.data, p[len(TETE):]) if p.startswith(TETE) and ailleurs(o) else (o, p)


def vues(o):
    """Les courbes des propriétés que la timeline montre. Les autres, qu'on ne voit pas, ne doivent jamais bouger ni s'effacer"""
    return [f for p in T().shown(o) for f in T().curves_for(o, p)]


def oublie(o):
    """Aucune de ses clés n'est choisie : Blender choisit toutes celles qu'il pose, et les tirer les emporterait ensemble"""
    for b in (o, o.data):
        for f in T().curves_of(b) if b is not None else ():
            for q in f.keyframe_points:
                q.select_control_point = q.select_left_handle = q.select_right_handle = False


def montre(o, P):
    oublie(o)
    T().show(o, P)


def jusqua(c, o):
    """Déplie ce qui range cet objet, pour que sa ligne se voie : ses parents, puis leur dossier et ceux qui le contiennent"""
    k = du(c)
    while o.parent is not None and ailleurs(o.parent):
        o = o.parent
        deplie(k, o, True)

    def dedans(q):
        """Ce dossier, ou l'un des siens, range-t-il l'objet ?"""
        oui = any([dedans(e) for e in q.children]) or o.name in q.objects
        if oui:
            deplie(k, q, True)
        return oui
    for q in scene3d(c).collection.children:
        dedans(q)


def revele(c):
    """Montre ce qui est animé dans la scène 3D, et rien d'autre → le nombre d'objets"""
    k, s, n = du(c), scene3d(c), 0
    ouvre(k, True)
    lignes(c)
    for o in [o for o in s.objects if o is not None and ailleurs(o)]:
        P = animees(o)
        montre(o, P)
        n += bool(P)
        if P:
            jusqua(c, o)
    return n


def pas(c):
    """De combien une position change par point de souris : à peu près ce qu'on voit bouger à la profondeur des calques"""
    k = du(c)
    p = k.get(PROF, 10.0) if k else 10.0
    return max(1e-4, float(f"{p / 1500:.0e}"))


def mesure(p, v):
    """Une valeur d'un objet 3D, en toutes lettres"""
    return T().value_text(p, v) if p in {"scale", ROT} else fr(v, 2 if abs(v) < 1000 else 0)


# ---------------------------------------------------------------- l'œil
def eteint(x):
    """L'œil fermé. Hors de sa barre, un objet ne se voit pas, mais son œil reste ouvert"""
    return lue.cache(x) if isinstance(x, bpy.types.Object) and lue.liens(x) else x.hide_render or x.hide_viewport


def oeil(c, x):
    """Montre ou cache un objet et ce qu'il porte, ou un dossier, au rendu comme dans la vue"""
    non = not eteint(x)
    L = [x] if isinstance(x, bpy.types.Collection) or x.type != "EMPTY" else [x, *x.children_recursive]
    for q in L:
        if isinstance(q, bpy.types.Object) and lue.liens(q):
            lue.cache(q, non)
        else:
            q.hide_render = q.hide_viewport = non

