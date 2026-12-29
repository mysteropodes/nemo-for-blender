"""Couper une vidéo à chaque changement de plan : ses images sont comparées une à une (image_entre.py), et le calque se scinde là où tout change d'un coup.
Un fondu entre deux plans n'est pas une coupe : rien n'y est coupé."""
import bpy
import numpy as np
from . import image_entre, progres_vue, track_points
from .film import Echec, Film
from .fx_noeuds import image_node
from .reperes import T, comp_view, in_comp, partout, voisine

COTE = 200                                              # plus grand côté des images comparées
CALME = 7                                               # écart moyen, sur 255, sous lequel deux images sont forcément du même plan
UNIE = 6                                                # une image dont les couleurs s'écartent moins que ça est unie
_etat, _poignee = {}, None


def _pas(a, b):
    return float(np.abs(a - b).mean())


def _fondu(e, avant, apres):
    """Le bout d'un fondu au noir ou au blanc : l'une des deux images est unie, et sa voisine était déjà en chemin"""
    return e[3] and any(v is not None and v[2] > e[2] / 3 for v in (avant, apres))


def cherche(lit, numeros):
    """Générateur : rend l'avancement, puis les rangs où commence un nouveau plan. lit(n) : l'image n de la vidéo, de 0 à 255 ; numeros : celles que montre la compo, dans l'ordre"""
    E, avant = {}, None
    for i, n in enumerate(numeros):
        if i and n == numeros[i - 1]:                   # vidéo ralentie : la même image se montre plusieurs fois
            continue
        a = lit(n)
        if avant is not None and _pas(avant, a) > CALME:
            e = image_entre.Entre(avant, a)
            E[i] = (e.coupe, e.reste, _pas(avant, a), min(avant.std(), a.std()) < UNIE)
        elif avant is not None:
            E[i] = (False, 0.0, _pas(avant, a), False)
        avant = a
        yield (i + 1) / len(numeros)
    rangs = sorted(E)
    voisin = lambda k: E[rangs[k]] if 0 <= k < len(rangs) else None
    return [i for k, i in enumerate(rangs) if E[i][0] and not image_entre.meme_plan(E[i], voisin(k - 1), voisin(k + 1)) and not _fondu(E[i], voisin(k - 1), voisin(k + 1))]


def coupe(self, context, o, images):
    """Scinde le calque à ces images de la compo → les morceaux, dans l'ordre"""
    s, t, morceaux = context.scene, T(), [o]
    ici = s.frame_current
    for f in images:
        s.frame_set(f)
        t.pick(context, [morceaux[-1]])
        if t.split_layers(self, context) != {"FINISHED"}:
            break
        morceaux.append(context.object if context.object is not morceaux[-1] else context.selected_objects[0])
    s.frame_set(ici)
    t.pick(context, morceaux)
    return morceaux


class AK_OT_coupe_plans(bpy.types.Operator):
    "Trouver les changements de plan d'une vidéo, et couper le calque à chacun. Échap pour arrêter"
    bl_idname = "nemo_kit.coupe_plans"
    bl_label = "Couper à chaque changement de plan"
    bl_options = {"REGISTER"}                           # c'est AK_OT_coupe_plans_fait qui coupe, et qui s'annule

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background and context.object is not None and track_points.video(context.object) == context.object

    def invoke(self, context, event):
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return {"CANCELLED"}
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.coupe_plans("INVOKE_DEFAULT") if comp_view(bpy.context) else {"CANCELLED"}
        o, self.film = context.object, None
        if o.hide_select:
            self.report({"WARNING"}, "Ce calque est verrouillé")
            return {"CANCELLED"}
        try:
            self.film = film = Film(image_node(o).image, COTE, int(o.get("ak_first", 1)))
        except (Echec, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        self.o, self.scene, tab = o.name, context.scene.name, track_points.table(o, context.scene)
        self.images = sorted(tab)
        self.gen = cherche(lambda n: film.lit(n)[..., :3] * 255, [tab[f] for f in self.images])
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
            rangs = fin.value
        except (Echec, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        self.ferme(context)
        if not rangs:
            self.report({"INFO"}, "Aucun changement de plan dans cette vidéo")
            return {"CANCELLED"}
        _etat["fini"] = {"o": self.o, "scene": self.scene, "images": [self.images[i] for i in rangs]}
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
            if bpy.ops.nemo_kit.coupe_plans_fait.poll():
                bpy.ops.nemo_kit.coupe_plans_fait("EXEC_DEFAULT", True)
    _etat.clear()


class AK_OT_coupe_plans_fait(bpy.types.Operator):
    "Couper le calque aux changements de plan qu'on vient de trouver"
    bl_idname = "nemo_kit.coupe_plans_fait"
    bl_label = "Couper à chaque changement de plan"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        q = _etat.get("fini")
        return bool(q) and context.scene.name == q["scene"] and q["o"] in context.scene.objects

    def execute(self, context):
        q = _etat["fini"]
        n = len(coupe(self, context, context.scene.objects[q["o"]], q["images"]))
        self.report({"INFO"}, bpy.app.translations.pgettext_rpt("Vidéo coupée en {0} plans").format(n))
        T().redraw()
        return {"FINISHED"}


def _draw():
    c = bpy.context
    if "part" in _etat and c.region.as_pointer() == _etat["region"]:
        progres_vue.montre(c.region, "Recherche des changements de plan", "Échap : arrêter", _etat["part"], 400)


FIND = [("Couper à chaque changement de plan", "Scene Edit Detection, détection des coupes, découper une vidéo, plans, montage, split", "nemo_kit.coupe_plans", {}, 0)]


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_coupe_plans)
    bpy.utils.register_class(AK_OT_coupe_plans_fait)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    bpy.utils.unregister_class(AK_OT_coupe_plans_fait)
    bpy.utils.unregister_class(AK_OT_coupe_plans)
