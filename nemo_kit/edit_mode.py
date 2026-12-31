"""Le mode Edit : un bac à sable infini à la place de la timeline, où l'on étale ses éléments et où l'on ouvre un montage pour le monter.
La zone de la timeline devient un éditeur de nœuds vide, sur lequel on dessine tout ; en sortant, elle redevient la timeline."""
import time
import bpy
from bpy.app.handlers import persistent
from . import edit_clips as ec, edit_film, edit_range as er, panes, reperes
from .edit_place import GOUTTIERE, Place, Vue
from .edit_plan import trouve

ARBRE = "ak_bac"
vue = Vue()
sel = []                                                # ce qui est choisi dans le plan ou dans un montage : des numéros, et (« clip », numéro du montage, nom de l'objet)
E = {"outil": "V", "aimant": True, "survol": None, "geste": None, "trait": None, "dit": "", "dernier": None, "piocher": None, "vu": False, "trou": None, "conseil": None, "souris": None}


class AK_BacASable(bpy.types.NodeTree):
    "Le bac à sable du mode Edit"
    bl_idname, bl_label, bl_icon = ARBRE, "Edit", "SEQUENCE"

    @classmethod
    def poll(cls, _context):
        return False                                    # on y entre par le bouton Edit, pas par le menu des éditeurs


# ---------------------------------------------------------------- où l'on est
def on(context=None):
    wm = (context or bpy.context).window_manager
    return bool(wm and getattr(wm, "ak_edit", False))


def ici(a):
    """Cette zone est-elle le bac à sable ?"""
    return a is not None and a.type == "NODE_EDITOR" and a.spaces.active.tree_type == ARBRE


def zone(context=None):
    """(fenêtre, zone, région) du bac à sable, ou None"""
    for w in (context or bpy.context).window_manager.windows:
        for a in w.screen.areas:
            if ici(a):
                return w, a, next(r for r in a.regions if r.type == "WINDOW")
    return None


def redessine():
    q = zone()
    if q:
        q[1].tag_redraw()


def u():
    return bpy.context.preferences.system.ui_scale


# ---------------------------------------------------------------- les montages
def scene_de(i):
    """La compo de ce montage, ou de cette zone"""
    x = er.cible(i) if i else None
    return x if isinstance(x, bpy.types.Scene) else None


def montage(i):
    s = scene_de(i)
    return ec.lis(s) if s else None


def place(p, i):
    """Où est ce montage à l'écran"""
    o, m = trouve(p.d, i), montage(i)
    return Place(vue, p.rect(o), m.pistes, vue.ouvert == i) if o and m else None


def tete(i):
    """L'heure à montrer dans ce montage : la sienne, ou celle du film qui passe par lui"""
    s, m = bpy.context.scene, montage(i)
    if m is None:
        return None
    if m.scene == s.name:
        return m.temps(s.frame_current)
    for c in ec.lis(s).clips if s.get(er.FILM) else ():
        if c.genre == "COMP" and c.k and c.k.get(edit_film.POSE) == i and c.a <= s.frame_current <= c.b:
            return (s.frame_current - c.a) / ec.lis(s).ips
    return None


def montre(context, i, t=None):
    """Montre ce montage dans la vue, à cette seconde"""
    s = scene_de(i)
    if s is None:
        return None
    if context.window.scene != s:
        old = tete(i) if t is None else t
        from .comp_layer import settle
        settle(s)
        context.window.scene = s
        t = old
    if t is not None:
        f = ec.lis(s).image(max(0, t))
        if f != s.frame_current:
            s.frame_set(f)
    return s


def clips_choisis():
    """[(montage, plan)] choisis"""
    out = []
    for q in sel:
        if q[0] == "clip":
            m = montage(q[1])
            c = m and m.clip(q[2])
            if c:
                out.append((q[1], c))
    return out


def choisit(L):
    sel[:] = L
    redessine()


# ---------------------------------------------------------------- le regard
def _tic():
    encore = vue.avance(time.monotonic())
    redessine()
    return 1 / 60 if encore else None


def anime():
    if not bpy.app.timers.is_registered(_tic):
        bpy.app.timers.register(_tic)


def va(x, y, k, e, fin=None):
    vue.va(x, y, k, e, time.monotonic(), fin)
    anime()


def tout_voir():
    r = er.mesure().tout()
    if vue.ouvert:
        ajuste(vue.ouvert)
        redessine()
    elif r:
        va(*vue.cadre(r, .94), 0)


def ajuste(i):
    """Le montage ouvert tient tout entier en largeur"""
    m = montage(i)
    vue.pps, vue.t0, vue.sy = (vue.W - GOUTTIERE - 50) / max(m.duree if m else 0, 3), 0.0, 0.0


def entre(context, i):
    """Ouvre un montage, ou le film d'une zone, en grand"""
    p = er.mesure()
    o = trouve(p.d, i)
    if o is None or vue.ouvert == i:
        return
    if i[0] == "z" and scene_de(i) is None:
        edit_film.accorde(p)
        er.ecris()
        if scene_de(i) is None:
            return
    E.update(dit="", outil="V", conseil=None, trou=None)
    if vue.ouvert is None:
        vue.avant = vue.x, vue.y, vue.k
    else:
        vue.x, vue.y, vue.k = vue.avant
    vue.ouvert, vue.e, E["piocher"], sel[:] = i, 0.0, None, []
    if i[0] == "e":
        E["dernier"] = i
    montre(context, i)
    ajuste(i)
    r = p.rect(o)
    va(r[0], r[1], vue.W / r[2], 1)


def sort_du_montage(cadre=None):
    """Revient au plan, là où on l'avait laissé, ou autour du montage s'il n'y est plus visible"""
    if vue.ouvert is None:
        return
    p, i = er.mesure(), vue.ouvert
    o = trouve(p.d, i)
    E.update(outil="V", conseil=None, trou=None)

    def fin():
        vue.ouvert = None
        redessine()
    if o is None:
        vue.e = 0
        return fin()
    r, a = p.rect(o), cadre or vue.avant
    if a:
        x, y = (r[0] - a[0]) * a[2], (r[1] - a[1]) * a[2]
        if r[2] * a[2] > vue.W * .8 or x + r[2] * a[2] < 40 or x > vue.W - 40 or y + r[3] * a[2] < 20 or y > vue.H - 20:
            a = None
    va(*(a or vue.cadre((r[0] - r[2] * .35, r[1] - r[3] * .6, r[2] * 1.7, r[3] * 2.2))), 0, fin)


def zoome(context, f, x, y):
    """Grossit autour de ce point. Passé la taille de l'écran, un montage s'ouvre ; dézoomé, il se referme"""
    if vue.vise:
        return
    if vue.ouvert:
        p = er.mesure()
        L, m = place(p, vue.ouvert), montage(vue.ouvert)
        t, tient = L.t(x), (vue.W - L.g - 50) / max(m.duree, 3)
        if f < 1 and vue.pps * f < tient * .75:
            return sort_du_montage()
        vue.pps = max(2, min(900, vue.pps * f))
        vue.t0 = max(0, t - (x - L.g) / vue.pps)
        return redessine()
    X, Y = vue.plan(x, y)
    vue.k = max(.12, min(8, vue.k * f))
    vue.x, vue.y = X - x / vue.k, Y - y / vue.k
    if f > 1:
        p = er.mesure()
        for e in p.d["edits"]:
            r = vue.ecran(p.rect(e))
            if r[0] < x < r[0] + r[2] and r[1] - 20 < y < r[1] + r[3] and (r[2] > vue.W * .8 or r[3] > vue.H * .72):
                return entre(context, e["id"])
    redessine()


# ---------------------------------------------------------------- entrer, sortir
def _zones(vers, de, bon):
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == de and bon(a):
                with bpy.context.temp_override(window=w, screen=w.screen, area=a):
                    if vers == "NODE_EDITOR":
                        a.type = vers
                        sp = a.spaces.active
                        sp.tree_type = ARBRE
                        sp.show_region_ui = sp.show_region_toolbar = False
                        sp.show_region_header = True
                        sp.overlay.show_context_path = False
                        w.screen.use_play_node_editors = True
                    else:
                        a.type = vers
                return a
    return None


def entre_mode(context):
    if on(context):
        return
    if context.scene.ak_2d:
        bpy.ops.nemo_kit.mode2d(on=False)
    er.oublie()
    ec.sale()
    d = er.depart(context)
    context.window_manager.ak_edit = True
    _zones("NODE_EDITOR", "DOPESHEET_EDITOR", lambda a: not reperes.a_blender(a.spaces.active))
    panes.mode_edit(True)
    i = next((e["id"] for e in d["edits"] if er.cible(e["id"]) == context.scene), None)
    E.update(vu=False, dernier=i, survol=None, geste=None, piocher=None, souris=None)
    vue.ouvert, vue.e, vue.vise, sel[:] = None, 0.0, None, []


def quitte(context=None):
    """Rend la timeline"""
    context = context or bpy.context
    if not on(context):
        return
    context.window_manager.ak_edit = False
    vue.vise = None
    _zones("DOPESHEET_EDITOR", "NODE_EDITOR", ici)
    panes.mode_edit(False)


def dans_motion(context, s):
    """Quitte Edit et montre cette compo dans Motion"""
    if s is None:
        return
    from .comp_layer import settle
    quitte(context)
    settle(s)
    context.window.scene = s


def ouvre_media(context, x):
    """Double-clic : un montage du plan s'ouvre ici, une autre compo dans Motion, un média dans la visionneuse"""
    if isinstance(x, bpy.types.Scene):
        i = next((e["id"] for e in er.lis()["edits"] if er.cible(e["id"]) == x), None)
        if i:
            entre(context, i)
        elif x.get("ak_compo"):
            dans_motion(context, x)
    elif isinstance(x, bpy.types.Image) and bpy.ops.nemo_kit.preview_media.poll():
        bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", key="M:" + er.chemin(x))


class AK_OT_edit(bpy.types.Operator):
    "Monter : un bac à sable infini où étaler ses éléments, relier ses montages et les ouvrir"
    bl_idname = "nemo_kit.edit"
    bl_label = "Edit"

    def execute(self, context):
        w = reperes.space()
        if w and context.window.workspace != w:
            context.window.workspace = w
        if not reperes.in_comp(context.window.scene):
            s = next((q for q in bpy.data.scenes if reperes.in_comp(q)), None)
            if s is None:
                return {"CANCELLED"}
            context.window.scene = s
        entre_mode(context)
        return {"FINISHED"}


# ---------------------------------------------------------------- ce qui change ailleurs
@persistent
def _bouge(*_a):
    if E["geste"] is None or E["geste"]["k"] in {"asset", "effet", "projet"}:
        ec.sale()


@persistent
def _annule(*_a):
    er.oublie()
    ec.sale()
    if on():
        d = er.lis()
        if vue.ouvert and (trouve(d, vue.ouvert) is None or scene_de(vue.ouvert) is None):
            vue.ouvert, vue.e = None, 0.0
        redessine()


@persistent
def _avant(*_a):
    er.garde()


@persistent
def _ouvert(*_a):
    """Un projet enregistré dans Edit se rouvre sur la timeline"""
    er.oublie()
    ec.sale()
    vue.ouvert, vue.e, vue.vise, sel[:] = None, 0.0, None, []
    E.update(vu=False, dernier=None, survol=None, geste=None)
    if bpy.context.window_manager:
        bpy.context.window_manager.ak_edit = False
        _zones("DOPESHEET_EDITOR", "NODE_EDITOR", ici)
        panes.mode_edit(False)


HOOKS = (("depsgraph_update_post", _bouge), ("undo_post", _annule), ("redo_post", _annule), ("load_post", _ouvert), ("save_pre", _avant))


def register():
    bpy.types.WindowManager.ak_edit = bpy.props.BoolProperty(options={"SKIP_SAVE"})
    bpy.utils.register_class(AK_BacASable)
    bpy.utils.register_class(AK_OT_edit)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    from .keybar import quitting
    if not quitting():
        quitte()
    for h, f in HOOKS:
        L = getattr(bpy.app.handlers, h)
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_tic):
        bpy.app.timers.unregister(_tic)
    bpy.utils.unregister_class(AK_OT_edit)
    bpy.utils.unregister_class(AK_BacASable)
    del bpy.types.WindowManager.ak_edit
