"""La barre du bas des viewers en plus, comme sous la compo : zoom, résolution, transparence, repères, couches, exposition, vue 3D. Chaque viewer a ses réglages à lui : rien ne change dans la compo ni dans les rendus."""
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from . import apercu_cles, apercu_garde, apercu_image, apercu_lecture, apercu_peint, comp, gfx, tc, viewer, voir, vues3d, vues3d_calques

SURES = .05, .1                                         # les zones de sécurité : action, titre
CLAIR, BLEU = (1, 1, 1, .45), (.4, .6, 1, .5)


def ton(c):
    """La surcouche de cet éditeur est encore passée en gamma 2,2 par Blender : on l'enlève d'avance"""
    return (*(q ** 2.2 for q in c[:3]), c[3])


# ---------------------------------------------------------------- l'image
def _place(v, cadre, r):
    """Où poser l'image gardée : une vue 3D remplissait tout le viewer, au cadrage où elle a été prise"""
    x, y, w, h = cadre
    if v.fait[3] is None:
        return x, y, x + w, y + h
    bx, by, bw, _bh = v.fait[3][2]
    k = w / bw
    return x - bx * k, y - by * k, x + (r.width - bx) * k, y + (r.height - by) * k


def gardee(v, s):
    """L'image de l'aperçu en mémoire, quand la tête de lecture est ailleurs que ce viewer : on la tire, ou il n'a pas encore rattrapé. Rien à calculer. None : la sienne"""
    f = apercu_lecture.tete(s)
    if v.fait[1] == f or v.vue != "CAMERA" or v.vide() or s != voir.ouverte():
        return None
    if apercu_lecture.image() is not None:              # la vue la montre déjà : la même
        return apercu_lecture._lit["tex"]
    k = (apercu_cles.derniere(s) or {}).get(f)
    return apercu_garde.RESERVE.prend(k) if k in apercu_garde.RESERVE else None


def peint(v, s, r):
    """L'image du viewer, avec sa couche, son exposition et son damier, puis ses repères"""
    cadre, tex = voir.cadre(v, s, r), gardee(v, s) or v.tex
    b, ch = _place(v, cadre, r), [q[0] for q in viewer.CHANNELS].index(v.couche)
    if ch or v.expo or v.damier:
        viewer._paint(tex, [(p, p) for p in ((0, 0), (1, 0), (1, 1), (0, 1))], b, [ch, 2 ** v.expo, float(v.damier), 0])
    elif (tex.width, tex.height) == (b[2] - b[0], b[3] - b[1]):
        apercu_image.montre(tex, (b[0], b[1], tex.width, tex.height))
    else:
        apercu_peint._etire(tex, b)
    p = gfx.Pen()
    if v.vue == "CAMERA":
        _reperes(p, v, s, cadre)
    else:
        _volume(p, v, s, r)
    p.flush()


def _reperes(p, v, s, cadre):
    x, y, w, h = cadre
    k = w / s.render.resolution_x
    if "grid" in v.reperes and k * s.ak_flot.step > 4:
        pas = k * s.ak_flot.step
        for i in range(1, int(w / pas) + 1):
            p.rect(x + i * pas, y, x + i * pas + 1, y + h, ton(BLEU))
        for i in range(1, int(h / pas) + 1):
            p.rect(x, y + h - i * pas, x + w, y + h - i * pas + 1, ton(BLEU))
    if "safe" in v.reperes:
        for q in SURES:
            p.line([(x + w * a, y + h * b) for a, b in ((q, q), (1 - q, q), (1 - q, 1 - q), (q, 1 - q))], ton(CLAIR), closed=True)
    for q in ((1 / 3, 2 / 3) if "thirds" in v.reperes else ()) + ((.5,) if "center" in v.reperes else ()):
        p.rect(x + w * q, y, x + w * q + 1, y + h, ton(CLAIR))
        p.rect(x, y + h * q, x + w, y + h * q + 1, ton(CLAIR))


def _volume(p, v, s, r):
    """Dans une vue 3D : le contour des calques, le cadre de la compo, et ce que la caméra voit"""
    vue, proj = voir.regard(v, s, r)
    m = proj @ vue
    vues3d_calques.contours(p, vues3d_calques.releve(s) if s == voir.ouverte() else v.calques, m, (r.width, r.height), ton)
    x, y = (q / 2 for q in comp.size_units(s))
    F = [vues3d.ecran(m, q, (r.width, r.height)) for q in ((-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0))]
    if None not in F:
        p.line(F, ton(CLAIR), closed=True)
    c = s.camera
    if c is None or c.data.type != "PERSP":
        return
    oeil = vues3d.ecran(m, c.matrix_world.translation, (r.width, r.height))
    loin = max(1e-3, abs(c.matrix_world.translation.z))
    V = [q * (loin / max(1e-6, -q.z)) for q in c.data.view_frame(scene=s)]
    C = [vues3d.ecran(m, c.matrix_world.normalized() @ q, (r.width, r.height)) for q in V]
    if oeil and None not in C:
        p.line(C, ton(BLEU), closed=True)
        for q in C:
            p.line((oeil, q), ton(BLEU))
        p.dot(*oeil, 4, ton((*BLEU[:3], 1)))


# ---------------------------------------------------------------- la barre
def _op(l, do, k, v="", **q):
    o = l.operator("nemo_kit.voir_regle", **q)
    o.do, o.nom, o.valeur = do, k, v
    return o


def barre(self, context):
    """De gauche à droite, comme sous la compo"""
    from .tools import icon
    k, l = voir.nom_de(context.area), self.layout
    v, s = voir.viewer(k), voir.compo(k)
    if s is None:
        return
    reg = next(q for q in context.area.regions if q.type == "WINDOW")
    place = viewer.largeur(context)
    r = l.row()
    r.ui_units_x = 3.6 if place >= 14 else 2.8
    r.menu("AK_MT_voir_zoom", text=f"{voir.echelle(v, s, reg) * 100:.0f} %", translate=False)
    if place >= 14:
        r = l.row()
        viewer.menu_res(r, "AK_MT_voir_res", v.res, 5.4, place < 32)
        r = l.row()
        viewer.menu_vue(r, v.vue, place < 32)
    if place < 24:                                      # à l'étroit, le reste passe dans un menu : rien n'est coupé
        l.menu("AK_MT_voir_plus", text="", icon="THREE_DOTS")
    else:
        _reglages(l, context, k, v, icon)
    if place < 9:                                       # tout petit : le temps ne tiendrait pas entier
        return
    l.separator_spacer()
    vu = v.fait and v.fait[0] == s.session_uid
    l.label(text=tc.show(s, v.fait[1] if vu and not gardee(v, s) else apercu_lecture.tete(s)), translate=False)


def _reglages(l, context, k, v, icon):
    r = l.row(align=True)
    _op(r, "ALPHA", k, text="", icon_value=icon("v_alpha"), depress=v.damier)
    r.menu("AK_MT_voir_reperes", text="", icon_value=icon("v_guides"))
    r = l.row(align=True)
    r.menu("AK_MT_voir_couches", text="", icon_value=icon(next(q[2] for q in viewer.CHANNELS if q[0] == v.couche)))
    _op(r, "EXPO0", k, text="", icon_value=icon("v_expo"), depress=bool(v.expo))
    q = r.row()
    q.ui_units_x = 3
    q.prop(context.window_manager, "ak_voir_expo", text="")


def _coche(on):
    return "CHECKMARK" if on else "BLANK1"


def _zoom(l, k, v):
    _op(l, "ZOOM", k, text="Adapter à la fenêtre")
    l.separator()
    for z in (25, 50, 100, 200, 400):
        _op(l, "ZOOM", k, str(z), text=f"{z} %", translate=False)


def _res(l, k, v):
    for i, n in viewer.RES:
        _op(l, "RES", k, i, text=n, icon=_coche(v.res == i))


def _guides(l, k, v):
    for i, n in viewer.GUIDES:
        _op(l, "GUIDE", k, i, text=n, icon="CHECKBOX_HLT" if i in v.reperes else "CHECKBOX_DEHLT")


def _couches(l, k, v):
    from .tools import icon
    for i, n, d in viewer.CHANNELS:
        _op(l, "COUCHE", k, i, text=n, icon_value=icon(d))


def _plus(l, k, v):
    from .tools import icon
    l.menu("AK_MT_voir_res")
    l.menu("AK_MT_vues3d")
    l.separator()
    _op(l, "ALPHA", k, text="Grille de transparence", icon="CHECKBOX_HLT" if v.damier else "CHECKBOX_DEHLT")
    l.menu("AK_MT_voir_reperes", icon_value=icon("v_guides"))
    l.menu("AK_MT_voir_couches", icon_value=icon(next(q[2] for q in viewer.CHANNELS if q[0] == v.couche)))
    l.separator()
    l.prop(bpy.context.window_manager, "ak_voir_expo", text="Exposition")
    _op(l, "EXPO0", k, text="Remettre l'exposition à zéro")


def _menu(name, titre, corps):
    def draw(self, context):
        k = voir.nom_de(context.area)
        if k:
            corps(self.layout, k, voir.viewer(k))
    return type(name, (bpy.types.Menu,), {"bl_idname": name, "bl_label": titre, "draw": draw})


MENUS = [_menu("AK_MT_voir_zoom", "Zoom du viewer", _zoom), _menu("AK_MT_voir_res", "Résolution", _res), _menu("AK_MT_voir_reperes", "Grilles et repères", _guides), _menu("AK_MT_voir_couches", "Couches", _couches), _menu("AK_MT_voir_plus", "Autres réglages", _plus)]
DIT = {"ZOOM": "Zoom de ce viewer", "RES": "Résolution de ce viewer : plus basse, plus fluide. Le rendu final ne change pas", "ALPHA": "Grille de transparence : montrer ce qui est vide", "GUIDE": "Grilles et repères",
       "COUCHE": "Afficher une seule couche", "EXPO0": "Remettre l'exposition à zéro"}


def redessine(k):
    for n, _w, a, _r in voir.zones():
        if n == k:
            a.tag_redraw()


class AK_OT_voir_regle(bpy.types.Operator):
    "Réglage de l'affichage d'un viewer"
    bl_idname = "nemo_kit.voir_regle"
    bl_label = "Affichage du viewer"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in DIT], options={"SKIP_SAVE"})
    nom: StringProperty(options={"SKIP_SAVE"})
    valeur: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return DIT.get(p.do, "")

    def execute(self, context):
        k, x = self.nom or voir.nom_de(context.area), self.valeur
        r = next((r for n, _w, _a, r in voir.zones() if n == k), None)
        s = voir.compo(k) if r else None
        if s is None:
            return {"CANCELLED"}
        v = voir.viewer(k)
        if self.do == "ZOOM" and x:
            voir.zoome(v, s, r, float(x) / 100)
        elif self.do == "ZOOM":
            v.zoom, v.centre = None, (0.0, 0.0)
        elif self.do == "RES":
            v.res = x
        elif self.do == "ALPHA":
            v.damier = not v.damier
        elif self.do == "GUIDE":
            v.reperes ^= {x}
        elif self.do == "COUCHE":
            v.couche = x
        else:
            v.expo = 0.0
        voir.note()
        redessine(k)
        return {"FINISHED"}


def _expo(_wm):
    k = voir.nom_de(bpy.context.area)
    return voir.viewer(k).expo if k else 0.0


def _expose(_wm, x):
    k = voir.nom_de(bpy.context.area)
    if k:
        voir.viewer(k).expo = x
        redessine(k)


classes = *MENUS, AK_OT_voir_regle


def register():
    bpy.types.WindowManager.ak_voir_expo = FloatProperty(name="Exposition", description="Éclaircir ou assombrir l'affichage de ce viewer, en diaphragmes. Le rendu ne change pas", min=-10, max=10, step=10, precision=1,
                                                         get=_expo, set=_expose, options={"SKIP_SAVE"})
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_voir_expo
