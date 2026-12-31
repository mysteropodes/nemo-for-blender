"""Les touches et les boutons du mode Edit, et le petit volet qui renomme"""
import time
import bpy
from . import apercu_lecture, edit_faire as F, edit_mode as M, edit_outils as O, edit_raccourcis as R, edit_range as er, edit_sons as N, edit_souris, sons_ecoute, touches_base
from .edit_plan import trouve
from .machine import CMD

OUTILS = (("V", "Sélection", "RESTRICT_SELECT_OFF"), ("C", "Couper un plan", "SEQ_SPLITVIEW"), ("H", "Se promener", "VIEW_PAN"), ("M", "Nouveau montage : cliquer dans le plan", "SEQUENCE"),
          ("Z", "Tracer une zone. Avec des montages dedans, elle fait une compo", "SELECT_SET"), ("N", "Note", "TEXT"))
TOUCHES = [*((k, k, ()) for k, _n, _i in OUTILS), ("AIMANT", "S", ()), ("SONS", "S", ("shift",)), ("TOUT", "F", ()), ("PIOCHER", "TAB", ()), ("RETIRER", "DEL", ()), ("RETIRER", "BACK_SPACE", ()), ("REFERMER", "DEL", ("shift",)),
           ("REFERMER", "BACK_SPACE", ("shift",)), ("ENGLOBER", "G", (CMD,)), ("COUPER", "D", (CMD, "shift")), ("ECHAP", "ESC", ()), ("DEBUT", "HOME", ()), ("PLUS", "NUMPAD_PLUS", ()), ("PLUS", "EQUAL", ()),
           ("MOINS", "NUMPAD_MINUS", ()), ("MOINS", "MINUS", ()), ("AVANT", "LEFT_ARROW", ()), ("APRES", "RIGHT_ARROW", ()), ("AVANT10", "LEFT_ARROW", ("shift",)), ("APRES10", "RIGHT_ARROW", ("shift",))]
GRANDES = {(k, tuple(sorted(m))): d for d, k, m in R.TOUCHES}      # ces touches n'existent que dans un montage ouvert ; M et N y changent de rôle
AIDES = {**{k: f"{n} ({k})" for k, n, _i in (*OUTILS, *O.GRAND)}, **R.AIDES, "AIMANT": "Aimant : les plans et les éléments s'alignent entre eux (S)", "TOUT": "Tout voir (F)", "SONS": "La bibliothèque de sons : chercher, écouter, glisser sur un montage (Maj S)", "ENGLOBER": "Enfermer les éléments choisis dans une zone (Ctrl ou Cmd+G)",
         "PIOCHER": "Sortir du montage pour attraper un élément ; tu y reviens dès que tu l'as posé (Tab)", "RANGER": "Ranger les éléments choisis en grille", "PLUS": "Zoomer", "MOINS": "Dézoomer", "SORTIR": "Revenir au bac à sable (Échap)",
         "FILM": "Montrer dans la vue le film entier, ou seulement ce montage"}
_items = []


# ---------------------------------------------------------------- ce que fait chaque commande
def piocher(context):
    """Sort du montage pour montrer les éléments, puis y revient une fois l'un d'eux posé"""
    i, p = M.vue.ouvert, er.mesure()
    if i is None:
        if trouve(p.d, M.E["dernier"]):
            M.entre(context, M.E["dernier"])
        return
    if i[0] == "z":
        return M.sort_du_montage()
    r = p.tout([trouve(p.d, i), *p.d["cartes"]])
    M.sel.clear()
    M.sort_du_montage(M.vue.cadre(r, .92))
    M.E["piocher"] = i
    F.dis(f"Attrape un élément et pose-le sur {M.scene_de(i).name} : tu y reviens aussitôt.")


def film(context):
    """La vue montre le film de la zone, au même moment, ou revient au montage"""
    s, p = context.scene, er.mesure()
    if s.get(er.FILM):
        for e in p.d["edits"]:
            t = M.tete(e["id"])
            if t is not None:
                return M.montre(context, e["id"], t)
        return None
    i = numero(p, s)
    z = p.zone_de(trouve(p.d, i), True) if i else next((z for z in p.d["zones"] if z["compo"]), None)
    if z is None:
        return F.dis("Aucun film : enferme des montages dans une zone, puis relie-les.")
    if M.scene_de(z["id"]) is None:
        F.accorde()
    q = next((q for q in p.film(z)[0] if q[0]["id"] == i), None)
    return M.montre(context, z["id"], (q[1] if q else 0) + (M.tete(i) or 0 if q else 0))


def numero(p, s):
    return next((e["id"] for e in p.d["edits"] if M.scene_de(e["id"]) == s), None)


def _zoom(context, f):
    v, x, y = M.vue, M.vue.W / 2, M.vue.H / 2
    p = er.mesure()
    o = next((o for o in F.choisis(p) if o["id"][0] == "e"), None)
    if o and not v.ouvert:                              # le montage choisi reste sous les yeux
        r = v.ecran(p.rect(o))
        x, y = max(0, min(v.W, r[0] + r[2] / 2)), max(0, min(v.H, r[1] + r[3] / 2))
    M.zoome(context, f, x, y)


def _pas(context, n):
    s = context.scene
    s.frame_set(max(s.frame_start, min(s.frame_end, s.frame_current + n)))


def _echap(_context):
    if M.E["outil"] != "V":
        O.change("V")
    elif M.E.get("trou"):
        M.E["trou"] = None
    elif M.sel:
        M.sel.clear()
    elif M.vue.ouvert:
        M.sort_du_montage()


FAIT = {"AIMANT": lambda c: M.E.update(aimant=not M.E["aimant"]), "TOUT": lambda c: M.tout_voir(), "SONS": lambda c: N.ouvre(), "PIOCHER": piocher, "RETIRER": lambda c: R.trou(c) or F.retirer(), "REFERMER": lambda c: R.trou(c) or F.retirer(True), "ENGLOBER": lambda c: F.englober(),
        "COUPER": lambda c: F.couper(), "ECHAP": _echap, "DEBUT": lambda c: c.scene.frame_set(c.scene.frame_start), "PLUS": lambda c: _zoom(c, 1.35), "MOINS": lambda c: _zoom(c, 1 / 1.35), "RANGER": lambda c: F.ranger(),
        "SORTIR": lambda c: M.sort_du_montage(), "FILM": film, "AVANT": lambda c: _pas(c, -1), "APRES": lambda c: _pas(c, 1), "AVANT10": lambda c: _pas(c, -10), "APRES10": lambda c: _pas(c, 10)}


class AK_OT_edit_fait(bpy.types.Operator):
    "Commande du mode Edit"
    bl_idname = "nemo_kit.edit_fait"
    bl_label = "Edit"
    bl_options = {"INTERNAL"}
    do: bpy.props.StringProperty()
    i: bpy.props.StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return M.ici(context.area)

    @classmethod
    def description(cls, _context, q):
        return AIDES.get(q.do, "")

    def execute(self, context):
        grand, outils = O.grand(), {o[0] for o in (O.GRAND if O.grand() else OUTILS)}
        do = "MARQUE" if grand and self.do == "M" else self.do
        if do not in {"AVANCE", "RECULE", "ARRETE"}:
            R.arrete()
        if do == "ENTRER":
            M.entre(context, self.i)
        elif do in FAIT:
            FAIT[do](context)
        elif grand and do in R.FAIT:
            R.FAIT[do](context)
        elif do in outils:
            O.change(do)
        else:
            return {"PASS_THROUGH"}
        M.redessine()
        return {"FINISHED"}


class AK_OT_edit_espace(bpy.types.Operator):
    "Espace tapée : lecture ou arrêt. Tenue : tirer déplace le plan"
    bl_idname = "nemo_kit.edit_espace"
    bl_label = "Lecture ou main"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return M.ici(context.area)

    def invoke(self, context, event):
        if event.is_repeat:
            return {"FINISHED"}
        self.t, self.tenu, self.bouge = time.monotonic(), None, False
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if context.area is None or event.type == "ESC" or event.type == "SPACE" and event.value == "RELEASE":
            context.window.cursor_modal_restore()
            if event.type == "SPACE" and not self.bouge and time.monotonic() - self.t < .4:
                R.arrete()
                if sons_ecoute.ici()[0]:                # d'abord faire taire le son qu'on écoutait
                    sons_ecoute.arrete()
                else:
                    apercu_lecture.joue(context)
            return {"FINISHED"}
        if event.type == "LEFTMOUSE":
            self.tenu = edit_souris.pos(context, event) if event.value != "RELEASE" else None
            self.bouge = True
            context.window.cursor_modal_set("HAND")
        elif event.type == "MOUSEMOVE" and self.tenu:
            x, y = edit_souris.pos(context, event)
            edit_souris.defile(self.tenu[0] - x, self.tenu[1] - y)
            self.tenu = x, y
        elif event.type == "TIMER":
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}


class AK_OT_edit_nomme(bpy.types.Operator):
    "Écrire une note, ou donner un autre nom"
    bl_idname = "nemo_kit.edit_nomme"
    bl_label = "Nom"
    bl_options = {"INTERNAL"}
    quoi: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    texte: bpy.props.StringProperty(name="Texte", options={"SKIP_SAVE"})

    def invoke(self, context, _event):
        o, s = trouve(er.lis(), self.quoi), M.scene_de(self.quoi)
        if o is None:
            return {"CANCELLED"}
        self.texte = o["t"].replace("\n", " / ") if self.quoi[0] == "n" else s.name if s else o["n"]
        return context.window_manager.invoke_props_dialog(self, width=320, title="Note" if self.quoi[0] == "n" else "Renommer", confirm_text="Écrire" if self.quoi[0] == "n" else "Renommer")

    def draw(self, _context):
        self.layout.activate_init = True
        self.layout.prop(self, "texte", text="")

    def execute(self, _context):
        o, s, t = trouve(er.lis(), self.quoi), M.scene_de(self.quoi), self.texte.strip()
        if o is None or not t and self.quoi[0] != "n":
            return {"CANCELLED"}
        if self.quoi[0] == "n":
            o["t"] = t.replace(" / ", "\n")
        elif s:
            s.name = t
        if self.quoi[0] == "z":
            o["n"] = s.name if s else t
        F.fini("Note" if self.quoi[0] == "n" else "Renommer")
        return {"FINISHED"}


# ---------------------------------------------------------------- les touches
def prise(context, event):
    """Cette touche est-elle à nous, plutôt qu'au relais des volets ?"""
    mods = {n for n in ("ctrl", "alt", "shift", "oskey") if getattr(event, n)}
    return M.ici(context.area) and (any(k == event.type and set(m) == mods for _d, k, m in TOUCHES) or O.grand() is not None and (event.type, tuple(sorted(mods))) in GRANDES)


def _touches():
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    km = kc.keymaps.new(name="Node Generic", space_type="NODE_EDITOR")
    a = touches_base.add
    deja = {(k, m) for _d, k, m in TOUCHES}
    for do, k, m in (*TOUCHES, *(q for q in R.TOUCHES if q[1:] not in deja)):
        a(_items, km, "nemo_kit.edit_fait", k, m, {"do": do})
        if k.endswith("_ARROW"):                        # Blender lit ces touches avant nous, pour changer d'image
            a(_items, kc.keymaps.new(name="Frames", space_type="EMPTY"), "nemo_kit.edit_fait", k, m, {"do": do})
    a(_items, km, "nemo_kit.edit_espace", "SPACE")
    plat = kc.keymaps.new(name="View2D", space_type="EMPTY")        # Blender y traite la molette, le pavé et le bouton du milieu avant de nous regarder
    for k in ("LEFTMOUSE", "MIDDLEMOUSE"):
        for v in ("PRESS", "DOUBLE_CLICK"):
            _items.extend((m, m.keymap_items.new("nemo_kit.edit_souris", k, v, any=True)) for m in ((km, plat) if k == "MIDDLEMOUSE" else (km,)))
    for k in ("WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"):
        _items.extend((m, m.keymap_items.new("nemo_kit.edit_roue", k, "ANY", any=True)) for m in (km, plat))
    a(_items, km, "nemo_kit.edit_menu", "RIGHTMOUSE")
    _items.append((km, km.keymap_items.new("nemo_kit.edit_survol", "MOUSEMOVE", "ANY", any=True)))


CLS = (AK_OT_edit_fait, AK_OT_edit_espace, AK_OT_edit_nomme)


def register():
    from . import touches_volets
    for c in CLS:
        bpy.utils.register_class(c)
    touches_volets.ailleurs.append(prise)
    _touches()


def unregister():
    from . import touches_volets
    touches_base.clear(_items)
    if prise in touches_volets.ailleurs:
        touches_volets.ailleurs.remove(prise)
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
