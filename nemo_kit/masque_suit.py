"""Un masque dessiné suit la vidéo de son calque : les détails qu'il contient donnent son mouvement, et son tracé reçoit une clé par image.
Le résultat est un tracé animé ordinaire : chaque clé se retouche à la plume. Après une retouche, on relance d'ici vers la fin, et ce qui précède ne bouge pas."""
import json
import bpy
import numpy as np
from bpy.props import EnumProperty
from . import caches, courbes, masques, progres_vue, suivi_zone, trace, track_math as tm, track_points
from .film import Echec, Film
from .fx_noeuds import image_node
from .reperes import T, comp_view, in_comp, partout, voisine

COTE = 960                                              # plus grand côté des images comparées
_etat, _poignee = {}, None


def cible(context):
    """(calque vidéo, masque choisi), ou (None, None)"""
    o = context.object
    o = caches.owner(o) if o is not None else None
    q = masques.chosen(o)[1] if o is not None else None
    if q is None:                                       # un seul masque : pas besoin de le choisir
        D = caches.drawn(o) if o is not None else []
        q = D[0][1] if len(D) == 1 else None
    return (o, q) if q is not None and track_points.video(o) == o else (None, None)


# ---------------------------------------------------------------- les calculs
def dedans(sh, w, h):
    """Les cases à l'intérieur d'un tracé fermé. sh : [[ferme, points de la vidéo…]] déjà découpés en petits segments"""
    X, Y = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5)
    out = np.zeros((h, w), bool)
    for L in sh:
        for (ax, ay), (bx, by) in zip(L, np.roll(L, -1, 0)):
            if ay != by:
                out ^= ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
    return out


def decoupe(sh, en=12):
    """Les courbes d'une pose → des lignes brisées"""
    t = np.arange(en)[:, None] / en
    out = []
    for s in sh:
        P = np.array([p[1:7] for p in s[1:]], float).reshape(-1, 3, 2)
        L = [(1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * a[2] + 3 * (1 - t) * t * t * b[1] + t ** 3 * b[0] for a, b in zip(P, np.roll(P, -1, 0))]
        out.append(np.vstack(L))
    return out


def bouge(sh, M):
    """Une pose, déplacée par la matrice M ; la largeur du contour progressif suit l'échelle"""
    k, out = abs(np.linalg.det(M[:2, :2])) ** .5, []
    for s in sh:
        L = [s[0]]
        for p in s[1:]:
            q = tm.go(M, np.array(p[1:7]).reshape(3, 2)).ravel()
            L.append([p[0], *(round(float(v), 5) for v in q), *([round(p[7] * k, 6)] if len(p) > 7 else [])])
        out.append(L)
    return out


def vers_video(o, x, film):
    """La matrice qui mène du tracé du masque aux cases de l'image lue"""
    lo, hi = track_points.frame(o)
    m = x.matrix_parent_inverse @ x.matrix_basis
    A = np.array([[m[0][0], m[0][1], m[0][3]], [m[1][0], m[1][1], m[1][3]], [0, 0, 1]])
    s = np.array((film.lw, film.lh)) / (hi - lo)
    return np.array([[s[0], 0, -lo[0] * s[0]], [0, s[1], -lo[1] * s[1]], [0, 0, 1]]) @ A


def suit(o, x, scene, film, sens):
    """Générateur : rend l'avancement, puis {image de la compo: pose}"""
    f0, tab = scene.frame_current, track_points.table(o, scene)
    if f0 not in tab:
        raise Echec("Se placer d'abord sur une image où le calque se voit")
    sh, V = trace.flat(x), vers_video(o, x, film)
    zone = dedans([tm.go(V, L) for L in decoupe(sh)], film.lw, film.lh)
    depart, poses, perdu = suivi_zone.gris(film.lit(tab[f0])), {f0: sh}, []
    suites = [[f for f in tab if f > f0] if "A" in sens else [], [f for f in reversed(tab) if f < f0] if "R" in sens else []]
    n, fait, I = sum(map(len, suites)), 0, np.linalg.inv(V)
    for suite in suites:
        z, k, M = suivi_zone.Zone(depart, zone), tab[f0], np.eye(3)
        if not z.ok:
            raise Echec("Pas assez de détails à suivre dans ce masque : l'agrandir un peu, ou partir d'une image plus nette")
        for f in suite:
            if tab[f] != k:                             # vidéo ralentie : la même image se montre plusieurs fois
                k, M = tab[f], z.avance(suivi_zone.gris(film.lit(tab[f])))
                if M is None:
                    perdu.append(f)
                    break
            poses[f] = bouge(sh, I @ M @ V)
            fait += 1
            yield fait / n
    return poses, perdu


def ecrit(x, poses):
    """Une clé de tracé par image. Celles qui étaient posées avant ou après restent"""
    F, ps, fc = sorted(poses), trace.poses(x), trace.curve(x)
    garde = {round(k.co.y) for k in fc.keyframe_points if not F[0] - .5 < k.co.x < F[-1] + .5} if fc else set()
    n = max([*garde, *(int(k) for k in ps), 0]) + 1
    new = {str(v): ps[str(v)] for v in garde if str(v) in ps}
    new.update({str(n + i): poses[f] for i, f in enumerate(F)})
    tient = trace.tenues(x) & garde | set(range(n, n + len(F)))
    x["ak_poses"], x[trace.TIENT], x["ak_trace"] = json.dumps(new), json.dumps(sorted(tient)), float(n)
    courbes.dense(x, trace.PATH, None, F, [n + i for i in range(len(F))])


# ---------------------------------------------------------------- la commande
class AK_OT_masque_suit(bpy.types.Operator):
    "Le masque choisi suit ce qu'il entoure dans la vidéo : une clé de tracé par image. Échap pour arrêter"
    bl_idname = "nemo_kit.masque_suit"
    bl_label = "Suivre la vidéo"
    bl_options = {"REGISTER"}                           # c'est AK_OT_masque_suit_ecrit qui change le masque, et qui s'annule
    sens: EnumProperty(items=[("AR", "Toute la vidéo", ""), ("A", "D'ici vers la fin", ""), ("R", "D'ici vers le début", "")], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background and cible(context)[0] is not None

    def invoke(self, context, event):
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return {"CANCELLED"}
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.masque_suit("INVOKE_DEFAULT", sens=self.sens) if comp_view(bpy.context) else {"CANCELLED"}
        o, q = cible(context)
        if o.hide_select:
            self.report({"WARNING"}, "Ce calque est verrouillé")
            return {"CANCELLED"}
        self.film = None
        try:
            self.film = Film(image_node(o).image, COTE, int(o.get("ak_first", 1)))
        except (Echec, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        self.x, self.scene, self.f0 = q.obj.name, context.scene.name, context.scene.frame_current
        self.gen = suit(o, q.obj, context.scene, self.film, self.sens)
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
            _etat["part"] = next(self.gen)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        except StopIteration as fin:
            poses, perdu = fin.value
        except (Echec, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        self.ferme(context)
        if len(poses) < 2:
            self.report({"WARNING"}, "La zone se perd dès l'image suivante : agrandir le masque, ou partir d'une autre image")
            return {"CANCELLED"}
        _etat["fini"] = {"x": self.x, "scene": self.scene, "poses": poses, "perdu": perdu}
        bpy.app.timers.register(lambda w=context.window: _pose(w), first_interval=.01)
        return {"FINISHED"}

    def ferme(self, context):
        self.gen.close()
        self.film.ferme()
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        for a in partout(context):
            a.tag_redraw()

    def cancel(self, context):
        self.ferme(context)


def _pose(fenetre):
    """Juste après : rien ne change pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.masque_suit_ecrit.poll():
                bpy.ops.nemo_kit.masque_suit_ecrit("EXEC_DEFAULT", True)
    _etat.clear()


class AK_OT_masque_suit_ecrit(bpy.types.Operator):
    "Écrire les clés qu'on vient de calculer"
    bl_idname = "nemo_kit.masque_suit_ecrit"
    bl_label = "Suivre la vidéo"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        q = _etat.get("fini")
        return bool(q) and context.scene.name == q["scene"] and q["x"] in context.scene.objects

    def execute(self, context):
        q = _etat["fini"]
        x = context.scene.objects[q["x"]]
        ecrit(x, q["poses"])
        trace.put(x, trace.at(x, context.scene.frame_current))
        dit = bpy.app.translations.pgettext_rpt
        if q["perdu"]:
            self.report({"WARNING"}, dit("Zone perdue à l'image {0} : corriger le masque juste avant, puis relancer").format(q["perdu"][0]))
        else:
            self.report({"INFO"}, dit("Le masque suit la vidéo, {0} images").format(len(q["poses"])))
        T().redraw()
        for a in partout(context):
            a.tag_redraw()
        return {"FINISHED"}


def boutons(l, context):
    """Sous la liste des masques d'une vidéo"""
    if cible(context)[0] is None:
        return
    r = l.row(align=True)
    for sens, icone, mot in (("R", "TRACKING_BACKWARDS", ""), ("AR", "NONE", "Suivre la vidéo"), ("A", "TRACKING_FORWARDS", "")):
        r.operator("nemo_kit.masque_suit", text=mot, icon=icone).sens = sens


def _draw():
    c = bpy.context
    if "part" in _etat and c.region.as_pointer() == _etat["region"]:
        progres_vue.montre(c.region, "Le masque suit la vidéo", "Échap : arrêter", _etat["part"])


FIND = [("Le masque suit la vidéo", "track mask, mask tracker, suivi de masque, masque qui suit, rotoscopie", "nemo_kit.masque_suit", {}, 0)]


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_masque_suit)
    bpy.utils.register_class(AK_OT_masque_suit_ecrit)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    bpy.utils.unregister_class(AK_OT_masque_suit_ecrit)
    bpy.utils.unregister_class(AK_OT_masque_suit)
