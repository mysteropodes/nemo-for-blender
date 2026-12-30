"""« Colorier la suite » : colorier un dessin avec le pot, puis un clic colorie les autres. Les zones qui laissent un doute portent un repère dans la vue,
et deux flèches y mènent l'une après l'autre."""
import bpy
from bpy.props import EnumProperty, PointerProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import anim2d, bucket, cases, coloriage, couleur, progres_vue
from .gfx import Pen, text
from .reperes import T, comp_view, in_comp, partout, voisine

ORANGE = (1, .62, .15, 1)
_etat, _poignee = {}, None                              # pendant le calcul : la région et la part faite ; après : le travail à écrire


class Coloriage(bpy.types.PropertyGroup):
    modele: PointerProperty(name="Modèle", description="Le calque de dessin déjà colorié qui donne ses couleurs : la fiche couleur d'un personnage, par exemple, avec une ou plusieurs poses. Vide : le dessin affiché de ce calque", type=bpy.types.Object, poll=coloriage.fiche_ok)


def vises(context, o, f):
    """Les images à colorier : les cases choisies, sinon toute la suite, intervalles compris"""
    a, b = cases.range_of(context)
    ks = sorted(anim2d.keys(o))
    return [k for k in ks if a <= k <= b] if a != b else ks


def dit(s, *v):
    return bpy.app.translations.pgettext_rpt(s).format(*v)


def bilan(op, r):
    n, d = r
    if d:
        op.report({"INFO"}, dit("{0} dessins coloriés, {1} zones à vérifier : les repères orange les montrent", n, d))
    else:
        op.report({"INFO"}, dit("{0} dessins coloriés", n))


class AK_OT_coloriage(bpy.types.Operator):
    "Les couleurs de ce dessin, ou du modèle choisi, passent à tous les autres, même refaits à la main ou bougés. Cases choisies : à elles seules. Ce que tu as colorié toi-même ne change pas"
    bl_idname = "nemo_kit.coloriage"
    bl_label = "Colorier la suite"
    bl_options = {"REGISTER"}                           # c'est AK_OT_coloriage_ecrit qui change les dessins, et qui s'annule

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.scene.ak_2d and coloriage.calque(context.object)[0] is not None and not _etat

    def travail(self, context):
        """Le travail à faire, ou None après avoir dit pourquoi"""
        o, _c = coloriage.calque(context.object)
        fiche = context.scene.ak_coloriage.modele
        fiche = fiche if fiche and fiche.users_scene and fiche != o and anim2d.drawn(fiche) else None
        f = anim2d.holder(anim2d.keys(o), context.scene.frame_current)
        mot = ""
        if o.hide_select:
            mot = "Ce calque est verrouillé"
        elif f is None and fiche is None:
            mot = "Aucun dessin sur cette image"
        else:
            t = coloriage.Travail(context, o, f, vises(context, o, f), fiche)
            if not t.fiches:
                mot = "Le modèle n'a pas encore de couleur" if fiche else "Colorie d'abord ce dessin avec le pot, puis relance"
            elif not t.vises and not t.meme:
                mot = "Il n'y a pas d'autre dessin à colorier"
        if mot:
            self.report({"WARNING"}, mot)
            return None
        return t

    def execute(self, context):
        t = self.travail(context)
        if t is None:
            return {"CANCELLED"}
        for _part in t.avance():
            pass
        _etat["fini"] = t
        return _ecrit()

    def invoke(self, context, event):
        if bpy.app.background:
            return self.execute(context)
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return self.execute(context)
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.coloriage("INVOKE_DEFAULT") if comp_view(bpy.context) else self.execute(context)
        t = self.travail(context)
        if t is None:
            return {"CANCELLED"}
        self.t, self.pas = t, t.avance()
        _etat.update(region=context.region.as_pointer(), part=0.0)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC" and event.value == "PRESS":
            self.ferme(context)
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"RUNNING_MODAL"}
        try:
            _etat["part"] = next(self.pas)
            redessine(context)
            return {"RUNNING_MODAL"}
        except StopIteration:
            pass
        except Exception:
            self.ferme(context)
            raise
        self.ferme(context)
        _etat["fini"] = self.t
        bpy.app.timers.register(lambda w=context.window: _pose(w), first_interval=.01)
        return {"FINISHED"}

    def ferme(self, context):
        self.pas.close()
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        redessine(context)

    def cancel(self, context):
        self.ferme(context)


def _ecrit():
    try:
        return bpy.ops.nemo_kit.coloriage_ecrit("EXEC_DEFAULT", True)
    finally:
        _etat.clear()


def _pose(fenetre):
    """Juste après : rien ne change pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            _ecrit()
    _etat.clear()


def redessine(context):
    for a in partout(context):
        a.tag_redraw()


class AK_OT_coloriage_ecrit(bpy.types.Operator):
    "Poser les couleurs qu'on vient de calculer"
    bl_idname = "nemo_kit.coloriage_ecrit"
    bl_label = "Colorier la suite"
    bl_options = {"INTERNAL", "UNDO"}

    def execute(self, context):
        t = _etat.get("fini")
        try:
            pret = t is not None and t.o.name in context.scene.objects and couleur.signs(t.o) == t.S
        except ReferenceError:                          # le calque a disparu entre-temps
            pret = False
        if not pret:
            self.report({"WARNING"}, "Les dessins ont changé pendant le calcul : relance")
            return {"CANCELLED"}
        bilan(self, t.ecrit())
        T().redraw()
        redessine(context)
        return {"FINISHED"}


class AK_OT_coloriage_voir(bpy.types.Operator):
    bl_idname, bl_label, bl_options = "nemo_kit.coloriage_voir", "Zones à vérifier", {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, k, "") for k in ("NEXT", "PREV", "GOOD", "ALL")], options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return {"NEXT": "Aller au prochain dessin qui a une zone à vérifier", "PREV": "Aller au dessin d'avant qui a une zone à vérifier",
                "GOOD": "Ce dessin est bon : ses repères s'en vont", "ALL": "Tous les dessins sont bons : les repères s'en vont partout"}[p.do]

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and coloriage.calque(context.object)[1] is not None

    def execute(self, context):
        c, s = coloriage.calque(context.object)[1], context.scene
        L = sorted(coloriage.tous_doutes(c))
        if self.do in {"GOOD", "ALL"}:
            f = anim2d.holder(anim2d.keys(c), s.frame_current)
            coloriage.valide(c, L if self.do == "ALL" else [f])
        elif L:
            f = s.frame_current
            suite = [k for k in L if k > f] if self.do == "NEXT" else [k for k in reversed(L) if k < f]
            s.frame_set((suite or (L if self.do == "NEXT" else L[::-1]))[0])
        redessine(context)
        T().redraw()
        return {"FINISHED"}


def verifie(l, context, court=False):
    """Les zones à vérifier : combien, y aller, et dire que c'est bon"""
    c = coloriage.calque(context.object)[1]
    n = sum(coloriage.tous_doutes(c).values()) if c else 0
    if not n:
        return
    r = l.row(align=True)
    r.operator("nemo_kit.coloriage_voir", text="", icon="TRIA_LEFT").do = "PREV"
    r.operator("nemo_kit.coloriage_voir", text=dit("À vérifier : {0}", n), icon="NONE" if court else "ERROR", translate=False).do = "NEXT"
    r.operator("nemo_kit.coloriage_voir", text="", icon="TRIA_RIGHT").do = "NEXT"
    r.operator("nemo_kit.coloriage_voir", text="", icon="CHECKMARK").do = "GOOD"
    if not court:
        l.operator("nemo_kit.coloriage_voir", text="Tout est bon").do = "ALL"


def options(l, context):
    """Dans Propriétés, sous les réglages du pot"""
    if coloriage.calque(context.object)[0] is None:
        return
    c = l.column(align=True)
    c.label(text="Colorier la suite")
    c.prop(context.scene.ak_coloriage, "modele", text="", icon="OUTLINER_DATA_GREASEPENCIL")
    c.operator("nemo_kit.coloriage", text="D'après ce modèle" if context.scene.ak_coloriage.modele else "D'après ce dessin", icon="BRUSHES_ALL")
    verifie(c, context)


def barre(l, context):
    """Au-dessus des cases, tant qu'il reste des zones à vérifier"""
    if anim2d.drawn(context.object):
        verifie(l, context, True)


def _reperes(x, scene, r, rv, u):
    """Un rond orange par zone à vérifier : plein de sa couleur, ou vide avec un point d'interrogation"""
    _o, c = coloriage.calque(x)
    f = anim2d.holder(anim2d.keys(c), scene.frame_current) if c else None
    if f is None:
        return
    pen, mots = Pen(), []
    for px, py, plein in coloriage.doutes(c, f):
        q = location_3d_to_region_2d(r, rv, c.matrix_world @ Vector((px, py, 0)))
        if q:
            d = 9 * u
            pen.box(q.x, q.y, d, d, (.08, .08, .08, .55 if plein else .85), d, ORANGE, 2 * u)
            mots.append((q.x, q.y))
    pen.flush()
    for px, py in mots:
        text(px - 3 * u, py - 4.5 * u, "?", 12 * u, ORANGE)


def _draw():
    c = bpy.context
    if "part" in _etat and c.region.as_pointer() == _etat["region"]:
        progres_vue.montre(c.region, "Les dessins se colorient", "Échap : arrêter", _etat["part"])
    elif c.region_data and T() and in_comp(c.scene) and c.scene.ak_2d and anim2d.drawn(c.object) and not c.screen.is_animation_playing and c.space_data.overlay.show_overlays:
        _reperes(c.object, c.scene, c.region, c.region_data, T().px(1))


FIND = [("Colorier la suite d'après ce dessin", "auto color, auto paint, colorize, colorier automatiquement, coloriage, mise en couleurs, fiche couleur, model sheet, color model, propager les couleurs", "nemo_kit.coloriage", {}, 0),
        ("Prochaine zone à vérifier", "review colors, doute, coloriage, vérifier les couleurs", "nemo_kit.coloriage_voir", {"do": "NEXT"}, 0)]
classes = (Coloriage, AK_OT_coloriage, AK_OT_coloriage_ecrit, AK_OT_coloriage_voir)


def register():
    global _poignee
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_coloriage = PointerProperty(type=Coloriage)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    del bpy.types.Scene.ak_coloriage
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
