"""Les lignes des objets d'une scène 3D dans la timeline : leur dessin, le survol, les clics et le clic droit. Ce qu'elles montrent est dit dans decor_objets.py"""
import bpy
from bpy.props import EnumProperty
from . import decor_duree, decor_objets as objets, tl_places
from .decor_marques import MARQUE, ailleurs, du
from .gfx import fit, icon
from .liste_calque import INDENT, glow, switch, type_icon
from .reperes import T
from .style import ACCENT, KEY, PANEL, TEXT, rgb
from .teinte_dossier import folder_tint
from .tl_ops_base import UNDO


def _anime(o):
    """L'objet a des clés à lui"""
    return any(getattr(b, "animation_data", None) and b.animation_data.action for b in (o, o.data if o.type in objets.SIENNES else None))


def _choisi(L, o):
    """Un calque choisi éteint le choix des objets 3D"""
    if "pris3d" not in L.__dict__:
        L.pris3d = {q.session_uid for q in objets.pris(L.sc)}
    return o.session_uid in L.pris3d


def _deplie(k, x):
    """Le triangle est-il ouvert ?"""
    return objets._cle(x) in objets.deplies(k) or isinstance(x, bpy.types.Object) and T().is_unfolded(x)


def ligne(L, x, path, y0, y1, d):
    """La ligne d'un objet ou d'un dossier de la scène 3D"""
    p, u, c, dx = L.p, L.u, L.c, INDENT * min((d or 0) + 1, 8)
    cy, ty, col, non = (y0 + y1) / 2, (y0 + y1) / 2 - u(4), path.startswith(objets.COL), objets.eteint(x)
    p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(PANEL), u(5))
    if not col and _choisi(L, x):
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .34), u(5))
    over = glow(L, x, y0, y1, path, d)
    switch(L, "EYE", u(tl_places.EYE), cy, u(6), not non, L.white, over)
    p.rect(u(tl_places.TYPE), y0, u(tl_places.TYPE) + 1, y1, rgb(TEXT, .12))
    teinte = (folder_tint(x, rgb(KEY)[:3]) if col else T().tint_of(x)) + (1,)
    p.dot(u(tl_places.LABEL), cy, u(3.5), teinte)
    icon(p, "OPEN" if _deplie(du(L.sc), x) else "SHUT", u(tl_places.TWIRL), cy, u(7), L.dim, u(1.4))
    icon(p, "FOLDER" if col else type_icon(x), u(tl_places.TYPE + dx), cy, u(6), teinte if col else L.dim if non else L.white, u(1.2))
    fin = c["parent"] - u(4) if c["pw"] else L.w                # rien d'autre sur cette ligne : le nom prend la place
    if not col and _anime(x):                           # il bouge : on le voit sans l'ouvrir
        fin -= u(15)
        icon(p, "WATCH", fin + u(6), cy, u(5), rgb(ACCENT), u(1.1))
    L.say(u(tl_places.NAME + dx), ty, fit(x.name, L.s, fin - u(tl_places.NAME + dx + 6)), L.s, L.dim if non else L.white)
    if not col and c["pw"] and x.parent:
        L.say(c["parent"] + u(24), ty, fit(x.parent.name, u(10), c["pw"] - u(32)), u(10), L.dim)


def barre(p, sc, x, path, y0, y1, px, u):
    """Dans la zone des barres : l'objet dure autant que la scène 3D, tant qu'on n'a pas tiré les bouts de sa barre"""
    k = du(sc)
    if k is None or path.startswith(objets.COL):
        return
    a, b = decor_duree.montree(sc, x)
    p.rect(px(a), y0 + u(6), px(b + 1), y1 - u(6), T().tint_of(x) + (.12 if objets.eteint(x) else .32,), u(4))


def cases(mx, u):
    """La case d'une de ces lignes sous la souris"""
    return next(((n, x - u(8), x + u(8)) for n, x in (("EYE", u(tl_places.EYE)), ("TWIRL", u(tl_places.TWIRL))) if abs(mx - x) <= u(8)), None)


def clic(context, event, x, path, mx, u):
    """Œil, triangle, ou le choix de l'objet. Un double-clic l'ouvre dans sa scène"""
    c, case = context.scene, (cases(mx, u) or ("",))[0]
    k, col = du(c), path.startswith(objets.COL)
    if case == "EYE":
        objets.oeil(c, x)
    elif case == "TWIRL" or col:
        oui = not _deplie(k, x)
        objets.deplie(k, x, oui and path.endswith("+"))
        if not col and not (oui and (event.ctrl or event.oskey)):          # avec Cmd (Ctrl) : ses enfants, sans ses propriétés
            objets.montre(x, objets.proprietes(x) if oui else ())
    elif event.value == "DOUBLE_CLICK":
        bpy.ops.nemo_kit.decor_objet("INVOKE_DEFAULT", do="OPEN")
    else:
        if not event.shift:
            T().drop_keys(context)
        choisir(context, x, event.shift or event.ctrl or event.oskey)


def choisir(context, o, plus=False):
    if plus and o in objets.pris(context.scene):        # le même encore : il s'enlève
        o.select_set(False, view_layer=objets.scene3d(context.scene).view_layers[0])
        return
    P = objets.pris(context.scene) if plus else []
    T().pick(context, [], extend=False)
    objets.choisir(context.scene, [*P, o])


def amene(context, o):
    """Un objet pris dans l'image : sa ligne se déplie, et la liste défile jusqu'à elle"""
    c = context.scene
    objets.jusqua(c, o)
    for a in context.screen.areas:
        r = next((r for r in a.regions if r.type == "CHANNELS" and r.width > 1), None)
        if a.type != "DOPESHEET_EDITOR" or r is None:
            continue
        with context.temp_override(area=a, region=r):
            _main, subs, haut, h = T().rows(bpy.context, r)
            q = next((s for s in subs if s[0] == o and s[1].startswith(objets.OBJ)), None)
            if q and not (T().foot(r)[1] < q[2] and q[3] <= haut):
                T().scroll(bpy.context, r, c.ak_defile + (haut - h) - q[3])


def menu(context, x, path):
    if path.startswith(objets.OBJ) and x not in objets.pris(context.scene):
        choisir(context, x)
        T().redraw()
    bpy.ops.wm.call_menu(name="AK_MT_decor_objet")


class AK_OT_decor_objet(bpy.types.Operator):
    "Les objets de la scène 3D, dans la timeline"
    bl_idname, bl_label, bl_options = "nemo_kit.decor_objet", "Objets de la scène 3D", UNDO
    do: EnumProperty(items=[
        ("SHOW", "Montrer les objets", "Déplie la scène 3D : chaque objet a sa ligne, ses propriétés et ses clés"),
        ("ANIM", "Montrer ce qui est animé", "Déplie les objets qui ont des clés, et rien d'autre"),
        ("SHUT", "Replier tous les objets", "Garde les lignes des objets, sans leurs propriétés"),
        ("OPEN", "Ouvrir dans la scène 3D", "Passe dans la scène 3D, cet objet choisi, pour le modeler ou le peindre. La compo suit")])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return MARQUE in context.scene and objets.scene3d(context.scene) is not None and du(context.scene) is not None

    def execute(self, context):
        c = context.scene
        k = du(c)
        if self.do == "OPEN":
            return bpy.ops.nemo_kit.decor(do="OPEN")
        if self.do == "SHOW":
            objets.ouvre(k)
            objets.lignes(c)                            # un script peut les choisir tout de suite, avant que la timeline se redessine
        elif self.do == "SHUT":
            k[objets.DEPLIES] = ""
            for o in objets.scene3d(c).objects:
                if ailleurs(o):
                    T().show(o, ())
        elif not objets.revele(c):
            self.report({"INFO"}, "Aucun objet de cette scène n'a de clés")
        T().redraw()
        return {"FINISHED"}


class AK_MT_decor_objet(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_decor_objet", "Objet 3D"

    def draw(self, context):
        for do, nom, i in (("OPEN", "Ouvrir dans la scène 3D", "SCENE_DATA"), ("ANIM", "Montrer ce qui est animé", "KEYFRAME_HLT"), ("SHUT", "Replier tous les objets", "TRIA_RIGHT")):
            self.layout.operator("nemo_kit.decor_objet", text=nom, icon=i).do = do
        if any(decor_duree.duree(o) for o in objets.pris(context.scene)):
            self.layout.separator()
            self.layout.operator("nemo_kit.decor_duree", text="Durer autant que la scène 3D", icon="ARROW_LEFTRIGHT").do = "TOUT"


classes = (AK_OT_decor_objet, AK_MT_decor_objet)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
