"""« Afficher une compo sur l'objet… » : la fenêtre où l'on choisit la compo et sa place, ses images qui se dessinent une par une, puis la pose (compo_objet.py)."""
import shutil
from functools import partial
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from . import compo_objet as K, decor_objets
from .extras import photo
from .film import Echec
from .matiere3d_projet import MONTRE
from .ralenti_ui import barre
from .reperes import T, comp_view, partout

_etat, _fini, _poignee, _noms = {}, {}, None, []          # le travail en cours ; ce qui attend d'être posé ; notre dessin ; les noms de la liste, que Blender ne garde pas


def _compos(_op, context):
    L = decor_objets.pris(context.scene) if context else []
    _noms[:] = [(c.name, c.name, "") for c in K.possibles(L[-1].users_scene[0])] if L else []
    return _noms or [("", "", "")]


def _redessine():
    for a in partout(bpy.context):
        a.tag_redraw()


def _dessine(c, scene, d, fond):
    """Une image à la fois → la part faite, de 0 à 1"""
    la, L = (c.frame_current, c.frame_subframe), K.heures(c, scene)
    try:
        for j, (f, reste) in enumerate(L):
            with bpy.context.temp_override(scene=c, view_layer=c.view_layers[0]):        # sinon Blender dessine toujours la même image d'une compo qui n'est pas ouverte
                c.frame_set(f, subframe=reste)
                photo(c, K.fichier(d, j), not fond)
            yield (j + 1) / len(L)
    finally:
        c.frame_set(la[0], subframe=la[1])


class AK_OT_compo_objet(bpy.types.Operator):
    "Afficher une compo sur les objets 3D choisis : un texte, un écran allumé, un logo en reflet. Ses images se dessinent une fois, puis l'objet les joue"
    bl_idname = "nemo_kit.compo_objet"
    bl_label = "Afficher une compo sur l'objet"
    bl_options = {"REGISTER"}                           # c'est AK_OT_compo_objet_pose qui change l'objet, et qui s'annule

    compo: EnumProperty(name="Compo", items=_compos)
    place: EnumProperty(name="Place", items=K.PLACES)
    taille: FloatProperty(name="Taille", default=100, min=1, max=1000, soft_max=300, subtype="PERCENTAGE", precision=0)
    boucle: BoolProperty(name="En boucle", description="Elle recommence sans fin. Sinon, elle garde sa dernière image")
    fond: BoolProperty(name="Avec le fond de la compo", description="Sinon, la couleur de l'objet se voit là où la compo est vide")
    refaire: BoolProperty(name="Redessiner ses images", description="Quand la compo a changé depuis la dernière fois", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and not _etat and any(map(K.matiere3d.corps, decor_objets.pris(context.scene)))

    def invoke(self, context, event):
        o = decor_objets.pris(context.scene)[-1]
        m, L = K.portee(o), [q[0] for q in _compos(self, context)]
        if not L[0]:
            self.report({"INFO"}, "Il faut d'abord une compo à montrer, faite à part de cette scène 3D")
            return {"CANCELLED"}
        if m is not None:
            place, self.taille, boucle = m[K.CHOIX]
            self.place, self.boucle = K.PLACES[int(place)][0], bool(boucle)
            if m[MONTRE] is not None and m[MONTRE].name in L:
                self.compo = m[MONTRE].name
                self.fond = K.avec_fond(m)
        return context.window_manager.invoke_props_dialog(self, width=320, confirm_text="Afficher")

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        for k in ("compo", "place", "taille", "boucle", "fond"):
            l.prop(self, k)
        c = bpy.data.scenes.get(self.compo)
        if self.place == "UV" and not all(map(K.deplies, decor_objets.pris(context.scene))):
            l.label(text="Un objet choisi n'est pas déplié : elle y sera de face")
        if c is not None and K.images(c, self.fond, decor_objets.pris(context.scene)[-1].users_scene[0]) is not None:
            l.prop(self, "refaire")

    def execute(self, context):
        c, L = bpy.data.scenes.get(self.compo), decor_objets.pris(context.scene)
        _fini.clear()
        if c is None or c not in K.possibles(L[-1].users_scene[0]):
            self.report({"WARNING"}, "Cette compo ne peut pas se montrer ici")
            return {"CANCELLED"}
        r = dict(compo=c.name, objets=[o.name for o in L], place=[q[0] for q in K.PLACES].index(self.place), taille=self.taille, boucle=self.boucle, fond=self.fond, d=None)
        if K.images(c, self.fond, L[-1].users_scene[0]) is not None and not self.refaire:
            _fini.update(r)
            return bpy.ops.nemo_kit.compo_objet_pose("EXEC_DEFAULT", True)
        try:
            r["d"] = K.chantier(c)
        except Echec as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        self.r, self.gen, self.timer = r, _dessine(c, L[-1].users_scene[0], r["d"], self.fond), None
        if bpy.app.background:
            try:
                for _part in self.gen:
                    pass
            except (OSError, RuntimeError) as e:
                self.report({"WARNING"}, str(e))
                self.ferme(context)
                return {"CANCELLED"}
            _fini.update(r)
            return bpy.ops.nemo_kit.compo_objet_pose("EXEC_DEFAULT", True)
        _etat["part"] = 0.0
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
        except StopIteration:
            _fini.update(self.r)
            self.ferme(context, True)
            bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
            return {"FINISHED"}
        except (OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        _redessine()
        return {"RUNNING_MODAL"}

    def ferme(self, context, garde=False):
        """garde : les images sont finies et vont servir. Sinon elles s'en vont"""
        self.gen.close()
        if not garde:
            shutil.rmtree(self.r["d"], ignore_errors=True)
        if self.timer:
            context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        _redessine()

    def cancel(self, context):
        if getattr(self, "gen", None):
            self.ferme(context)


def _pose(fenetre):
    """Juste après : rien ne change pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.compo_objet_pose.poll():
                bpy.ops.nemo_kit.compo_objet_pose("EXEC_DEFAULT", True)
    if _fini:
        if _fini["d"]:
            shutil.rmtree(_fini["d"], ignore_errors=True)
        _fini.clear()


class AK_OT_compo_objet_pose(bpy.types.Operator):
    "Donner la compo à l'objet"
    bl_idname = "nemo_kit.compo_objet_pose"
    bl_label = "Afficher une compo sur l'objet"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_fini) and context.mode == "OBJECT" and _fini["compo"] in bpy.data.scenes and any(n in bpy.data.objects for n in _fini["objets"])

    def execute(self, context):
        r = dict(_fini)
        _fini.clear()
        c, L = bpy.data.scenes[r["compo"]], [o for o in map(bpy.data.objects.get, r["objets"]) if o is not None]
        s = L[-1].users_scene[0]
        try:
            img = K.range_(c, r["fond"], r["d"], s) if r["d"] else K.images(c, r["fond"], s)
        except RuntimeError as e:                       # le dossier a disparu entre-temps
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        for o in L:
            K.pose(o, c, img, s, r["place"], r["taille"], r["boucle"])
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def ligne(l, o):
    """Dans les Propriétés d'un objet 3D : la compo qu'il montre, ou le bouton pour en choisir une"""
    m = K.portee(o)
    c = m[MONTRE] if m is not None else None
    l.operator("nemo_kit.compo_objet", icon="RENDER_ANIMATION", text=f"Affiche « {c.name} »…" if c is not None else "Afficher une compo…", translate=c is None)


def _draw():
    if _etat and comp_view(bpy.context):
        barre(_etat["part"], "Images de la compo")


FIND = [("Afficher une compo sur l'objet 3D…", "texte sur un objet 3D, écran, texture animée, reflet, étiquette, emballage, mockup, texture, UV, reflection", "nemo_kit.compo_objet", {}, 0)]
classes = AK_OT_compo_objet, AK_OT_compo_objet_pose


def register():
    global _poignee
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    _fini.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
