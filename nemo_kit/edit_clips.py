"""Le montage d'une compo : chaque calque est un plan, posé sur une piste. La piste n'est qu'une marque sur le calque ; ce qui se voit à l'image reste l'ordre des calques.
Motion et Edit sont donc deux vues de la même compo : ce qu'on change dans l'une se voit dans l'autre."""
from types import SimpleNamespace
import bpy
from . import comp_layer, comp_lu, dossier, dossiers_lus as D, empile, footage, mattes, precomp, sound
from .comp import pixels
from .fx_noeuds import image_node
from .reperes import T
from .temps_video import _clip_fps, source, whole

PISTE, PISTES, MONTAGE = "ak_piste", "ak_pistes", "ak_edit_montage"      # sur le calque : sa piste, à partir de 1 ; sur la compo : [pistes d'image, pistes de son] ; la compo est née dans Edit, sa durée suit ses plans
VERROUS = "ak_edit_verrous"                             # sur la compo : le nom des pistes verrouillées
PASSAGE, QUEUE = "ak_passage", "ak_queue"               # la transition qui ouvre un plan (edit_fondu.py) ; combien d'images ce plan déborde sous le suivant
FIXE = 4                                                # secondes que dure une image fixe posée dans un montage
APERCU = "ak_edit_apercu"                                 # posé le temps d'un survol : pas un plan
decoupe = []                                            # la commande du kit qui coupe un calque ou un dossier à la tête de lecture. Rempli par edit_faire
_lus, _longs = {}, {}


class Clip:
    """Un plan : le calque ou le dossier x, et k, l'objet qui porte sa durée"""
    __slots__ = ("x", "k", "nom", "genre", "a", "b", "s", "d", "piste", "rang", "son", "passage", "de", "teinte", "cache", "z")

    def libre(self):
        """La durée peut-elle s'allonger sans fin ?"""
        return self.genre not in {"MOVIE", "SOUND"}


class Montage:
    def __init__(self, scene, clips, nv, na):
        self.scene, self.clips, self.nv, self.na = scene.name, clips, nv, na
        self.ips = scene.render.fps / scene.render.fps_base
        self.debut = scene.frame_start
        self.duree = max((c.s + c.d for c in clips), default=0)
        self.pistes = ["v"] * nv + ["a"] * na

    def image(self, t):
        """L'image de la compo à cette seconde"""
        return self.debut + round(t * self.ips)

    def temps(self, f):
        return (f - self.debut) / self.ips

    def clip(self, cle):
        return next((c for c in self.clips if c.k and c.k.name == cle), None)

    def coupes(self, sauf=None):
        return [0.0] + [v for c in self.clips if c is not sauf for v in (c.s, c.s + c.d)]

    def piste(self, rang):
        """(numéro de la piste, est-ce du son ?) de cette rangée"""
        return (self.nv - rang, False) if rang < self.nv else (rang - self.nv + 1, True)

    def nom(self, rang):
        n, son = self.piste(rang)
        return nom_piste(son, n)


def nom_piste(son, n):
    return f"{'A' if son else 'V'}{n}"


def verrous(scene):
    """Les pistes que rien ne doit toucher : {« V1 », « A2 »}"""
    return set(scene.get(VERROUS) or ())


def verrouille(scene, nom):
    V = verrous(scene) ^ {nom}
    if V:
        scene[VERROUS] = sorted(V)
    else:
        scene.pop(VERROUS, None)


# ---------------------------------------------------------------- lire
def longueur(img):
    """Secondes que dure une image, une vidéo ou une suite, prise comme média"""
    if img.source == "FILE":
        return FIXE
    k = img.filepath, img.source
    if k not in _longs:
        if img.source == "SEQUENCE":
            try:
                N = footage.numbers(bpy.path.abspath(img.filepath, library=img.library))
            except OSError:
                N = []
            _longs[k] = (N[-1] - N[0] + 1 if N else 1) / 25
        else:
            _longs[k] = max(1, img.frame_duration) / (_clip_fps(img) or 25)
    return _longs[k]


def longueur_son(path):
    if path not in _longs:
        import aud
        try:
            s = aud.Sound(path)
            _longs[path] = s.length / s.specs[0]
        except Exception:
            _longs[path] = 1.0
    return max(.04, _longs[path])


def _genre(x, k):
    """(genre, d'où vient son image : une compo, une image ou un fichier de son)"""
    if isinstance(x, bpy.types.Collection):
        s = comp_lu.comp_of(k)
        return ("COMP", s) if s else ("FOLDER", None)
    if sound.pure(x):
        return "SOUND", x["ak_son"]
    n = image_node(source(x) or x)
    if n and n.image:
        return {"MOVIE": "MOVIE", "SEQUENCE": "MOVIE"}.get(n.image.source, "IMAGE"), n.image
    return x.type, None


def _clip(scene, x, ips):
    k = dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x
    e = k or x
    q = (D.span(x, scene) if k is None or not k.ak_duree and x is not k else None) or (T().span_of(k, scene) if k else (scene.frame_start, scene.frame_end))
    c = Clip()
    c.x, c.k, c.nom, c.z = x, k, x.name, 0             # z : ce que le plan avance à l'écran, le temps d'un geste, avant de bouger vraiment
    c.genre, c.de = _genre(x, k)
    c.a, c.b = q[0], q[1] - int(e.get(QUEUE, 0))
    c.s, c.d = (c.a - scene.frame_start) / ips, max(1, c.b - c.a + 1) / ips
    c.son, c.passage = c.genre == "SOUND", e.get(PASSAGE)
    c.piste, c.rang = max(1, int(e.get(PISTE, 1))), 0
    c.teinte = tuple(T().tint_of(k))[:3] if k else (.5, .5, .6)
    c.cache = not (x.ak_visible if k is x else not x.ak_hide)
    return c


def range_pistes(clips):
    """Donne à chaque plan sa piste d'affichage. clips : du dessous au dessus. Un plan se montre sur sa piste, ou plus haut s'il y en a un autre au même moment"""
    poses = {}
    for c in clips:
        bas = [p for q, p in poses.items() if q.son == c.son and q.a <= c.b and c.a <= q.b]
        if c.son:
            pris = set(bas)
            while c.piste in pris:
                c.piste += 1
        else:
            c.piste = max([c.piste, *(p + 1 for p in bas)])
        poses[c] = c.piste


def lis(scene):
    """Le montage de cette compo. Gardé tant que rien n'y bouge (voir sale)"""
    old = _lus.get(scene.name)
    if old:
        return old
    ips, L = scene.render.fps / scene.render.fps_base, []
    for n in reversed(D.tree(scene)):
        x = n[1]
        if n[0] == "OBJ" and (x.type == "CAMERA" or x.library):
            continue
        c = _clip(scene, x, ips)
        if c.k is None or APERCU not in c.k:
            L.append(c)
    range_pistes(L)
    q = scene.get(PISTES) or (2, 2)
    nv, na = (max([n, *(c.piste for c in L if c.son == s)]) for n, s in ((q[0], False), (q[1], True)))
    for c in L:
        c.rang = nv + c.piste - 1 if c.son else nv - c.piste
    m = _lus[scene.name] = Montage(scene, L, nv, na)
    return m


def sale(scene=None):
    """Cette compo a changé, ou toutes : à relire"""
    _lus.clear() if scene is None else _lus.pop(scene.name, None)


# ---------------------------------------------------------------- écrire
def porteur(scene, c):
    """L'objet qui porte la durée du plan ; un dossier d'avant en reçoit un"""
    if c.k is None:
        c.k = precomp.make(scene, c.x)
    return c.k


def borne(scene, c, a, b):
    """Donne ces bornes au plan, sans toucher à ce qu'il contient"""
    k = porteur(scene, c)
    T().give_span(k, scene)
    T().set_span(k, a, max(a, b))
    c.a, c.b = a, max(a, b)


def glisse(scene, c, a, piste):
    """Amène le plan à l'image a, avec ses clés, sur cette piste"""
    k = porteur(scene, c)
    if a != c.a:
        T().give_span(k, scene)
        T().move_span(k, a - c.a, True)
        c.a, c.b = a, c.b + a - c.a
    c.piste = k[PISTE] = piste


def accorde(scene):
    """Après un geste : l'ordre des calques suit les pistes, et la durée de la compo ses plans"""
    sale(scene)
    m = lis(scene)
    for c in m.clips:
        if c.k and c.k.get(PISTE) != c.piste:
            c.k[PISTE] = c.piste
    nodes = D.tree(scene)
    q = {c.x: (1, 0, 0) if c.son else (0, -c.piste, -c.a) for c in m.clips}
    ordre = sorted(nodes, key=lambda n: q.get(n[1], (0, -999, 0)))
    if [n[1] for n in ordre] != [n[1] for n in nodes]:
        D.commit(scene, ordre)
        precomp.settle(scene)
        mattes.settle(scene)
        empile.sync_stack(scene)
    scene[PISTES] = [m.nv, m.na]
    fin = max((c.b for c in m.clips), default=scene.frame_start + 10 * round(m.ips) - 1)
    if fin != scene.frame_end and (scene.get(MONTAGE) or fin > scene.frame_end):
        scene.frame_end = max(fin, scene.frame_start + 1)
    sound.settle(scene)
    T().refresh_visibility(scene)
    sale(scene)
    return lis(scene)


def ajuste(o, scene, w, h):
    """Un média d'une autre taille que la compo la remplit, sans se déformer"""
    W, H = pixels(scene)
    if w and h and (w, h) != (W, H):
        r = min(W / w, H / h)
        o.scale.x, o.scale.y = r, r


def pose(context, x, a, piste, chemin=None):
    """Pose ce média ou cette compo dans la compo ouverte, à l'image a, sur cette piste → l'objet qui porte sa durée. Lève RuntimeError quand ça ne se peut pas"""
    scene = context.scene
    if isinstance(x, bpy.types.Scene):
        k = comp_layer.place(context, x, frame=a)
        if k is None:
            raise RuntimeError(comp_lu.said_loop(x))
        ajuste(k, scene, *pixels(x))
    else:
        path = chemin or bpy.path.abspath(x.filepath, library=x.library)
        son = isinstance(x, bpy.types.Sound)
        f = scene.frame_current
        k = footage.add_sound(context, path) if son else footage.add_image(context, path, x.source == "SEQUENCE")
        if not son:
            ajuste(k, scene, *x.size)
        elif x.packed_file and not x.name.lower().endswith(tuple(footage.SND)):    # un son de la bibliothèque porte un vrai nom, pas celui de son fichier
            k.name = x.name
        if not son and x.source == "FILE":
            T().give_span(k, scene)
            T().set_span(k, a, a + round(FIXE * scene.render.fps / scene.render.fps_base) - 1)
        elif a != f:
            T().move_span(k, a - f, True)
    k[PISTE] = piste
    sale(scene)
    return k


def ote(context, scene, L):
    """Retire ces plans de leur compo"""
    for c in L:
        if isinstance(c.x, bpy.types.Collection):
            precomp.wipe(scene, c.x)
        else:
            bpy.data.objects.remove(c.x, do_unlink=True)
    sale(scene)


def scinde(context, scene, c, f):
    """Coupe le plan juste avant l'image f → le second morceau, ou None"""
    if not c.a < f <= c.b:
        return None
    k, was = porteur(scene, c), scene.frame_current
    T().pick(context, [k])
    scene.frame_current = f
    try:
        r = decoupe[0](SimpleNamespace(report=lambda *_a: None), context)
    finally:
        scene.frame_current = was
    if r != {"FINISHED"}:
        return None
    n = context.view_layer.objects.active
    for p in (PASSAGE, QUEUE):
        if p in n:
            del n[p]
    n[PISTE] = c.piste
    sale(scene)
    return lis(scene).clip(n.name)


def place_libre(m, son, piste, a, b, sauf=()):
    """Cette piste est-elle vide entre ces images ?"""
    return not any(c.son == son and c.piste == piste and c.a <= b and a <= c.b and c.k not in sauf for c in m.clips)


def fait_place(context, scene, son, piste, a, b, sauf, pousse=False):
    """Vide la piste entre a et b : ce qui est dessous est rogné, ou poussé vers la droite. sauf : les objets des plans qui arrivent"""
    L = [c for c in lis(scene).clips if c.son == son and c.piste == piste and c.k not in sauf]
    if pousse:
        for c in L:
            if c.a < a <= c.b:
                n = scinde(context, scene, c, a)
                if n:
                    glisse(scene, n, b + 1, piste)
            elif c.a >= a:
                glisse(scene, c, c.a + b + 1 - a, piste)
        sale(scene)
        return
    for c in L:
        if c.b < a or c.a > b:
            continue
        if c.a < a and c.b > b:
            n = scinde(context, scene, c, b + 1)
            c = lis(scene).clip(c.k.name)
            borne(scene, c, c.a, a - 1)
            if n is None:
                continue
        elif c.a < a:
            borne(scene, c, c.a, a - 1)
        elif c.b > b:
            borne(scene, c, b + 1, c.b)
        else:
            ote(context, scene, [c])
    sale(scene)


def media(scene, m, c):
    """(première, dernière) image où sa vidéo ou son son existe ; très loin quand rien ne l'arrête"""
    s = source(c.k) or c.k if c.genre in {"MOVIE", "SOUND"} else None
    if s is not None and "ak_start" in s and "ak_remap" not in s:
        z = round(s["ak_start"])
        n = whole(s) * m.ips * s.get("ak_stretch", 100) / 100 if "ak_n" in s else longueur_son(bpy.path.abspath(s["ak_son"])) * m.ips
        return z, z + max(1, round(n)) - 1
    return -10 ** 6, 10 ** 6


def limites(scene, m, c):
    """(première, dernière) image que ce plan peut montrer : là où sa vidéo commence et finit, et sans mordre sur ses voisins de piste"""
    V = [q for q in m.clips if q is not c and q.son == c.son and q.piste == c.piste]
    x, y = media(scene, m, c)
    a, b = max([scene.frame_start, x, *(q.b + 1 for q in V if q.b < c.a)]), min([10 ** 6, y, *(q.a - 1 for q in V if q.a > c.b)])
    return min(a, c.a), max(b, c.b)


def nouveau(modele, base="Edit"):
    """Un montage vide, à la taille et à la cadence de la compo donnée"""
    from .comp import like, setup
    from .edit_plan import nom_libre
    s = bpy.data.scenes.new(nom_libre(base, {x.name for x in bpy.data.scenes}))
    if modele is not None and modele.get("ak_compo"):
        like(s, modele)
        s.frame_end = s.frame_start + round(10 * s.render.fps / s.render.fps_base) - 1
    else:
        setup(s, 1920, 1080, 25, 10, (0, 0, 0), "2D")
    s.ak_timeline, s[MONTAGE] = True, 1
    return s
