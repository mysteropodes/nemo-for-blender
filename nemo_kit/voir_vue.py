"""Les viewers en plus, à l'écran : leur image, la barre du haut avec le cadenas, la souris, et le minuteur qui les tient à jour pendant qu'on travaille dans une autre compo"""
import math
import time
import traceback
import bpy
import blf
import gpu
from bpy.props import EnumProperty, StringProperty
from . import apercu_cadre, apercu_garde, apercu_image, comp_layer, comp_ui, dispo_arbre, docking, exprs, floating, gfx, voir, voir_barre, voir_image, voir_place, vue_figee, vues3d, vues3d_calques
from .dispositions import ferme, ou
from .fusion_ordre import NAME
from .reperes import gesture
from .style import BG, DIM, rgb

REPOS, PART = .5, .3                                    # sans geste depuis ce temps, l'image se lisse ; et la part du temps que les viewers ont le droit de prendre
_vie = {"occupe": False, "bouge": 0.0, "tire": 0.0, "libre": 0.0, "marche": False, "compte": 0, "barre": 0}
_poignee, _keys = None, []


# ---------------------------------------------------------------- tenir à jour
def _su(v, s, r, f):
    """De quoi dépend l'image : tant que rien de cela ne change, elle reste juste"""
    pas = apercu_cadre.PAS.get(v.res) or (2 if bpy.context.preferences.system.pixel_size > 1.5 else 1)
    biais = None if v.vue == "CAMERA" else (v.vue, tuple(v.angle()), voir.cadre(v, s, r))
    return s.session_uid, f, voir.taille(v, s, r, pas), biais, v.vide()


def _un(k, r, ici):
    """Refait l'image d'un viewer s'il le faut. Vrai si quelque chose reste à faire"""
    v, s = voir.viewer(k), voir.compo(k)
    if s is None or s.camera is None:
        v.tex = None
        return False
    f = voir_image.image_de(s, ici)
    su, t = _su(v, s, r, f), time.perf_counter()
    juste = v.tex is not None and v.fait == su and not v.vieux
    if juste and v.fin:
        return False
    if juste and (t - _vie["bouge"] < REPOS or gesture()):
        return True
    n = apercu_garde.pleine(s) if juste else min(apercu_garde.premiers(s), 4)
    if not gesture() and comp_layer.owed(s):
        comp_layer.settle(s)
    exprs.chez(s)
    s.view_layers[0].update()                           # avant de dessiner : là, plus rien de ce qui change n'est écouté
    lieu = voir_image.hote()
    if lieu is None:
        return False
    apercu_image.reveille(lieu)
    v.vieux = False                                     # avant : ce qui change pendant qu'on dessine redemandera une image
    tex = voir_image.prend(s, lieu, f, su[2], n, [c for c in map(voir.compo, voir.etat) if c is not None], voir.regard(v, s, r), v.vide(), n >= apercu_garde.pleine(s),
                           None if v.vue == "CAMERA" else lambda s: setattr(v, "calques", vues3d_calques.releve(s)))
    if tex is None:
        v.vieux = True
        return True
    if v.tex is not None:
        apercu_image.rends([v.tex])
    v.tex, v.fait, v.fin = tex, su, n >= apercu_garde.pleine(s)
    r.tag_redraw()
    _vie["compte"] += 1
    return not v.fin


def _barres(w, a):
    """Le cadenas en haut, les réglages en bas, comme pour la compo ; Blender les range à l'envers"""
    if not a.spaces.active.show_region_tool_header:     # un viewer d'avant la barre du bas
        a.spaces.active.show_region_tool_header = True
    for h in a.regions:
        if h.width > 1 and h.alignment != {"HEADER": "TOP", "TOOL_HEADER": "BOTTOM"}.get(h.type, h.alignment):
            with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=h):
                bpy.ops.screen.region_flip()
            _vie["barre"] = 3                           # Blender dessine d'abord ses textes à la hauteur d'avant : on les redemande


def _menage():
    """Un viewer fermé, par son bouton ou par le menu Fenêtre, rend son cadenas et son image"""
    if not docking.etapes.occupe():
        L = [k for k in voir.etat if ou(docking._now, k) is None]
        for k in L:
            v = voir.etat.pop(k)
            if v.tex is not None:
                apercu_image.rends([v.tex])
        if L:
            voir.note()


def _tour():
    """Minuteur. Rend le temps à attendre avant le suivant"""
    if not _vie["marche"]:
        return None
    wm, ici = bpy.context.window_manager, voir.ouverte()
    if ici is None or vue_figee.suspendue() or bpy.app.is_job_running("RENDER") or apercu_garde._vie["lit"] or any(w.screen.is_animation_playing for w in wm.windows):
        return .3                                       # vue suspendue, ou pendant la lecture : toute la machine est pour la compo ouverte
    t = time.perf_counter()
    if t < _vie["libre"]:
        return .02
    _menage()
    reste = False
    _vie["occupe"] = True
    try:
        for k, w, a, r in list(voir.zones()):
            _barres(w, a)
            if _vie["barre"]:
                for h in a.regions:
                    if h.type != "WINDOW":
                        h.tag_redraw()
            reste |= _un(k, r, ici)
    except ReferenceError:                              # une fenêtre ou une compo vient de disparaître
        reste = True
    except Exception:                                   # jamais d'erreur en boucle
        traceback.print_exc()
        return 2.0
    finally:
        _vie["occupe"] = False
    _vie["barre"] = max(0, _vie["barre"] - 1)
    d = time.perf_counter() - t
    _vie["libre"] = t + d + (min(1.0, d / (PART if t - _vie["tire"] > .3 else .7)) if d > .01 else 0)      # qui tourne la vue de ce viewer la regarde : elle passe avant
    return .05 if reste else .12


def _cles(i):
    """Une clé posée ou déplacée : Blender signale l'animation, sans dire que le calque a bougé"""
    return isinstance(i, bpy.types.Action) or getattr(i, "animation_data", None) is not None


def _perime(scene, partage=False):
    """Cette compo a changé : les viewers qui en dépendent se refont"""
    for k, v in voir.etat.items():
        s = voir.compo(k)
        if s is not None and (partage or voir_image.liees(s, scene)):
            v.vieux = True


@bpy.app.handlers.persistent
def _watch(scene, dg=None):
    if _vie["occupe"] or not voir.etat or dg is None or not hasattr(scene, "objects") or voir.backstage(scene):
        return
    U = [u.id for u in dg.updates if (u.is_updated_geometry or u.is_updated_transform or u.is_updated_shading or _cles(u.id)) and not u.id.name.startswith(NAME)]      # l'écran des modes de fusion : c'est nous
    if not U:
        return
    _vie["bouge"] = time.perf_counter()
    _perime(scene, any(not isinstance(i, (bpy.types.Object, bpy.types.Collection, bpy.types.Scene)) for i in U))      # une image, une matière : d'autres compos s'en servent peut-être


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    _vie["bouge"] = time.perf_counter()
    if not _vie["occupe"] and gesture():                # tirer une clé sur sa trajectoire recalcule l'image où l'on est : Blender n'annonce rien d'autre
        _perime(scene)


@bpy.app.handlers.persistent
def _undone(*_a):
    _vie["bouge"] = time.perf_counter()
    for v in voir.etat.values():
        v.vieux = True


@bpy.app.handlers.persistent
def _loaded(*_a):
    voir.relit()


@bpy.app.handlers.persistent
def _saving(*_a):
    voir.note()                                         # une compo a pu changer de nom


# ---------------------------------------------------------------- dessiner
def _peint():
    c = bpy.context
    k, r = voir.nom_de(c.area), c.region
    if not k:
        return
    try:
        g = gfx.Pen()
        g.rect(-2, -2, r.width + 2, r.height + 2, voir_barre.ton(rgb(BG)))
        g.flush()
        v, s = voir.viewer(k), voir.compo(k)
        if s is not None and v.tex is not None and v.fait[0] == s.session_uid:
            voir_barre.peint(v, s, r)
        else:
            t, u = "Ouvrir une compo" if s is None else "…", c.preferences.system.ui_scale
            blf.size(0, 12 * u)
            blf.color(0, *voir_barre.ton(rgb(DIM)))
            blf.position(0, (r.width - blf.dimensions(0, t)[0]) / 2, r.height / 2, 0)
            blf.draw(0, t)
    except Exception:
        traceback.print_exc()
    finally:
        gpu.state.blend_set("NONE")


def _op(l, do, k, **q):
    o = l.operator("nemo_kit.voir", **q)
    o.do, o.nom = do, k
    return o


def detache(l, context, k):
    """Mettre ce viewer dans sa propre fenêtre, ou l'en faire revenir. Le mot s'écrit quand la barre a la place"""
    dehors = floating.floating(k) is not None
    large = context.area.width > 520 * context.preferences.system.ui_scale
    o = l.operator("nemo_kit.pane", text=("Rattacher" if dehors else "Détacher") if large else "", icon="FULLSCREEN_EXIT" if dehors else "WINDOW")
    o.pane, o.do = k, "DOCK" if dehors else "FLOAT"


def tete(self, context):
    """La barre du haut : le cadenas et la compo"""
    k, l = voir.nom_de(context.area), self.layout
    v, s = voir.viewer(k), voir.compo(k)
    r = l.row(align=True)
    _op(r, "LOCK", k, text="", icon="LOCKED" if v.tient else "UNLOCKED", depress=bool(v.tient))
    r.context_pointer_set("area", context.area)
    r.menu("AK_MT_voir_compos", text=s.name if s else "Aucune compo", translate=s is None)
    l.separator_spacer()
    r = l.row(align=True)
    if s is not None and s != voir.ouverte():
        _op(r, "OPEN", k, text="", icon="GREASEPENCIL")
    detache(r, context, k)
    _op(r, "CLOSE", k, text="", icon="X")


def bouton(l):
    l.operator("nemo_kit.voir", text="", icon="IMAGE_REFERENCE").do = "NEW"


class AK_MT_voir_compos(bpy.types.Menu):
    bl_label = "Compo de ce viewer"

    def draw(self, context):
        k, l = voir.nom_de(context.area), self.layout
        v = voir.viewer(k)
        _op(l, "FOLLOW", k, text="Suivre la compo ouverte", icon="BLANK1" if v.tient else "CHECKMARK")
        l.separator()
        for s in voir.compos():
            _op(l, "HOLD", k, text=s.name, translate=False, icon="LOCKED" if v.tient == s.session_uid else "BLANK1").valeur = s.name


# ---------------------------------------------------------------- commandes
DIT = {"NEW": "Ouvrir un viewer de plus, verrouillé sur la compo ouverte : il la montre encore quand on en ouvre une autre",
       "LOCK": "Cadenas fermé : ce viewer reste sur sa compo. Cadenas ouvert : il suit la compo ouverte",
       "OPEN": "Ouvrir cette compo pour y travailler. Un double-clic dans l'image fait la même chose", "CLOSE": "Fermer ce viewer"}


class AK_OT_voir(bpy.types.Operator):
    "Viewers en plus"
    bl_idname = "nemo_kit.voir"
    bl_label = "Nouveau viewer"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in ("NEW", "CLOSE", "LOCK", "FOLLOW", "HOLD", "OPEN")], options={"SKIP_SAVE"})
    nom: StringProperty(options={"SKIP_SAVE"})
    valeur: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return DIT.get(p.do, "")

    @classmethod
    def poll(cls, context):
        return voir.ouverte() is not None

    def execute(self, context):
        if self.do == "NEW":
            return self.neuf()
        k = self.nom or voir.nom_de(context.area)
        if not voir.est(k):
            return {"CANCELLED"}
        v, s = voir.viewer(k), voir.compo(k)
        if self.do == "CLOSE":
            d = docking.a_jour()
            ferme(d, k)
            docking.commit(d)
        elif self.do in {"LOCK", "FOLLOW"}:
            voir.tient(k, None if v.tient or self.do == "FOLLOW" else s)
        elif self.do == "HOLD":
            voir.tient(k, bpy.data.scenes.get(self.valeur))
        elif s is not None and s != voir.ouverte():
            with context.temp_override(window=context.window_manager.windows[0]):
                comp_ui.go(bpy.context, s)
                if v.fait and v.fait[0] == s.session_uid and v.fait[1] != s.frame_current:
                    s.frame_set(v.fait[1])              # on ouvre ce qu'on voyait
        redessine()
        return {"FINISHED"}

    def neuf(self):
        d = docking.a_jour()
        ouverts = [k for f in (d["arbre"], *(f["a"] for f in d["fen"])) if f is not None for k in dispo_arbre.feuilles(f) if voir.est(k)]
        k = voir.libre(ouverts)
        if k is None:
            self.report({"INFO"}, f"Déjà {voir.MAX} viewers ouverts : en fermer un d'abord")
            return {"CANCELLED"}
        s = voir.ouverte().render
        d["arbre"] = voir_place.ajoute(d["arbre"], k, [q for q in ouverts if q in dispo_arbre.feuilles(d["arbre"])], d["boite"], s.resolution_x / s.resolution_y)
        voir.etat.pop(k, None)
        voir.tient(k, voir.ouverte())
        docking.commit(d)
        return {"FINISHED"}


class AK_OT_voir_souris(bpy.types.Operator):
    "Dans un viewer : tirer pour déplacer l'image, Alt+tirer pour tourner autour de la scène, molette ou deux doigts pour zoomer, double-clic pour ouvrir la compo"
    bl_idname = "nemo_kit.voir_souris"
    bl_label = "Naviguer dans un viewer"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in ("PAN", "TURN", "SWIPE", "ZOOM", "PINCH", "NEAR", "FAR", "OPEN", "MENU")], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(voir.nom_de(context.area)) and context.region.type == "WINDOW"

    def invoke(self, context, event):
        k, r = voir.nom_de(context.area), context.region
        v, s = voir.viewer(k), voir.compo(k)
        if s is None:
            return {"CANCELLED"}
        dx, dy = event.mouse_x - event.mouse_prev_x, event.mouse_y - event.mouse_prev_y
        if self.do in {"PAN", "TURN"}:
            if self.do == "TURN" and not vues3d.libre(v.vue):
                q = s.camera.matrix_world.to_quaternion() if v.vue == "CAMERA" and s.camera else v.angle()
                v.vue = "LIBRE1"                        # une face ne se tourne pas : on part d'elle, dans la vue libre
                v.tours[v.vue] = q
            self.v, self.s, self.r, self.x, self.y, self.bouton = v, s, r, event.mouse_x, event.mouse_y, event.type
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        if self.do == "OPEN":
            return bpy.ops.nemo_kit.voir(do="OPEN", nom=k)
        if self.do == "MENU":
            bpy.ops.wm.call_menu(name="AK_MT_voir_compos")
        elif self.do == "SWIPE":
            self.deplace(v, s, r, dx, dy)
        else:
            f = {"NEAR": 1.2, "FAR": 1 / 1.2}.get(self.do) or math.exp(-dx / 125 if self.do == "PINCH" else dy * .004)
            voir.zoome(v, s, r, voir.echelle(v, s, r) * f, event.mouse_region_x, event.mouse_region_y)
        self.suite(context)
        return {"FINISHED"}

    @staticmethod
    def deplace(v, s, r, dx, dy):
        if not v.zoom:
            v.zoom, v.centre = voir.echelle(v, s, r), (0.0, 0.0)
        v.centre = v.centre[0] + dx, v.centre[1] + dy

    def suite(self, context):
        _vie["bouge"] = _vie["tire"] = time.perf_counter()
        context.area.tag_redraw()

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            if self.x != event.mouse_x or self.y != event.mouse_y:
                dx, dy = event.mouse_x - self.x, event.mouse_y - self.y
                if self.do == "TURN":
                    self.v.tours[self.v.vue] = vues3d.tourne(self.v.angle(), dx, dy)
                else:
                    self.deplace(self.v, self.s, self.r, dx, dy)
                self.x, self.y = event.mouse_x, event.mouse_y
                self.suite(context)
        elif event.type == self.bouton and event.value == "RELEASE" or event.type == "ESC":
            for q in context.area.regions if self.do == "TURN" else ():
                q.tag_redraw()                          # le nom de la vue, dans la barre
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


def redessine():
    for _k, _w, a, _r in voir.zones():
        a.tag_redraw()


FIND = [("Nouveau viewer", "second viewer, deuxième vue, plusieurs viewers, cadenas, verrouiller, new viewer, lock", "nemo_kit.voir", {"do": "NEW"}, 0)]
HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _frame), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _loaded), ("save_pre", _saving))
SOURIS = (("TURN", "LEFTMOUSE", "PRESS"), ("PAN", "LEFTMOUSE", "PRESS"), ("OPEN", "LEFTMOUSE", "DOUBLE_CLICK"), ("PAN", "MIDDLEMOUSE", "PRESS"), ("MENU", "RIGHTMOUSE", "PRESS"), ("NEAR", "WHEELUPMOUSE", "PRESS"), ("FAR", "WHEELDOWNMOUSE", "PRESS"),
          ("ZOOM", "TRACKPADPAN", "ANY"), ("PINCH", "TRACKPADZOOM", "ANY"), ("SWIPE", "TRACKPADPAN", "ANY"))
classes = AK_MT_voir_compos, AK_OT_voir, AK_OT_voir_souris


def register():
    global _poignee
    for c in classes:
        bpy.utils.register_class(c)
    if bpy.app.background:
        return
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    _poignee = bpy.types.SpaceImageEditor.draw_handler_add(_peint, (), "WINDOW", "POST_PIXEL")
    maps = bpy.context.window_manager.keyconfigs.addon.keymaps
    for do, t, v in SOURIS:                             # l'outil de cet éditeur, une pipette, prendrait le clic avant « Image »
        km = maps.new(name="Image Editor Tool: Sample" if t == "LEFTMOUSE" else "Image", space_type="IMAGE_EDITOR")
        i = km.keymap_items.new("nemo_kit.voir_souris", t, v, shift=do == "SWIPE", alt=do == "TURN")
        i.properties.do = do
        _keys.append((km, i))
    _vie["marche"] = True
    bpy.app.timers.register(_tour, first_interval=1.0, persistent=True)


def unregister():
    global _poignee
    _vie["marche"] = False
    if bpy.app.timers.is_registered(_tour):
        bpy.app.timers.unregister(_tour)
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if _poignee:
        bpy.types.SpaceImageEditor.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    voir.etat.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
