"""Les gestes du panneau des sons : écouter, chercher, ranger, et glisser un son sur un montage"""
import os
import sys
import time
import bpy
from bpy.props import CollectionProperty, StringProperty
from . import edit_clips as ec, edit_depot, edit_faire as F, edit_mode as M, edit_range as er, edit_sons as N, edit_souris, nom_saisie, sons_biblio as B, sons_ecoute as Ec
from .edit_place import borne

P = N.P
_clic = {"t": 0.0, "k": None}


class _Tenu:                                            # un son tenu à la main, comme un élément du panneau Projet
    kind = "SOUND"

    def __init__(self, x):
        self.ids = [x]


def pose_tete(q):
    """Pose ce son à la tête de lecture du montage ouvert ou choisi, sur la première piste libre"""
    c = M.sel[0] if len(M.sel) == 1 else ("",)
    i = M.vue.ouvert or (c[0] if c[0][:1] == "e" else c[1] if c[0] == "clip" else None)
    t = M.tete(i) if i else None
    if t is None:
        return F.dis("Glisse-le sur un montage, ou choisis d'abord un montage.")
    x = B.ouvre(q)
    d, m, V = er.duree(x), M.montage(i), ec.verrous(M.scene_de(i))
    a = m.image(t)
    b = a + max(1, round(d * m.ips)) - 1
    r = next((r for r, g in enumerate(m.pistes) if g == "a" and m.nom(r) not in V and ec.place_libre(m, True, m.piste(r)[1], a, b)), None)
    if F.poser(x, {"m": i, "rang": len(m.pistes) - 1 if r is None else r, "s": t, "d": d, "neuve": r is None}):
        B.servi(q)
        F.fini("Poser un son")


def ecoute(q, part=0.0):
    P["choisi"] = q["chemin"]
    if not Ec.joue(q["chemin"], part, B.etat()["force"]):
        F.dis("Ce fichier ne se lit pas.")


def saisit(quoi=""):
    """Le clavier va au champ de recherche (« champ »), à la liste (« liste »), ou revient au montage"""
    avant, P["saisie"], P["touche"] = P["saisie"], quoi, time.monotonic()
    if quoi and not avant:
        bpy.ops.nemo_kit.edit_sons_ecrit("INVOKE_DEFAULT")


class AK_OT_edit_sons_souris(bpy.types.Operator):
    "Clic : écouter. Glisser sur un montage : le poser. Double-clic : le poser à la tête de lecture"
    bl_idname = "nemo_kit.edit_sons_souris"
    bl_label = "Sons"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        self.x, self.y = edit_souris.pos(context, event)
        k = N.sous(self.x, self.y)
        if k is None:
            return {"PASS_THROUGH"}
        self.k, self.r, self.bouge, self.tenu, self.q = k, N.cadre(), False, None, N.liste()[k[1]] if k[0] in {"son", "joue", "onde", "etoile"} else None
        if k[0] in {"champ", "vide"}:
            if k[0] == "vide":
                P["champ"].set("")
            saisit("champ")
            P["champ"].every()
        elif k[0] in {"son", "joue", "onde", "etoile", "ou", "source", "rayon"}:
            saisit("liste")
        else:
            saisit()
        if k[0] in {"ou", "source", "rayon"}:
            P["ou"] = k[1]
        elif k[0] == "etoile":
            B.etoile(self.q)
        elif k[0] == "survol":
            B.etat()["survol"] = not B.etat()["survol"]
            B.garde()
        elif k[0] == "ferme":
            N.ouvre(False)
        elif k[0] == "lie":
            bpy.ops.nemo_kit.sons_lie("INVOKE_DEFAULT")
        elif k[0] == "importe":
            bpy.ops.nemo_kit.sons_importe("INVOKE_DEFAULT")
        elif k[0] in {"tete", "coin", "volume", "son", "joue", "onde"}:
            if k[0] == "volume":
                self.regle()
            M.redessine()
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        M.redessine()
        return {"FINISHED"}

    def regle(self):
        v = N.Place().volume
        B.etat()["force"] = borne((self.x - v[0]) / v[2], 0, 1)
        Ec.force(B.etat()["force"])

    def modal(self, context, event):
        fini = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.laisse(context)
            if self.k[0] in {"tete", "coin"}:
                N.place(self.r)
        elif fini:
            self.lache(context, event)
        elif event.type in {"MOUSEMOVE", "LEFT_CTRL", "RIGHT_CTRL", "OSKEY"}:
            self.suit(context, event)
            return {"RUNNING_MODAL"}
        else:
            return {"RUNNING_MODAL"}
        M.redessine()
        return {"FINISHED"}

    def suit(self, context, event):
        x, y = edit_souris.pos(context, event) if M.ici(context.area) else (self.x, self.y)
        dx, dy, r = x - self.x, y - self.y, self.r
        self.bouge = self.bouge or max(abs(dx), abs(dy)) > 4
        if self.k[0] == "volume":
            self.x = x
            self.regle()
        elif self.k[0] == "tete":
            N.place((r[0] + dx, r[1] + dy, r[2], r[3]))
        elif self.k[0] == "coin":
            N.place((r[0], r[1], r[2] + dx, r[3] + dy))
        elif self.bouge:
            self.porte(context, event)
        M.redessine()

    def porte(self, context, event):
        """Le son suit la souris ; le montage dessous montre où il irait"""
        if self.tenu is None:
            Ec.arrete()
            saisit()
            self.avant = set(bpy.data.sounds)
            try:
                self.tenu = _Tenu(B.ouvre(self.q))
            except RuntimeError as e:
                self.tenu = False
                F.dis(str(e))
        if not self.tenu:
            return
        if self.dessus(context, event):                 # encore au-dessus du panneau : rien à poser
            edit_depot.oublie()
            context.window.cursor_modal_set("HAND")
        else:
            vu = edit_depot.vise(context, event, [self.tenu])
            context.window.cursor_modal_set("CROSSHAIR" if vu else "STOP")

    def dessus(self, context, event):
        q = edit_depot.zone(context, event)
        return q is not None and N.sous(*q) is not None

    def lache(self, context, event):
        k = self.k[0]
        if k in {"tete", "coin", "volume"}:
            B.garde()
            return
        if self.bouge:
            pose = self.tenu and not self.dessus(context, event) and edit_depot.lache(context, event, [self.tenu])
            if pose:
                B.servi(self.q)
            self.laisse(context)
            return
        cle, t = self.q["chemin"], time.monotonic()
        deux = k == "son" and _clic["k"] == cle and t - _clic["t"] < context.preferences.inputs.mouse_double_click_time / 1000 + .1
        _clic.update(t=0.0 if deux else t, k=cle)
        if deux:
            Ec.arrete()
            pose_tete(self.q)
        elif k == "onde":
            ecoute(self.q, self.k[2])
        elif Ec.ici()[0] == cle:
            Ec.arrete()
        else:
            ecoute(self.q)

    def laisse(self, context):
        """Le geste s'arrête. Un son qui n'a servi à rien ne reste pas dans le projet"""
        edit_depot.oublie()
        context.window.cursor_modal_restore()
        x = self.tenu.ids[0] if self.tenu else None
        if x is not None and x not in self.avant and not x.users:
            bpy.data.sounds.remove(x)
        self.tenu = None


class AK_OT_edit_sons_ecrit(bpy.types.Operator):
    "Écrire dans la recherche des sons. Flèches : passer d'un son à l'autre en l'écoutant. Entrée : le poser"
    bl_idname = "nemo_kit.edit_sons_ecrit"
    bl_label = "Chercher un son"
    bl_options = {"INTERNAL"}

    def invoke(self, context, _event):
        self.f, self.touch = P["champ"], 0.0
        self.minuteur = context.window_manager.event_timer_add(.5, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        P["saisie"] = ""
        context.window_manager.event_timer_remove(self.minuteur)

    command = nom_saisie.Name.command

    def modal(self, context, event):
        if not P["saisie"] or not N.montre():
            self.cancel(context)
            M.redessine()
            return {"FINISHED", "PASS_THROUGH"}
        k = event.type
        if k == "TIMER":
            M.redessine()
            return {"PASS_THROUGH"}
        if k in {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"} and event.value == "PRESS":
            q = edit_depot.zone(context, event)
            if q is None or N.sous(*q) is None:         # cliquer ailleurs rend le clavier
                P["saisie"] = ""
            return {"PASS_THROUGH"}
        if k.startswith(("MOUSE", "WHEEL", "TRACKPAD", "INBETWEEN", "WINDOW", "TIMER", "LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE")) or k in {"NONE", "ACTIONZONE_AREA"}:
            return {"PASS_THROUGH"}
        if event.value != "PRESS":
            return {"RUNNING_MODAL"}
        if not self.touche(context, event):
            P["saisie"] = ""
            return {"PASS_THROUGH"}
        M.redessine()
        return {"RUNNING_MODAL"}

    def touche(self, context, event):
        """Fait ce que dit cette touche → faux si elle est pour le montage"""
        k, champ, q = event.type, P["saisie"] == "champ", B.fiche(P["choisi"]) if P["choisi"] else None
        P["touche"] = time.monotonic()
        if not champ:                                   # un clic dans la liste ne garde le clavier que tant que la souris est dessus
            z = edit_depot.zone(context, event)
            if z is None or N.sous(*z) is None:
                return False
        if k in {"UP_ARROW", "DOWN_ARROW"}:
            self.pas(1 if k == "DOWN_ARROW" else -1)
        elif k in {"RET", "NUMPAD_ENTER"}:
            if q in N.liste():
                Ec.arrete()
                pose_tete(q)
        elif k == "ESC":
            if champ and P["champ"].text:
                P["champ"].set("")
            else:
                P["saisie"] = ""
        elif k == "SPACE" and not (champ and P["champ"].text):
            if Ec.ici()[0]:
                Ec.arrete()
            elif q:
                ecoute(q)
        elif champ:
            cmd = event.oskey if sys.platform == "darwin" else event.ctrl
            nom_saisie.Name.key(self, k, event.unicode, event.shift, event.alt, cmd, event.ctrl)
        else:
            return False
        return True

    def pas(self, d):
        L = N.liste()
        if L:
            n = next((n for n, q in enumerate(L) if q["chemin"] == P["choisi"]), -1 if d > 0 else len(L))
            n = max(0, min(len(L) - 1, n + d))
            N.montre_ligne(n)
            ecoute(L[n])


# ---------------------------------------------------------------- ajouter des sons
class AK_OT_sons_lie(bpy.types.Operator):
    "Ajouter un de tes dossiers de sons, avec ses sous-dossiers. Les fichiers restent où ils sont"
    bl_idname = "nemo_kit.sons_lie"
    bl_label = "Ajouter ce dossier de sons"
    bl_options = {"INTERNAL"}
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    filter_folder: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not B.lie(bpy.path.abspath(self.directory)):
            self.report({"INFO"}, "Ce dossier est déjà dans la bibliothèque")
            return {"CANCELLED"}
        P["ou"] = B.etat()["dossiers"][-1], ""
        M.redessine()
        return {"FINISHED"}


class AK_OT_sons_importe(bpy.types.Operator):
    "Copier des fichiers dans « Mes sons », pour les retrouver dans tous les projets. Les lâcher sur le panneau marche aussi"
    bl_idname = "nemo_kit.sons_importe"
    bl_label = "Ajouter à Mes sons"
    bl_options = {"INTERNAL"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})
    filter_sound: bpy.props.BoolProperty(default=True, options={"HIDDEN"})
    filter_folder: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        N.prend([os.path.join(self.directory, f.name) for f in self.files if f.name] or [self.filepath])
        return {"FINISHED"}


class AK_OT_sons_fait(bpy.types.Operator):
    "Ranger la bibliothèque de sons"
    bl_idname = "nemo_kit.sons_fait"
    bl_label = "Sons"
    bl_options = {"INTERNAL"}
    do: StringProperty()
    v: StringProperty()

    def execute(self, context):
        q = B.fiche(self.v)
        if self.do == "RELIRE":
            B.relire()
        elif self.do == "DELIE":
            B.delie(self.v)
            P["ou"] = "", ""
        elif self.do == "MONTRE":
            bpy.ops.wm.path_open(filepath=os.path.dirname(self.v) if os.path.isfile(self.v) else self.v)
        elif q and self.do == "POSE":
            pose_tete(q)
        elif q and self.do == "ETOILE":
            B.etoile(q)
        elif q and self.do == "GARDE":
            N.prend([self.v])
        M.redessine()
        return {"FINISHED"}


class AK_MT_edit_sons(bpy.types.Menu):
    bl_label = "Sons"

    def draw(self, _context):
        l, k = self.layout, P["menu"] or ("fond",)

        def ligne(texte, do, v="", icone="NONE"):
            o = l.operator("nemo_kit.sons_fait", text=texte, icon=icone)
            o.do, o.v = do, v
        if k[0] == "SOUND":
            q = B.fiche(k[1])
            if q:
                ligne("Poser à la tête de lecture", "POSE", k[1])
                ligne("Retirer des favoris" if B.numero(q) in B.etat()["etoiles"] else "Mettre dans les favoris", "ETOILE", k[1], "SOLO_ON")
                if q["source"] not in {"kit", "moi"}:
                    ligne("Copier dans Mes sons", "GARDE", k[1])
                l.separator()
                ligne("Ouvrir son dossier", "MONTRE", k[1], "FILE_FOLDER")
            return
        if k[0] == "DOSSIER" and k[1] in B.etat()["dossiers"]:
            ligne("Retirer ce dossier de la bibliothèque", "DELIE", k[1], "X")
        if k[0] == "DOSSIER":
            ligne("Ouvrir ce dossier", "MONTRE", k[2], "FILE_FOLDER")
            l.separator()
        l.operator("nemo_kit.sons_lie", text="Ajouter un dossier", icon="NEWFOLDER")
        l.operator("nemo_kit.sons_importe", text="Ajouter des sons", icon="ADD")
        ligne("Relire les dossiers", "RELIRE", icone="FILE_REFRESH")


def menu(x, y):
    """Le clic droit → vrai si la souris est sur le panneau"""
    k = N.sous(x, y)
    if k is None:
        return False
    D = {i: d for i, _n, d in B.sources()}
    if k[0] in {"son", "joue", "onde", "etoile"}:
        P["menu"] = "SOUND", N.liste()[k[1]]["chemin"]
    elif k[0] in {"source", "rayon"}:
        P["menu"] = "DOSSIER", k[1][0], D[k[1][0]]
    else:
        P["menu"] = None
    bpy.ops.wm.call_menu(name="AK_MT_edit_sons")
    return True


CLS = (AK_OT_edit_sons_souris, AK_OT_edit_sons_ecrit, AK_OT_sons_lie, AK_OT_sons_importe, AK_OT_sons_fait, AK_MT_edit_sons)


def register():
    for c in CLS:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
