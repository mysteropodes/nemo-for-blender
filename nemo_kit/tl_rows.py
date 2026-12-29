"""Où tombe chaque chose dans la timeline : échelle, temps, bandes du haut, lignes des calques et de leurs propriétés."""
import bpy
from . import ancre, caches, decor_marques, decor_objets, dossier, dossiers_lus, film_marques, filtre_animes, fx_groupes, fx_pile, masques, parents_lus, precomp, reperes, temps_lecture, temps_video, tl_data
from .reperes import T
from .tl_data import ROW_BONE, ROW_BONES, ROW_FOLDER

EDGE_GRAB = KEY_GRAB = 6                                # distance où un bord, une clé, se laissent prendre
RULER, WORK, MARKS = 30, 12, 18                         # hauteurs : la règle de Blender, puis nos deux bandes
ROW = 1.4 * 20
TR_ROW, MT_ROW, FX_ROW = "\x00TR", "\x00MT:", "\x00FX:"  # Géométrie d'un dossier, un cache, le titre d'un effet
BAR = temps_lecture.BAR
GP_ROW = "\x00GP:"                                     # titre d'un groupe de réglages, dans un effet : numéro de l'effet, groupe
GR_ROW = "\x00GR:"                                     # titre d'un groupe : Transformation, Effets
MP_ROW = "\x00MP"                                      # titre des influences d'un calque à plusieurs parents
below = []                                              # f(contexte, calque, propriété ou None) → [(ligne, hauteur en pixels, 0 = une ligne)] à ajouter sous cette propriété, ou juste sous le calque
over = []                                               # f(contexte, sous-lignes) : dessinés après tout le reste, donc devant notre tête de lecture
late_ = {}                                              # décalage de chaque calque dans la timeline, voir folder_time.lags ; relu par rows()
depth = {}                                              # {nom du calque: retrait}, rempli par rows() pour le dessin


# ---------------------------------------------------------------- mesures
def ui_scale():
    try:
        return bpy.context.preferences.system.ui_scale or 1.0
    except AttributeError:
        return 1.0


def px(n):
    return round(n * ui_scale())


def is_open(context):
    s, scene = getattr(context, "space_data", None), getattr(context, "scene", None)
    return s is not None and scene is not None and s.type == "DOPESHEET_EDITOR" and s.mode != "TIMELINE" and scene.ak_timeline and not reperes.a_blender(s)


def redraw():
    wm = bpy.context.window_manager
    for w in wm.windows if wm else ():
        for a in w.screen.areas:
            if a.type in {"DOPESHEET_EDITOR", "VIEW_3D"}:
                a.tag_redraw()


def x_of(region, frame, late=0):
    return region.view2d.view_to_region(frame + late, 0, clip=False)[0]


def late(o, p=None):
    """Images à ajouter au temps du calque pour l'écrire dans la timeline : 0, sauf dans une compo posée plus tôt ou plus tard. p : sa barre (BAR) ou une de ses propriétés"""
    u = caches.owner(o).session_uid                     # un masque est au temps de son calque
    return late_.get((u,), late_.get(u, 0)) if p in (BAR, temps_video.PATH) else late_.get(u, 0)


def relate(scene):
    late_.clear()
    late_.update(temps_lecture.lags(scene))


def here(context, o, p=None):
    """La tête de lecture, au temps du calque"""
    s = context.scene
    relate(s)
    f, d = s.frame_current, late(o, p)
    if d or not temps_lecture.used(s) or s.ak_2d:
        return f - d
    return temps_lecture.case(temps_lecture.clock(s, f)(caches.owner(o)))      # vitesse changée, sens inversé : l'image que son dossier est en train de lire


def frames_per_pixel(region):
    at = region.view2d.region_to_view
    return (at(100, 0)[0] - at(0, 0)[0]) / 100


def work_band(region):
    top = region.height - px(RULER)
    return top - px(WORK), top


def marker_band(region):
    """Son bas est le haut de la liste des calques"""
    top = work_band(region)[0]
    return top - px(MARKS), top


# ---------------------------------------------------------------- les lignes
def tree_rows(context):
    """[("COLL" ou "OBJ", dossier ou calque, retrait, montré ?)] : replié, un dossier garde ses calques dans la suite, sans les montrer"""
    t, scene, s = T(), context.scene, context.space_data
    find = s.dopesheet.filter_text.strip().lower() if s and s.type == "DOPESHEET_EDITOR" else ""
    shy, inn, listed = getattr(scene, "ak_shy_on", False), dossier.inside(scene), set(t.layers(context))
    nodes = dossiers_lus.tree(scene)
    if inn is not None:
        nodes = dossiers_lus.branch(nodes, inn) or []
    told = lambda x: not find or find in x.name.lower() or decor_marques.est(x) and bool(decor_objets.lignes(scene, find))
    moves = filtre_animes.garde(scene)

    def walk(L, d, up, quiet, found):
        """up : tous les dossiers au-dessus sont dépliés ; quiet : timide ; found : un dossier au-dessus porte le mot cherché"""
        out = []
        for n in L:
            x, hush = n[1], quiet or shy and n[1].ak_shy
            if n[0] == "OBJ":
                if x in listed:
                    out.append(("OBJ", x, d, up and not hush and (found or told(x)) and moves(x)))
                continue
            here = found or told(x)
            kids = walk(n[2], d + 1, up and x.ak_ouvert and film_marques.FILM not in (precomp.ctl(x) or ()), hush, here and bool(find))
            some = here and moves(x) or any(k[3] for k in kids) or not x.ak_ouvert and _any(n[2], lambda q: (here or told(q)) and moves(q), listed)
            if not hush and some:
                out.append(("COLL", x, d, up))
            out += kids
        return out
    return walk(nodes, 0, True, False, False)


def _any(nodes, told, listed):
    return any(told(n[1]) and n[1] in listed if n[0] == "OBJ" else told(n[1]) or _any(n[2], told, listed) for n in nodes)


def parts(o, p):
    """Les composantes d'une propriété dont les dimensions sont séparées, sinon [None]"""
    t = T()
    if p not in t.split_of(o) or not t.splits(o, p):
        return [None]
    v = tl_data.value(o, p)
    return reperes.comps(o, p) if reperes.ae(o, p) else list(range(len(v)))


def _props(o):
    """[(ligne, complément)] sous un calque ou sous le contrôle d'un dossier"""
    if decor_marques.est(o):                            # sa place vient de la caméra de la scène : ses propriétés n'ont rien à régler
        return []
    out, S, shut = [], T().shown(o), tl_data.plis(o)
    stack = fx_pile.stack(o)
    place = [p for p in ("location", "scale", tl_data.rotation_of(o)) if p in S] if stack and not dossier.is_ctl(o) else []
    full = len(place) == 3                              # le calque est déplié en entier : ses groupes ont un titre, comme dans After
    move = {*place, tl_data.OPACITY, ancre.PATH} if full else ()
    inside, mine = [], {p for i, _k, _on in stack for p in (q for q in S if q.startswith(f'["fx{i}_'))}
    for p in S:
        if p in mine or p.startswith(('["fx', parents_lus.HEAD)) or tl_data.bone_of(p) or p == temps_video.PATH and dossier.is_ctl(o):
            continue
        if tl_data.value(o, p) is not None or p in known(o):
            (inside if p in move else out).extend((p, ci) for ci in parts(o, p))
    if full:
        out += [(GR_ROW + "TR", None)] + ([] if "TR" in shut else inside)
    if parents_lus.on(o):                               # « Parents », puis une ligne par parent
        L = [p for p in parents_lus.paths(o) if p in S]
        if L or T().is_unfolded(o):
            out += [(MP_ROW, None)] + [(p, None) for p in L]
    order = {p: n for n, p in enumerate(fx_pile.paths(o))} if mine else {}
    if full:
        out.append((GR_ROW + "FX", None))
    for i, kind, _on in () if full and "FX" in shut else stack:
        L = sorted((p for p in mine if p.startswith(f'["fx{i}_') and fx_pile.spec(o, p)), key=lambda p: order.get(p, 999))
        if L or S and not fx_pile.params(kind, o, i):        # un effet sans réglage montre au moins son nom
            out.append((f"{FX_ROW}{i}", None))
            if kind in fx_groupes.GROUPS and f"FX{i}" not in shut:
                out += grouped(i, kind, [p for p in L if p in order], shut)
                continue
            out += [(p, None) for p in L] if f"FX{i}" not in shut else []
    if o.type == "ARMATURE" and o.ak_os_ouvert:
        out.append((ROW_BONES, None))
        for b, d in tl_data.bones(o) if o.ak_os_liste else ():
            out.append((ROW_BONE + b.name, d))
            out += [(p, ci) for p in T().bone_shown(o, b.name) if tl_data.value(o, p) is not None for ci in parts(o, p)]
    return out


def grouped(i, kind, L, shut):
    """Les réglages d'un effet long, sous le titre de leur groupe"""
    out, here = [], None
    for p in L:
        g = fx_groupes.WHERE[kind, p[4:-2].partition("_")[2]]
        if g != here:
            out.append((f"{GP_ROW}{i}:{g}", None))
            here = g
        if not fx_groupes.folded(shut, i, g):
            out.append((p, None))
    return out


def known(o):
    """Les lignes du kit qui ne sont pas des propriétés de Blender : tracé, texte source, son…"""
    return set(T().base_props(o))


def _mattes(o):
    """À partir de deux caches, chacun a sa ligne ; un seul tient sur celle du calque. Puis ses masques, chacun avec ceux de ses réglages qu'on a ouverts"""
    if not len(o.ak_mattes):
        return []
    P, D = caches.plain(o), caches.drawn(o)
    out = [(f"{MT_ROW}{i}", None) for i, _q in P] if len(P) > 1 else []
    if len(D) > 1:
        out.append((GR_ROW + "MK", None))
        if "MK" in tl_data.plis(o):
            return out
    for i, q in D:
        S = T().shown(q.obj)
        out += [(f"{MT_ROW}{i}", None)] + [(p, None, q.obj) for p in masques.lines(q.obj) if p in S]
    return out


def _objets(context, k):
    """Les objets de la scène 3D, quand son calque est déplié, ou quand on cherche l'un d'eux"""
    s = context.space_data
    mot = s.dopesheet.filter_text.strip().lower() if s and s.type == "DOPESHEET_EDITOR" else ""
    L = decor_objets.lignes(context.scene, "" if mot in k.name.lower() else mot)
    return L if mot or k.get(decor_objets.OUVERT) else []


def rows(context, region):
    """(calques, sous-lignes, bas de la règle, hauteur d'une ligne)
    un calque = (rang, objet, bas, haut) ; une sous-ligne = (objet ou dossier, propriété, bas, haut, composante ou retrait)"""
    scene, h = context.scene, px(ROW)
    y, main, subs, rank = marker_band(region)[0] + scene.ak_defile, [], [], 0
    flat = scene.ak_2d
    depth.clear()
    relate(scene)

    def add(o, p, more, tall=0):
        nonlocal y
        tall = max(h, round(tall))
        subs.append((o, p, y - tall, y, more))
        y -= tall

    def more_under(o, p):
        for f in below:
            for line, tall in f(context, o, p):
                add(o, line, None, tall)

    def under(o, L):
        more_under(o, None)
        for i, (p, more, *other) in enumerate(L):       # other : la forme d'un masque, quand la ligne règle celle-ci
            add(*(other or [o]), p, more)
            if i + 1 == len(L) or L[i + 1][0] != p:     # après la dernière dimension d'une propriété séparée
                more_under(*(other or [o]), p)
    for kind, x, d, seen in tree_rows(context):
        if kind == "COLL":
            if not seen:
                continue
            subs.append((x, ROW_FOLDER, y - h, y, d))
            y -= h
            k = dossier.ctl(x)
            if k and "ak_remap" in k and temps_video.PATH in T().shown(k):      # comme dans After : le temps d'abord, même replié
                add(k, temps_video.PATH, None)
                more_under(k, temps_video.PATH)
            if k and x.ak_ouvert:
                P = _props(k)                           # « Géométrie » ne se montre qu'une fois demandée : les calques du dossier d'abord
                under(k, _mattes(k) + ([(TR_ROW, None)] if P else []) + P)
            continue
        if seen:
            depth[x.name] = d
            main.append((rank, x, y - h, y))
            y -= h
            under(x, [] if flat and x.type == "GREASEPENCIL" else _mattes(x) + _props(x))
            if decor_marques.est(x):
                for q, ligne, d3 in _objets(context, x):
                    add(q, ligne, d3)
                    under(q, _props(q) if ligne.startswith(decor_objets.OBJ) else [])
        rank += 1
    return main, subs, region.height - px(RULER), h


def scroll(context, region, to):
    """Fait défiler la liste jusque-là, sans dépasser la dernière ligne"""
    main, subs, _top, h = T().rows(context, region)
    long = sum(r[3] - r[2] for r in main) + sum(r[3] - r[2] for r in subs) + h
    context.scene.ak_defile = int(max(0, min(to, long - marker_band(region)[0] + T().foot(region)[1])))


def row_at(rows, y_top, my):
    """La ligne sous cette hauteur, des calques comme des sous-lignes"""
    return next((r for r in rows if r[2] <= my < r[3]), None) if my < y_top else None


def key_at(context, mx, my):
    """(calque, propriété, composante, image) de la clé dessinée sous ce point, ou None"""
    t, region = T(), context.region
    if my >= marker_band(region)[0] or my <= t.foot(region)[1]:
        return None
    _rows, subs, top, _h = t.rows(context, region)
    s = row_at(subs, top, my)
    if s is None or s[1].startswith("\x00"):
        return None
    near = min((abs(x_of(region, f, late(s[0], s[1])) - mx), f) for f, _on in t.key_marks(s[0], s[1], s[4])) if t.key_marks(s[0], s[1], s[4]) else None
    return (s[0], s[1], s[4], near[1]) if near and near[0] <= px(KEY_GRAB) else None
