"""Où se trouve chaque élément de l'interface, mesuré au moment du dessin : lignes, colonnes et clés de la timeline, calques de la compo, outils, volets, barres.
Un lieu : une fenêtre et un rectangle, en pixels de cette fenêtre. Ce qui ne se voit pas lève Away, avec de quoi le faire venir."""
from collections import namedtuple
from types import SimpleNamespace
import time
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import aplats, cadres, comp, decor_objets, docking, empile, floating, onglets_compo, onglets_cote, panes, peek, skin, tl_places, tl_rows, toolbar, tools, valeurs
from .case_bouton import case
from .parcours_etat import by
from .reperes import T

lesson = lambda: None                                   # la leçon en cours : donnée par parcours.py
Place = namedtuple("Place", "window rect")


class Away(Exception):
    """L'élément existe mais ne se voit pas : phrase, bouton, ce que fait le bouton"""


# ---------------------------------------------------------------- la compo d'exemple
BACK, SUN, SKY, LEAF = (.022, .024, .036), (.95, .42, .12), (.16, .36, .95), (.22, .62, .42)


def stage(w):
    """Une compo neuve de 4 secondes, affichée dans cette fenêtre"""
    s = bpy.data.scenes.new("Exemple")
    comp.setup(s, 1280, 720, 25, 4, BACK, "2D")
    s.ak_timeline = True
    s.ak_2d = False
    w.scene = s
    s.frame_set(0)
    return s


def shape(name, kind, size, at, color, ratio=1.0):
    """Un calque de forme ; at : sa place en pixels, comme dans After"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "BOTH", 24
    tools.write_shape(cu, kind, size / comp.PX / 2, size * ratio / comp.PX / 2)
    o = empile.add_layer(bpy.context, bpy.data.objects.new(name, cu), aplats.flat_material(name, color))
    o["ak_trace"] = 0.0
    put(o, *at)
    return o


def words(text, size, at, color=(.9, .9, .9)):
    cu = bpy.data.curves.new(text, "FONT")
    cu.body, cu.align_x, cu.align_y = text, "CENTER", "CENTER"
    cu.size = size / comp.PX
    o = empile.add_layer(bpy.context, bpy.data.objects.new(text, cu), aplats.flat_material(text, color))
    put(o, *at)
    return o


def put(o, x, y):
    for i, v in enumerate((x, y)):
        o.location[i] = valeurs.from_ae(o, "location", i, v)


def obj(name):
    """Un calque de la leçon, par son nom : après une annulation, l'objet d'avant n'existe plus"""
    s = bpy.context.scene
    d = decor_objets.scene3d(s)                         # les objets de la scène 3D qu'elle montre comptent aussi
    return next((o for q in (s, d) if q for o in q.objects if o.name == name or o.name.rpartition(".")[0] == name and o.name[-3:].isdigit()), None)


def need(name):
    o = obj(name)
    if o is None:
        raise Away("Le calque de l'exemple a été supprimé.", "Recommencer la leçon", again)
    return o


def again():
    r = lesson()
    if r:
        r.end(then=r.course.name)


# ---------------------------------------------------------------- zones
def home():
    return by(lesson().win)


def areas(kind):
    """(fenêtre, zone) de ce type, la fenêtre principale d'abord ; un volet détaché compte aussi"""
    for w in bpy.context.window_manager.windows:
        if w.scene == home().scene:
            for a in w.screen.areas:
                if a.type == kind:
                    yield w, a


def area(kind, name, key=""):
    q = next(areas(kind), None)
    if q is None:
        raise Away(f"Le volet {name} est fermé.", "Ouvrir" if key else "", lambda: bpy.ops.nemo_kit.pane(pane=key, do="DOCK"))
    return q


def region(a, kind):
    r = next((r for r in a.regions if r.type == kind), None)
    if r is None or r.width < 2 or r.height < 2:
        raise Away("Cette partie de l'interface est repliée.", "", None)
    return r


def place(w, r, x0, y0, x1, y1):
    """Un rectangle de la région, coupé à ses bords"""
    x0, x1, y0, y1 = max(0, min(x0, x1)), min(r.width, max(x0, x1)), max(0, min(y0, y1)), min(r.height, max(y0, y1))
    return [Place(w, (r.x + x0, r.y + y0, r.x + x1, r.y + y1))]


def whole(w, r, edge=5):
    return place(w, r, edge, edge, r.width - edge, r.height - edge)


# ---------------------------------------------------------------- timeline
def timeline(kind="WINDOW"):
    w, a = area("DOPESHEET_EDITOR", "Timeline", "TIME")
    return w, a, region(a, kind)


def view_of(w, a, r):
    """De quoi demander les lignes à la timeline, même depuis le dessin d'une autre zone"""
    return SimpleNamespace(scene=w.scene, space_data=a.spaces.active, view_layer=w.view_layer, object=w.view_layer.objects.active, window=w, screen=w.screen, area=a, region=r)


def row(name, prop=None):
    """(fenêtre, zone, région des noms, bas, haut) de la ligne d'un calque, d'un dossier, ou d'une de ses propriétés"""
    w, a, r = timeline("CHANNELS")
    main, subs, _t, _h = T().rows(view_of(w, a, r), r)
    if prop is None:
        c = next((q for q in subs if q[1] == T().ROW_FOLDER and q[0].name == name), None)
        q = c[2:4] if c else next(((y0, y1) for _i, o, y0, y1 in main if o == need(name)), None)
        q = q or next((q[2:4] for q in subs if q[0] == need(name) and q[1].startswith(decor_objets.OBJ)), None)
    else:
        o = need(name)
        q = next((q[2:4] for q in subs if q[0] == o and q[1] == prop), None)
        if q is None:
            def unfold():
                T().show(need(name), set(T().shown(need(name))) | {prop})
            raise Away("Cette ligne est repliée.", "La montrer", unfold)
    if q is None:
        def clear():
            for _w, b in areas("DOPESHEET_EDITOR"):
                b.spaces.active.dopesheet.filter_text = ""
            home().scene.ak_shy_on = False
        raise Away("Ce calque n'est pas dans la liste.", "Le montrer", clear)
    lo, hi = T().foot(r)[1], T().marker_band(r)[0]
    if q[1] <= lo + 4 or q[0] >= hi - 4:
        def up():
            home().scene.ak_defile = max(0, int(home().scene.ak_defile + (lo + hi) / 2 - q[0]))
        raise Away("Cette ligne est plus loin dans la liste.", "La montrer", up)
    return w, a, r, max(q[0], lo), min(q[1], hi)


def line(name, prop=None, far=True):
    """Toute la ligne ; far : jusqu'au bout de la timeline"""
    w, a, r, y0, y1 = row(name, prop)
    out = place(w, r, 3, y0, r.width, y1)
    if far:
        g = region(a, "WINDOW")
        out = [Place(w, (*out[0].rect[:2], g.x + g.width - 3, out[0].rect[3]))]
    return out


def label(name, prop=None):
    """Le nom du calque, ou de la propriété"""
    w, _a, r, y0, y1 = row(name, prop)
    u = T().px
    if prop:
        return place(w, r, u(tl_places.PROP - 6), y0, u(tl_places.LINK - 8), y1)
    return place(w, r, u(tl_places.TYPE - 12), y0, skin.cols(r)["name"], y1)


def spot(name, x, prop=None, half=10):
    """Une case de la colonne de gauche : « EYE », « SOLO », « WATCH », « TWIRL »…"""
    w, _a, r, y0, y1 = row(name, prop)
    u, x = T().px, getattr(tl_places, x, None) or getattr(skin, x)
    return place(w, r, u(x - half), y0, u(x + half), y1)


def column(name, k, wide):
    """Une case des colonnes de droite : « parent », « matte », « fx »…"""
    w, _a, r, y0, y1 = row(name)
    c = skin.cols(r)
    if c.get(k, 10 ** 6) >= r.width:
        raise Away("Cette colonne est masquée. Élargis la liste, ou fais un clic droit sur les titres des colonnes.", "", None)
    u = T().px
    x = c[k] + (0 if k in ("parent", "matte", "mode") else -u(10))
    return place(w, r, x, y0, x + u(wide), y1)


def value(name, prop):
    w, _a, r, y0, y1 = row(name, prop)
    B = T().value_boxes(need(name), prop, None)
    u = T().px
    return place(w, r, B[0][2] - u(7), y0, B[-1][3] + u(7), y1)


def frame_x(w, r, f):
    x = tl_rows.x_of(r, f)
    if not -1 <= x <= r.width + 1:
        def whole_comp():
            from .anim2d import zoom_cells
            zoom_cells(bpy.context, 0)
        raise Away("Ce moment est hors de la timeline affichée.", "Voir toute la compo", whole_comp)
    return x


def ruler(f=None):
    """La règle du temps, ou un moment de la règle"""
    w, _a, r = timeline()
    y0, y1 = T().work_band(r)[1], r.height
    if f is None:
        return place(w, r, 3, y0, r.width - 3, y1)
    x, u = frame_x(w, r, f), T().px
    return place(w, r, x - u(16), y0, x + u(16), y1)


def bar(name, side=""):
    """La barre d'un calque, ou un de ses bords : « IN », « OUT »"""
    w, a, _c, y0, y1 = row(name)
    r = region(a, "WINDOW")
    lo, hi = T().span_of(need(name), w.scene)
    x0, x1, u = tl_rows.x_of(r, lo), tl_rows.x_of(r, hi + 1), T().px
    if side:
        x0 = x1 = frame_x(w, r, lo if side == "IN" else hi + 1)
        return place(w, r, x0 - u(11), y0, x1 + u(11), y1)
    return place(w, r, x0 - 2, y0, x1 + 2, y1)


def key(name, prop, n=None):
    """Une clé (la n-ième), ou toutes"""
    w, a, _c, y0, y1 = row(name, prop)
    r = region(a, "WINDOW")
    K = [f for f, _s in T().key_marks(need(name), prop, None)]
    if not K:
        raise Away("Cette propriété n'a plus de clé.", "Recommencer la leçon", again)
    K, u = K if n is None else [K[n]], T().px
    return place(w, r, frame_x(w, r, K[0]) - u(12), y0, frame_x(w, r, K[-1]) + u(12), y1)


def body(edge=4):
    """Toute la zone des barres, sous les bandes du temps"""
    w, _a, r = timeline()
    return place(w, r, edge, edge, r.width - edge, T().marker_band(r)[0])


# ---------------------------------------------------------------- compo
def view():
    w, a = area("VIEW_3D", "Composition", "VIEW")
    return w, a, region(a, "WINDOW")


def canvas(edge=5):
    w, _a, r = view()
    return whole(w, r, edge)


def framed():
    """Le cadre de la compo"""
    w, a, r = view()
    f = comp.frame(view_of(w, a, r), r, a.spaces.active.region_3d)
    return place(w, r, *f) if f else whole(w, r)


def point(x, y):
    """Un point de la compo, en pixels de la compo → pixels de la région"""
    w, a, r = view()
    f = comp.frame(view_of(w, a, r), r, a.spaces.active.region_3d)
    s = w.scene.render
    return f[0] + x / s.resolution_x * (f[2] - f[0]), f[3] - y / s.resolution_y * (f[3] - f[1])


def patch(x0, y0, x1, y1):
    """Une partie de la compo, en pixels de la compo"""
    w, _a, r = view()
    return place(w, r, *point(x0, y0), *point(x1, y1))


def layer(name, more=16):
    """Un calque dans la compo"""
    w, a, r = view()
    o, r3 = need(name), a.spaces.active.region_3d
    P = [location_3d_to_region_2d(r, r3, o.matrix_world @ v) for v in cadres.box(o)]
    if any(p is None for p in P):
        raise Away("Ce calque est hors de la vue.", "Tout voir", fit)
    x0, x1, y0, y1 = min(p.x for p in P), max(p.x for p in P), min(p.y for p in P), max(p.y for p in P)
    if x1 < 4 or y1 < 4 or x0 > r.width - 4 or y0 > r.height - 4:
        raise Away("Ce calque est hors de la vue.", "Tout voir", fit)
    return place(w, r, x0 - more, y0 - more, x1 + more, y1 + more)


def anchor(name, half=14):
    """Le point d'ancrage d'un calque"""
    w, a, r = view()
    p = location_3d_to_region_2d(r, a.spaces.active.region_3d, need(name).matrix_world.translation)
    if p is None:
        raise Away("Ce calque est hors de la vue.", "Tout voir", fit)
    return place(w, r, p.x - half, p.y - half, p.x + half, p.y + half)


def fit():
    from . import canvas as c
    c.fit(bpy.context)


# ---------------------------------------------------------------- outils
def tool(k):
    """Le bouton d'un outil, ou de sa famille. Blender ne dit pas où il l'a mis : une case fait un bouton et demi, arrondie au pixel (31 points à 100 %), un filet entre deux familles en fait 7"""
    w, a = area("VIEW_3D", "Composition", "VIEW")
    if docking.on_top():
        r = region(a, "HEADER")
        return whole(w, r, 2)
    r = region(a, "TOOLS")
    p = bpy.context.preferences.system
    u, y = p.ui_scale, 0
    case = int(30 * cran()) + max(1, round(p.pixel_size))
    for n, part in enumerate(toolbar.BAR_2D if w.scene.ak_2d else toolbar.BAR):
        y += 3.4 * u if n else 0
        for q in part:
            if q == k:
                top = r.view2d.view_to_region(0, -7.5 * u - y, clip=False)[1]
                if top < 6 or top - case > r.height:
                    raise Away("Ce bouton est plus bas : fais défiler la barre d'outils.", "", None)
                return place(w, r, 4 * u, top - case, r.width - 4 * u, top)
            y += case
    raise Away("Cet outil n'est pas dans la barre.", "", None)


# ---------------------------------------------------------------- volets
_asked = {}                                             # onglet demandé : jusqu'à quand insister
_coupe = [None]                                         # (fenêtre, zone, région, points à remonter) : le bas de la partie encadrée est sous le bord du volet


def bring(tab, side):
    """Ouvre un volet : sa colonne entière si elle a été fermée, puis son onglet. Une colonne qui revient n'a ses onglets qu'après quelques dessins"""
    _asked[tab] = time.time() + 3
    if side and not floating.state(side):
        bpy.ops.nemo_kit.pane(pane=side, do="DOCK")
    panes.show(bpy.context, tab)


def pane(tab, ident=""):
    """Un volet de gauche ou de droite ; ident : seulement cette partie du volet"""
    name, side = docking.home(tab)
    seen = False
    for w, a in areas("NLA_EDITOR"):
        r = next((r for r in a.regions if r.type == "UI"), None)
        if r is None or r.width < 2 or side and panes.side_of(a) != side:
            continue
        seen = True
        if getattr(r, "active_panel_category", name) != name:
            continue
        b0, b1 = onglets_cote.bande(r)
        P = [q for q in peek.panels(r) if not ident or q[0].startswith(ident)]
        if P:
            x0, y0, x1, y1 = min(q[1] for q in P), min(q[2] for q in P), max(q[3] for q in P), max(q[4] for q in P)
            if ident:
                _coupe[0] = w, a, r, min(8 - y0, r.height - 4 - y1)
            if y1 > 20 and y0 < r.height - 20:
                return place(w, r, x0 + 1, y0, x1 - 1, y1)
        return place(w, r, *((b1 + 2, 4, r.width - 4) if b0 == 0 else (4, 4, b0 - 2)), r.height - 4)
    if seen and _asked.get(tab, 0) > time.time():
        panes.show(bpy.context, tab)
    raise Away(f"Le volet {tab} est derrière un autre." if seen else f"Le volet {tab} est fermé.", "Ouvrir", lambda: bring(tab, side))


def montre_tout(since):
    """Au début d'une étape : fait remonter la partie encadrée que le bas du volet coupe, et recommence si elle s'allonge. Sur un petit écran, le réglage demandé pouvait être dessous. Vrai si c'est fait"""
    q, _coupe[0] = _coupe[0], None
    if q is None or not .25 < time.time() - since < 4 or q[3] < 4:
        return False
    if not any(w == q[0] and a == q[1] and r == q[2] for w in bpy.context.window_manager.windows for a in w.screen.areas for r in a.regions):
        return False                                    # le volet s'est fermé entre-temps
    with bpy.context.temp_override(window=q[0], area=q[1], region=q[2]):
        if not bpy.ops.view2d.scroll_down.poll():
            return False
        bpy.ops.view2d.scroll_down("EXEC_DEFAULT", deltay=-int(q[3]))
    q[2].tag_redraw()
    return True


# ---------------------------------------------------------------- barres
def cran():
    """Un vingtième de bouton, en pixels. Blender arrondit la taille de ses boutons : à 129 %, une barre est plus courte que 1,29 fois celle à 100 %"""
    return case() / 20


def strip(a_kind, name, key, r_kind, x0=0, x1=None):
    """Un morceau d'une barre d'en-tête, mesuré depuis la gauche (ou la droite si négatif), en points"""
    w, a = area(a_kind, name, key)
    r, u = region(a, r_kind), cran()
    x0, x1 = x0 * u + (r.width if x0 < 0 else 0), r.width if x1 is None else x1 * u + (r.width if x1 <= 0 else 0)
    return place(w, r, x0, 2, x1, r.height - 2)


def _onglets(w, a):
    """Les onglets qui se voient, et ce qui les suit avant le temps : le menu du reste, et le plus"""
    with bpy.context.temp_override(window=w, area=a):
        Q, reste = onglets_compo.montres(bpy.context, a)
        return Q, 9 + 7 * len(str(reste)) + 7 if reste else 20 if onglets_compo.fermes(w.scene) else 0


def play():
    """Le bouton de lecture : après les onglets des compos, larges comme la liste des calques, et le temps. Trop d'onglets repoussent la suite : le cadre s'élargit d'autant"""
    w, a = area("DOPESHEET_EDITOR", "Timeline", "TIME")
    r, u = region(a, "HEADER"), bpy.context.preferences.system.ui_scale or 1
    c = region(a, "CHANNELS").width / u
    Q, menu = _onglets(w, a)
    x, more = c - 100, 0
    if c / 20 - 11.2 <= 2.7 + sum(q[2] for q in Q) / 20 + (2 if menu else 0):
        x, more = 147 + sum(q[2] for q in Q) + menu, 10
    k = cran()
    return place(w, r, (x - more) * k, 2, (x + 28 + more) * k, r.height - 2)


def tab(name):
    """L'onglet d'une compo, au-dessus de la timeline"""
    w, a = area("DOPESHEET_EDITOR", "Timeline", "TIME")
    r, u = region(a, "HEADER"), cran()
    x = 11
    for c, _nom, large in _onglets(w, a)[0]:
        if c.name == name:
            return place(w, r, x * u, 2, (x + large) * u, r.height - 2)
        x += large
    raise Away("Cet onglet est fermé.", "", None)


def both(*names):
    """Le cadre autour de plusieurs calques, dans la compo"""
    P = [layer(n)[0] for n in names]
    return [Place(P[0].window, (min(p.rect[0] for p in P), min(p.rect[1] for p in P), max(p.rect[2] for p in P), max(p.rect[3] for p in P)))]


def effect(name):
    """Le titre du premier effet d'un calque, dans la timeline"""
    from . import fx_pile
    st = fx_pile.stack(need(name))
    if not st:
        raise Away("L'effet a été supprimé.", "Recommencer la leçon", again)
    return line(name, f"{tl_rows.FX_ROW}{st[0][0]}", False)


FOOT = {"zoom": (2, 88), "res": (90, 210), "alpha": (328, 350), "roi": (388, 410), "guides": (408, 430), "wide": (591, 613)}


def footer(k):
    """Un réglage de la barre sous la compo"""
    from . import vue_tournee
    x0, x1 = FOOT[k]
    n, l = 0, region(area("VIEW_3D", "Composition", "VIEW")[1], "TOOL_HEADER").width / (bpy.context.preferences.system.ui_scale or 1)
    if x0 >= 212:                                       # après la résolution : le menu des vues, puis la rotation quand elle y est
        if l < 680:                                     # à l'étroit, le reste est derrière les trois points (viewer.bar)
            x0, x1 = 302, 324
        n = (118 if l >= 1000 else -46) - (0 if vue_tournee.READY and l >= 700 else 56 if vue_tournee.READY and l >= 380 else 90)
    elif l < 1000 and k == "res":
        x1 = 142
    return strip("VIEW_3D", "Composition", "VIEW", "TOOL_HEADER", x0 + n, x1 + n)


def choice():
    """Forme et Masque, en haut de la compo, après son nom. Avec la barre d'outils rangée en haut, leur place dépend d'elle : toute la barre"""
    from . import gfx
    w, a = area("VIEW_3D", "Composition", "VIEW")
    if not any(o.select_get(view_layer=w.view_layer) for o in w.view_layer.objects):
        raise Away("Ces boutons ne sont là que si un calque est choisi.", "", None)
    if docking.on_top():
        return whole(w, region(a, "HEADER"), 2)
    u = bpy.context.preferences.system.ui_scale or 1
    x = gfx.width(f"Composition : {w.scene.name}", 11 * u) / u
    return strip("VIEW_3D", "Composition", "VIEW", "HEADER", x + 8, x + 190)


KEYS_X = -458                                           # le bord gauche des outils de clés, depuis la droite de la barre


def speed():
    """Valeur et Vitesse. Les outils de clés, à leur droite, ne sont là que si des clés sont choisies"""
    from . import keybar
    d = 0 if keybar.chosen(bpy.context) else 323
    return strip("DOPESHEET_EDITOR", "Timeline", "TIME", "HEADER", d - 685, d - 552)


def key_tool(kind):
    """Un des outils de clés, au bout de la barre de la timeline. Ils n'y sont que si des clés sont choisies"""
    from . import keybar
    if not keybar.chosen(bpy.context):
        raise Away("Ces boutons ne sont là que si des clés sont choisies.", "", None)
    i = next(i for i, q in enumerate(keybar.TOOLS) if q and q[0] == kind)
    x = KEYS_X + 20 * i - 17 * keybar.TOOLS[:i].count(None)
    return strip("DOPESHEET_EDITOR", "Timeline", "TIME", "HEADER", x, x + 20)


def cell_bar(k):
    """Un bouton de la barre d'Animation 2D, large comme son texte dans la langue de l'interface"""
    from . import gfx
    u = bpy.context.preferences.system.ui_scale or 1      # 0 dans un Blender sans fenêtre au profil neuf
    wide = lambda t: gfx.width(t, 11 * u) / u * 1.1 + 36  # la police des boutons peut être un peu plus large
    x0, x1 = (193, 194 + wide("Nouveau dessin")) if k == "new" else (-167 - wide("Pelure d'oignon"), -139)
    if k == "feuille":                                    # juste à gauche de la pelure d'oignon
        x0, x1 = x0 - wide("Feuille d'expo") - 4, x0 - 12
    return strip("DOPESHEET_EDITOR", "Timeline", "TIME", "HEADER", x0, x1)
