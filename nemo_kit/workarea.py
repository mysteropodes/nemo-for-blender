"""La zone de travail, comme dans After : raccourcir la composition à cette zone, la prélever (elle laisse un trou) ou l'extraire (le trou se referme)."""
import bpy
from bpy.props import EnumProperty
from . import decor_marques, dossier, dossiers_lus, expr_commandes, expr_notes, folders, folders_ops, hors_saisie, physique_notes, precomp, remap, sound, temps_lecture, tempo
from .reperes import T, in_comp


def lanes(o):
    """Les courbes du calque, celles de ses déformations et ses dessins 2D compris (voir drawings.py)"""
    yield from T().all_curves([o])
    yield from T().curves_of(getattr(o.data, "shape_keys", None))


def slide(fcs, d):
    for fc in fcs:
        for k in fc.keyframe_points:
            k.co.x, k.handle_left.x, k.handle_right.x = k.co.x + d, k.handle_left.x + d, k.handle_right.x + d
        fc.update()


def again(s):
    """Les expressions sont écrites image par image : on les refait"""
    for o in s.objects:
        if expr_notes.KEY in o and "ak_cp_de" not in o:
            for p, r in expr_notes.recs(o).items():
                if r.get("on"):
                    expr_commandes.put(o, p, r["t"], comme=r)


def trim(context, span=None):
    """La compo ne garde que la zone de travail, ou les images span, et commence alors à sa première image"""
    s, t = context.scene, T()
    a, b = span or t.work_span(s)
    d, now = s.frame_start - a, s.frame_current
    if (a, b) == (s.frame_start, s.frame_end):
        return False
    for o in temps_lecture.sealed(s):                   # un dossier au temps remappé lit ses calques au-delà de la nouvelle fin : ils gardent leur durée
        if "ak_cp_de" not in o:
            t.give_span(o, s)
    if d:
        L = [o for o in s.objects if o and dossier.LOW not in o and "ak_cp_de" not in o]     # le contenu d'une compo posée a son propre temps : c'est elle qui se décale
        seen, F = set(), []
        for fc in [fc for o in L for fc in lanes(o)] + list(t.curves_of(s)):
            if fc.as_pointer() not in seen:
                seen.add(fc.as_pointer())
                F.append(fc)
        slide(F, d)
        remap.shift(L, d)
        for o in L:
            physique_notes.revise(o, (lambda f: f + d, 1.0))
            if o.ak_duree:
                t.set_span(o, o.ak_entree + d, o.ak_sortie + d)
        for m in s.timeline_markers:
            m.frame += d
        if s.ak_tempo_on:                               # les temps restent sur la musique
            s.ak_tempo_shift += d / tempo.rate(s)[1]
        if tempo.LAID in s:
            s[tempo.LAID] = {n: f + d for n, f in dict(s[tempo.LAID]).items()}
    s.frame_end, s.use_preview_range = b + d, False
    s.frame_set(min(max(now + d, s.frame_start), s.frame_end))
    again(s)
    sound.settle(s)
    t.refresh_visibility(s)
    return True


def move(o, d):
    """Un calque ou un dossier avance avec tout ce qu'il porte"""
    s = bpy.context.scene
    T().move_span(o, d, True)
    for x in precomp.spread([o], s) if dossier.is_ctl(o) else [o]:
        for fc in T().curves_of(getattr(x.data, "shape_keys", None)):
            slide([fc], d)


def twin(context, o):
    from .commands import copy_whole
    T().pick(context, [o])
    x = copy_whole(context)[0]
    return dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x


def targets(context):
    """Les calques choisis ; sans choix, tous. Un dossier se traite d'un bloc"""
    t, s = T(), context.scene
    nodes = dossiers_lus.tree(s)
    up = dossiers_lus.parents(nodes)
    L = dossier.items([o for o in t.picked_layers(context) if dossier.LOW not in o], s) or [n[1] for n in nodes]
    L = [dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x for x in L if not any(a in L for a in folders_ops._ups(x, up))]
    here = set(t.layers(context))
    return [o for o in L if o and not o.hide_select and o in here and not decor_marques.est(o)]


def cut(context, close):
    """Enlève la zone de travail des calques. close : la suite avance pour refermer le trou. Rend le nombre de calques touchés"""
    s, t = context.scene, T()
    a, b = t.work_span(s)
    n, kept, touched = b - a + 1, [o.name for o in t.picked_layers(context)], 0
    gone = []
    for o in targets(context):
        x, y = t.span_of(o, s)
        if o.type == "CAMERA":                          # une caméra ne se coupe pas : ses clés avancent
            if close:
                for fc in lanes(o):
                    for i in reversed(range(len(fc.keyframe_points))):
                        k = fc.keyframe_points[i]
                        if a - .01 <= k.co.x <= b + .01 and len(fc.keyframe_points) > 1:
                            fc.keyframe_points.remove(k, fast=True)
                        elif k.co.x > b:
                            k.co.x, k.handle_left.x, k.handle_right.x = k.co.x - n, k.handle_left.x - n, k.handle_right.x - n
                    fc.update()
            continue
        if y < a or x > b and not close:
            continue
        touched += 1
        if x > b:
            move(o, -n)
            continue
        if x >= a and y <= b:
            gone.append(o)
            continue
        t.give_span(o, s)
        if x < a:
            if y > b:
                z = twin(context, o)
                t.set_span(z, b + 1, y)
                kept.append(z.name)
                if close:
                    move(z, -n)
            t.set_span(o, x, a - 1)
        else:
            t.set_span(o, b + 1, y)
            if close:
                move(o, -n)
    for o in gone:
        c = dossier.folder(o, s)
        precomp.wipe(s, c) if c else bpy.data.objects.remove(o, do_unlink=True)
    folders.settle(s)
    precomp.settle(s)
    again(s)
    sound.settle(s)
    t.refresh_visibility(s)
    L = [s.objects[k] for k in kept if k in s.objects]
    t.pick(context, L) if L else [o.select_set(False) for o in context.selected_objects]
    return touched


DO = [("TRIM", "Raccourcir la composition à la zone de travail", "La composition ne garde que la zone de travail"),
      ("LIFT", "Prélever la zone de travail", "Enlève la zone de travail des calques choisis, ou de tous, et laisse le trou"),
      ("EXTRACT", "Extraire la zone de travail", "Enlève la zone de travail des calques choisis, ou de tous ; la suite avance pour refermer le trou")]


@hors_saisie.finit()
class AK_OT_work(bpy.types.Operator):
    "Zone de travail"
    bl_idname = "nemo_kit.work"
    bl_label = "Zone de travail"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=DO)

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and hors_saisie.libre(context)

    def execute(self, context):
        s = context.scene
        if not s.use_preview_range or T().work_span(s) == (s.frame_start, s.frame_end):
            self.report({"INFO"}, "La zone de travail couvre toute la composition : la raccourcir d'abord avec B et N")
            return {"CANCELLED"}
        if self.do == "TRIM":
            trim(context)
        elif not cut(context, self.do == "EXTRACT"):
            self.report({"INFO"}, "Aucun calque dans la zone de travail")
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_MT_work(bpy.types.Menu):
    "Clic droit sur la barre de la zone de travail"
    bl_label = "Zone de travail"

    def draw(self, context):
        l = self.layout
        for do, text, _d in DO:
            l.operator("nemo_kit.work", text=text).do = do
        l.separator()
        l.operator("nemo_kit.work_area", text="Zone de travail sur toute la composition").side = "FULL"
        l.operator("nemo_kit.work_fit", text="Zone de travail sur les calques choisis")


classes = (AK_OT_work, AK_MT_work)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
