"""Les brosses du dessin : celle qu'on tient, les modèles du kit et ceux qu'on garde. Le calcul du trait est dans brosse_trait.py, le panneau dans brosses_ui.py.
La brosse suit la personne et non le projet : elle vit dans la fenêtre et se retrouve au lancement suivant."""
import random
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import brosse_trait as bt
from . import brosse_texture, bucket, couleurs_dessin, fichiers, langue, paint, trait_rempli, traits_pose

FILE = "brosses.json"
PLAIN = "Pinceau simple"                                # aucune brosse du kit : le trait de Blender tel quel
KEYS = tuple(bt.REGLAGES)


def _word(n):
    """Le nom d'un modèle, écrit quand Blender était dans une autre langue"""
    return next((x for x in (n, *langue.ailleurs(n)) if x in bt.MODELES or x == PLAIN), n)


def _sane(d):
    if d["aspect"] not in {"VIGN", "LISTE"}:
        d["aspect"] = "LISTE"
    d["jeux"] = [k for k in d["jeux"] if isinstance(k, str)]
    for k in ("fav", "rec"):
        d[k] = [_word(n) for n in d[k] if isinstance(n, str)]
    d["mains"] = {_word(n): v for n, v in d["mains"].items()}


choix = fichiers.Choix("brosses_choisies.json", {"fav": ["Encre", "Crayon", "Pinceau rond", "Aplat"], "rec": [], "vue": "ALL", "aspect": "LISTE", "plies": [], "jeux": [], "ou": {}, "mains": {}}, _sane)      # jeux : mes dossiers ; ou : le dossier de chaque brosse ; mains : la taille et l'opacité de chacune
_etat = {"lu": False, "mes": {}, "quiet": False}


def held():
    return getattr(bpy.context.window_manager, "ak_brosse", None)


def on():
    b = held()
    return b is not None and b.nom != PLAIN


def values(b=None):
    b = b or held()
    return {k: getattr(b, k) for k in KEYS}


def every():
    """{nom: réglages} : les modèles du kit, puis les siens"""
    return {**{n: bt.modele(n) for n in bt.MODELES}, **{n: {**bt.DE_BASE, **v} for n, v in _etat["mes"].items()}}


def mine(n):
    return n in _etat["mes"]


def changed(b=None):
    """Les réglages ne sont plus ceux du modèle"""
    b = b or held()
    return b.nom != PLAIN and values(b) != every().get(b.nom)


def hand(n, back=False):
    """Chaque brosse garde sa taille et son opacité : les noter, ou les rendre. Une brosse jamais prise garde celles du moment"""
    b, d = _brush(), choix.all()["mains"]
    if b is None:
        return
    if not back:
        choix.put("mains", {**d, n: [_wide(None), round(b.strength, 3)]})
    elif isinstance(d.get(n), list) and len(d[n]) == 2:
        _widen(None, max(1, min(5000, int(d[n][0]))))
        b.strength = max(0.0, min(1.0, float(d[n][1])))


def pick(n):
    b, v = held(), every().get(n)
    if b.nom != n:
        hand(b.nom)
        hand(n if v else PLAIN, True)
    b.nom = n if v else PLAIN
    for k, x in (v or bt.DE_BASE).items():
        setattr(b, k, x)
    keep()


def save(n):
    """Garde les réglages sous ce nom. Une autre brosse du même nom ne s'écrase pas, du kit ou à soi"""
    if n.strip() != held().nom or not mine(held().nom):
        n = free(n)
    n = n.strip()
    _etat["mes"][n] = values()
    held().nom = n
    keep()
    return n


def drop(n):
    if _etat["mes"].pop(n, None) is not None and held().nom == n:
        pick(PLAIN)
    renamed(n, None)
    keep()


def free(n):
    """Ce nom, ou le même avec un numéro s'il est pris"""
    n = n.strip()[:60].lstrip("@/") or "Ma brosse"
    k, i = n, 2
    while k == PLAIN or k in every():
        k, i = f"{n} {i}", i + 1
    return k


def renamed(n, to):
    """Ses favoris, son dossier et sa taille suivent une brosse qui change de nom ; to None : elle n'existe plus"""
    d = choix.all()
    for k in ("fav", "rec"):
        choix.put(k, [to if q == n else q for q in d[k] if q != n or to])
    for k in ("ou", "mains"):
        choix.put(k, {to if q == n else q: v for q, v in d[k].items() if q != n or to})


def rename(n, to):
    """Change le nom d'une de mes brosses, à sa place dans la liste → son nouveau nom"""
    if not mine(n) or to.strip() == n:
        return n
    to = free(to)
    _etat["mes"] = {to if k == n else k: v for k, v in _etat["mes"].items()}
    renamed(n, to)
    if held().nom == n:
        held().nom = to
    keep()
    return to


def add(n, v, home=""):
    """Une brosse de plus parmi les miennes → son nom"""
    n = free(n)
    _etat["mes"][n] = clean(v)
    if home:
        choix.put("ou", {**choix.all()["ou"], n: home})
    keep()
    return n


def store():
    """Mes brosses : {nom: réglages}"""
    return _etat["mes"]


def write():
    """Range les réglages du moment dans la brosse tenue, si elle est à moi"""
    n = held().nom
    if mine(n):
        _etat["mes"][n] = values()
        keep()


def keep():
    try:
        fichiers.keep(FILE, {"nom": held().nom, "reglages": values(), "mes": _etat["mes"]})
    except OSError:                                     # dossier en lecture seule : le choix vaut jusqu'à la fermeture
        pass


def clean(v):
    """Des réglages venus d'un fichier, remis dans leurs limites"""
    out = {}
    for k, d in bt.REGLAGES.items():
        x = v.get(k) if isinstance(v, dict) else None
        if isinstance(d, str):
            out[k] = (x if x in bt.SORTES else d) if k == "sorte" else x[:60] if isinstance(x, str) else d
        else:
            out[k] = max(d[1], min(d[2], int(x))) if isinstance(x, (int, float)) else d[0]
    return out


def load():
    d, b = fichiers.store(FILE, None)[1], held()
    _etat["lu"] = b is not None
    if b is None or not isinstance(d, dict):
        return
    _etat["mes"] = {str(n): clean(v) for n, v in d.get("mes", {}).items()} if isinstance(d.get("mes"), dict) else {}
    n = _word(d.get("nom"))
    b.nom = n if n in every() else PLAIN
    for k, x in clean(d.get("reglages") if b.nom != PLAIN else {}).items():
        setattr(b, k, x)


# ---------------------------------------------------------------- le trait en cours
class Trait:
    # la brosse telle qu'elle était au début du geste, et le tirage de ce trait

    def __init__(self, brush):
        self.b, self.seed = values(), random.getrandbits(30)
        c = couleurs_dessin.read(bpy.context, "FILL") if self.b["sorte"] == "FILL" else brush.color     # un aplat est un fond
        self.color = tuple(bt.nuance(c, self.b, self.seed))
        self.alpha = brush.strength

    def rows(self, P, F, T, r):
        return bt.habille(P, F, bt.vitesses(P, T, r), r, self.alpha, self.b, self.seed)

    def write(self, dr, n, g, last):
        """Écrit le geste g dans le dessin, à la suite du trait n → (points, épaisseur, fermé) pour les copies à l'écran"""
        P = np.array(g.P, float)
        closed = getattr(g, "closed", False) or g.kind in {"G_BOX", "G_CIRCLE"}
        F, T = np.array(g.F, float), np.array(g.H, float)
        if closed and len(P) > 1 and np.abs(P[0] - P[-1]).max() > 1e-6:
            P, F, T = np.r_[P, P[:1]], np.r_[F, F[:1]], np.r_[T, T[-1:] + .02]
        if last and np.ptp(P, axis=0).max() < g.r * g.wide * .5:      # juste un point : ses pointes le rendraient invisible
            self.b = {**self.b, "debut": 0, "fin": 0}
        L = [(q, w / g.wide, a) for q, w, a in self.rows(P, F, T, g.r * g.wide)]
        if self.b["sorte"] == "FILL" and last and len(P) > 2:
            traits_pose.write(dr, n, [], g.home, [])
            bucket.lay_down(dr, [g.home(L[0][0])], plain(self.color, self.alpha), place="FRONT")
        else:
            traits_pose.write(dr, n, L, g.home, [self.color] * len(L), paint.LINE)
            brosse_texture.pose(dr, n, [(q / g.wide, w) for q, w, _a in L], self.b, self.seed, g.wide, bt.grosseur(self.b, g.r))
        return P, 2 * g.r * g.wide, closed or self.b["sorte"] == "FILL"


def plain(color, alpha):
    """L'apparence d'un aplat dessiné à la main : le pot ne le recalcule pas"""
    z = (0.0, 0.0, 0.0)
    return {"color": (*color, 1), "alpha": alpha, bucket.SEED: z, bucket.COL2: (*color, 1), bucket.D0: z, bucket.D1: z}


def start(brush, space=False):
    """La brosse de ce geste, ou rien si Blender dessine lui-même. Dans l'espace, c'est toujours le geste d'ici ; un aplat y devient une ligne"""
    t = Trait(brush) if on() or space else None
    if space and t.b["sorte"] == "FILL":
        t.b["sorte"] = "LINE"
    return t


def dress(dr, rows, go, home, scale):
    """Donne la brosse tenue à des traits déjà posés → combien. Chacun garde sa place, sa couleur et sa force"""
    b, done, order = values(), 0, []
    S, n, liens = [], len(dr.strokes), trait_rempli.numeros(dr, rows)
    for i in rows:
        st = dr.strokes[i]
        if st.material_index == paint.FILL or not len(st.points):
            continue
        p = st.points
        w = np.array([q.radius for q in p], float)
        m = max(float(np.median(w)), 1e-6)
        S.append((i, go(traits_pose.flat(dr, i)), np.clip(w / m, 0, 1), m * scale, float(np.median([q.opacity for q in p])), tuple(p[0].vertex_color)[:3], st.cyclic))
    new = {}
    for i, P, F, r, a, col, closed in S:
        seed = random.getrandbits(30)
        P, F = (np.r_[P, P[:1]], np.r_[F, F[:1]]) if closed else (P, F)
        c, k = bt.nuance(col, b, seed), len(dr.strokes)
        if b["sorte"] == "FILL":
            bucket.lay_down(dr, [home(P)], plain(c, a), place="FRONT")
        else:
            L = [(q, w / scale, o) for q, w, o in bt.habille(P, F, np.zeros(len(P)) + .3, r, a, b, seed)]
            traits_pose.write(dr, k, L, home, [c] * len(L), paint.LINE)
            brosse_texture.pose(dr, k, [(q / scale, w) for q, w, _o in L], b, seed, scale, bt.grosseur(b, r / scale))
        new[i] = range(k, len(dr.strokes))
        for q in new[i] if i in liens and b["sorte"] != "FILL" else ():
            trait_rempli.rend(dr, q, liens[i])
        done += 1
    for i in range(n):
        order += new.get(i, (i,))
    if done:
        dr.reorder_strokes(new_indices=[*order, *new])
        dr.remove_strokes(indices=list(range(len(order), len(dr.strokes))))
        trait_rempli.recale(dr)
        dr.tag_positions_changed()
    return done


def number(name, text, k, unit="PERCENTAGE"):
    v, a, z = bt.REGLAGES[k]
    return IntProperty(name=name, description=text, default=v, min=a, max=z, subtype=unit)


def _brush():
    p = bpy.context.scene.tool_settings.gpencil_paint
    return p.brush if p else None


def _wide(self):
    """L'épaisseur du pinceau de Blender, qu'elle tienne à la compo ou à l'écran"""
    b = _brush()
    return 1 if b is None else round(b.unprojected_size * traits_pose.PX) if b.use_locked_size == "SCENE" else b.size


def _widen(self, v):
    b = _brush()
    if b and b.use_locked_size == "SCENE":
        b.unprojected_size = v / traits_pose.PX
    elif b:
        b.size = v


def _strong(_self):
    b = _brush()
    return 100 if b is None else round(100 * b.strength)


def _strengthen(_self, v):
    b = _brush()
    if b:
        b.strength = v / 100


class AK_Brosse(bpy.types.PropertyGroup):
    nom: StringProperty(default=PLAIN)
    taille: IntProperty(name="Taille du pinceau", description="En pixels de la compo", subtype="PIXEL", min=1, max=5000, soft_max=300, get=_wide, set=_widen)
    force: IntProperty(name="Opacité", description="L'opacité du trait", subtype="PERCENTAGE", min=0, max=100, get=_strong, set=_strengthen)
    sorte: EnumProperty(name="Trait", items=[("LINE", "Ligne", "Un trait plein"), ("HAIRS", "Poils", "Des poils côte à côte, comme un pinceau sec"), ("DOTS", "Points", "Des points posés le long du trait"),
                                             ("FILL", "Aplat", "Le contour dessiné se remplit au relâcher")])
    pression: number("Pression", "Ce que la pression du stylet enlève à l'épaisseur", "pression")
    reponse: number("Sensibilité", "Vers la droite, une main légère marque déjà ; vers la gauche, il faut appuyer", "reponse", "NONE")
    voile: number("Opacité à la pression", "Ce que la pression du stylet enlève à l'opacité", "voile")
    vitesse: number("Vitesse", "Un geste rapide affine le trait. Utile à la souris", "vitesse")
    debut: number("Pointe au début", "Sa longueur en part de la plus longue. Elle suit la taille du pinceau, pas la longueur du trait", "debut")
    fin: number("Pointe à la fin", "Sa longueur en part de la plus longue. Sur un trait court, elle se raccourcit", "fin")
    plat: number("Plume plate", "0 : ronde. Plus haut, l'épaisseur dépend de la direction du trait", "plat")
    angle: number("Angle de la plume", "Inclinaison de la plume plate, en degrés", "angle", "NONE")
    taille_var: number("Épaisseur irrégulière", "Variations d'épaisseur le long du trait, ou d'une tache à l'autre", "taille_var")
    opacite_var: number("Opacité irrégulière", "Variations d'opacité le long du trait, ou d'une tache à l'autre", "opacite_var")
    ecart: number("Tremblé", "Le trait s'écarte un peu du geste", "ecart")
    grain: number("Longueur des irrégularités", "Courtes, elles font un grain ; longues, une main qui hésite", "grain")
    poils: number("Poils", "Nombre de poils", "poils", "NONE")
    seche: number("Pinceau sec", "Les poils se vident par endroits, surtout à la fin", "seche")
    espace: number("Espacement", "Distance entre deux points, par rapport à leur taille", "espace")
    disperse: number("Dispersion", "Les points s'éloignent du trait", "disperse")
    image: StringProperty(name="Image", description="Une texture sur le trait : ses creux laissent voir à travers")
    image_long: number("Longueur du motif", "Plus long, il se répète moins souvent le long du trait", "image_long")
    image_force: number("Force", "0 : la texture ne se voit pas", "image_force")
    image_tourne: number("Tourner au hasard", "0 : chaque tampon suit le trait. Plus haut, il tourne autour", "image_tourne")
    image_etire: BoolProperty(name="Étirée sur tout le trait", description="L'image va d'un bout à l'autre du trait, sans se répéter")
    image_inverse: BoolProperty(name="Inverser", description="L'encre va dans les creux de l'image")
    image_couleur: BoolProperty(name="Garder ses couleurs", description="L'image garde ses couleurs au lieu de prendre celle du pinceau")
    teinte: number("Teinte", "Chaque trait change un peu de teinte", "teinte")
    valeur: number("Clarté", "Chaque trait est un peu plus clair ou plus foncé", "valeur")


@bpy.app.handlers.persistent
def _quitte(*_):
    """Avant d'ouvrir un autre fichier ou de fermer Blender : les réglages changés depuis que la brosse est prise"""
    if _etat["lu"] and changed():
        keep()


@bpy.app.handlers.persistent
def _loaded(*_):
    load()


def _first():
    load()


def register():
    bpy.utils.register_class(AK_Brosse)
    bpy.types.WindowManager.ak_brosse = PointerProperty(type=AK_Brosse)
    bpy.app.handlers.load_post.append(_loaded)
    for h in (bpy.app.handlers.load_pre, bpy.app.handlers.exit_pre):
        h.append(_quitte)
    if bpy.app.background:
        return
    bpy.app.timers.register(_first, first_interval=.1)


def unregister():
    if bpy.app.timers.is_registered(_first):
        bpy.app.timers.unregister(_first)
    if _loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_loaded)
    for h in (bpy.app.handlers.load_pre, bpy.app.handlers.exit_pre):
        if _quitte in h:
            h.remove(_quitte)
    del bpy.types.WindowManager.ak_brosse
    bpy.utils.unregister_class(AK_Brosse)
