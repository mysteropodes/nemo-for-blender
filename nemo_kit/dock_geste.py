"""Réarranger les fenêtres à la souris. On prend un volet par les points de son titre, un onglet, tout un groupe par le bas de sa bande d'onglets, la compo, la timeline ou Kease par le vide de leur en-tête ;
ce qui va se passer se voit en bleu avant de lâcher (dock_dessin). Échap annule."""
import bpy
from . import dispo_gestes, dock_bord, dock_dessin, dock_menus, dock_onglets, docking, etapes, fenetres_os, floating, panes, peek, zones
from .dispositions import base, find, groupe, label

BORD = 14                                               # au bord de la fenêtre, en points d'interface
vise = dock_dessin.vise                                 # ce que montre le dessin : {"quoi", "ou", "fen", "boite", "texte"…}
COTES = {"gauche": "à gauche de {}", "droite": "à droite de {}", "haut": "au-dessus de {}", "bas": "au-dessous de {}"}
BORDS = {"gauche": "toute la hauteur, à gauche", "droite": "toute la hauteur, à droite", "haut": "toute la largeur, en haut", "bas": "toute la largeur, en bas"}


# ---------------------------------------------------------------- où tomberait-on
def _nom(quoi):
    return label(quoi[1]) if quoi[0] == "volet" else quoi[2] if quoi[0] == "onglet" else docking.nomme(quoi[1])


def _entre(d, quoi, g, a, x, y, u):
    """Entre deux volets, ou dans la bande d'onglets : la place précise, avec son trait"""
    r = next((r for r in a.regions if r.type == "UI"), None)
    if r is None:
        return None
    rx, ry = x - r.x, y - r.y
    with bpy.context.temp_override(window=vise["fen"], area=a, region=r):
        T = dock_onglets.onglets(g, r, bpy.context)
        if T and rx > r.width - (dock_onglets.bande() + 3) * u and quoi[0] != "zone":
            i, h = dock_onglets.rang(g, r, ry, bpy.context)
            return {"do": "ONGLET", "zone": g, "rang": len(d["G"][g]) if i is None else i}, (r.x + r.width - dock_onglets.bande() * u, r.y + h, r.x + r.width, r.y + h)
    L = [(q, n) for q in peek.panels(r) if (n := docking.name(q[0]))]
    if quoi[0] != "volet" or not L:
        return None
    x1 = max(q[3] for q, _n in L)
    haut = [q[4] for q, _n in L] + [L[-1][0][2]]
    i = min(range(len(haut)), key=lambda i: abs(ry - haut[i]))
    if rx > x1 or abs(ry - haut[i]) > 9 * u:
        return None
    h = r.y + haut[i] + (2 * u if i < len(L) else -3 * u)
    return {"do": "DANS", "zone": g, "onglet": r.active_panel_category, "avant": L[i][1] if i < len(L) else None, "apres": L[-1][1]}, (r.x + L[0][0][1], h, r.x + x1, h)


def _au_bord(d, quoi, w, x, y, u):
    """(distance, cible) si l'on est au bord de la fenêtre : ce qu'on lâche en prend tout le côté"""
    x0, y0, x1, y1 = (f(v) for f, v in zip((min, min, max, max), zip(*((q.x, q.y, q.x + q.width, q.y + q.height) for q in w.screen.areas))))
    D = {"gauche": x - x0, "droite": x1 - x, "bas": y - y0, "haut": y1 - y}
    c = min(D, key=D.get)
    if D[c] > BORD * u:
        return None
    t = dispo_gestes.taille(d, quoi, c, None)
    return D[c], ({"do": "BORD", "cote": c, "fen": ""}, dispo_gestes.moitie((x0, y0, x1, y1), c, t and t * u), None, BORDS[c])


def _cible(d, quoi, w, x, y, u):
    """(où, rectangle bleu, trait, phrase) à cet endroit de cette fenêtre"""
    nom, seule = floating.pane(w), floating.main() == w
    k, a = dock_onglets.zone_de(w, x, y)
    if a is None:
        return None
    r = (a.x, a.y, a.x + a.width, a.y + a.height)
    g, qui = base(k), docking.nomme(k)
    au_bord = _au_bord(d, quoi, w, x, y, u) if seule else None
    if au_bord and au_bord[0] < 5 * u:
        return au_bord[1]
    if groupe(g):
        q = _entre(d, quoi, g, a, x, y, u)
        if q:
            return {**q[0], "fen": nom}, None, q[1], "" if q[0]["do"] == "DANS" else f"onglet, avec {qui}"
    if au_bord:
        return au_bord[1]
    c = dispo_gestes.vise(r, x, y, u)
    if c:
        t = dispo_gestes.taille(d, quoi, c, k)
        return {"do": "COTE", "zone": k, "cote": c, "fen": nom}, dispo_gestes.moitie(r, c, t and t * u), None, COTES[c].format(qui)
    if groupe(g):
        entier = quoi[0] == "zone" and not groupe(quoi[1])
        return {"do": "ECHANGE" if entier else "ONGLET", "zone": g, "fen": nom}, r, None, f"échanger avec {qui}" if entier else f"onglet, avec {qui}"
    if quoi[0] == "zone" and not groupe(quoi[1]):
        return {"do": "ECHANGE", "zone": k, "fen": nom}, r, None, f"échanger avec {qui}"
    return {"do": "FENETRE"}, None, None, "dans sa fenêtre"


def _place(w, x, y, quoi):
    """La fenêtre détachée s'ouvre sous la souris, à la taille de ce qu'on tenait"""
    z = quoi[1] if quoi[0] != "volet" else (find(docking._now, quoi[1]) or ["R"])[0]
    a, k, u = zones.zones(w.screen).get(z), floating.echelle(w), bpy.context.preferences.system.ui_scale
    lw, lh = (a.width / k, a.height / k) if a else (300 * u / k, 420 * u / k)
    if quoi[0] == "volet":
        lh = min(lh, 420 * u / k)
    return fenetres_os.sous_souris(w, x / k, y / k, lw, lh)


class AK_OT_pane_grip(bpy.types.Operator):
    "Déplacer un volet, un onglet ou un groupe"
    bl_idname = "nemo_kit.pane_grip"
    bl_label = "Déplacer un volet"
    bl_options = {"INTERNAL"}
    vide: bpy.props.BoolProperty(options={"SKIP_SAVE", "HIDDEN"})      # aucun bouton n'a pris ce clic : le vide d'un en-tête se tient aussi

    @classmethod
    def poll(cls, context):
        return bool(docking._now) and docking._chez_nous() and (context.area is None or dock_onglets.region_volets(context) is not None or dock_onglets.tete(context) is not None)

    def invoke(self, context, event):
        if not self.vide and dock_onglets.tete(context) is None and dock_bord.tire(context, event):      # le bord d'une colonne passe avant l'onglet d'à côté ; un en-tête garde les points par où on le prend
            return {"FINISHED"}
        if context.area is None:
            return {"PASS_THROUGH"}
        z = dock_onglets.prise(context, event.mouse_region_x, self.vide)
        self.quoi = ("zone", z) if z else dock_onglets.quoi(context, event.mouse_region_x, event.mouse_region_y)
        if self.quoi is None or etapes.occupe():
            return {"PASS_THROUGH"}                     # tout le reste appartient à Blender
        self.x, self.y, self.loin, self.d, self.toute = event.mouse_x, event.mouse_y, False, None, None
        if self.quoi[0] == "onglet":                    # l'onglet passe devant dès l'appui, comme d'habitude
            panes.front(self.quoi[2], self.quoi[1])
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        w, x, y = context.window, event.mouse_x, event.mouse_y
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            if not self.loin and max(abs(x - self.x), abs(y - self.y)) > 5 * context.preferences.system.ui_scale:
                self.loin, self.d = True, docking.a_jour()
                self.toute = floating.nos().get(dispo_gestes.seule_dans(self.d, self.quoi))
                if self.toute:
                    fenetres_os.estompe(self.toute, True, floating.titre(self.toute))
                dock_dessin.montre(True)
                w.cursor_modal_set("HAND")
                context.workspace.status_text_set("Un bord : poser à côté. Le milieu d'un groupe : en onglet. La compo ou le dehors : dans sa fenêtre, comme partout avec Cmd ou Ctrl. Échap : annuler")
            if self.loin:
                self.regarde(w, x, y, event.oskey or event.ctrl)
            return {"RUNNING_MODAL"}
        if self.loin and event.type in {"OSKEY", "LEFT_CTRL", "RIGHT_CTRL"}:
            self.regarde(w, x, y, event.value == "PRESS")
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        but = vise.get("ou")
        self.fin(context)
        if stop:
            return {"CANCELLED"}
        if not self.loin:
            if self.quoi[0] == "volet":
                dock_menus.menu_of[0] = self.quoi[1]
                bpy.ops.wm.call_menu(name="AK_MT_pane")
            return {"FINISHED"}
        self.pose(w, x, y, but)
        return {"FINISHED"}

    def cancel(self, context):
        self.fin(context)

    def fin(self, context):
        """Le geste est fini : plus rien ne reste à l'écran"""
        if self.loin:
            if self.toute:
                fenetres_os.estompe(self.toute, False, floating.titre(self.toute))
            context.window.cursor_modal_restore()
            context.workspace.status_text_set(None)
            dock_dessin.montre(False)

    def regarde(self, w, x, y, dehors=False):
        """Où tomberait-on ? dehors : une touche demande une fenêtre à part"""
        q, X, Y = floating.sous(w, x, y, self.toute)
        vise.clear()
        vise.update(quoi=self.quoi, fen=q, x=X, y=Y, nom=_nom(self.quoi), ou={"do": "FENETRE"}, texte="dans sa fenêtre")
        t = _cible(self.d, self.quoi, q, X, Y, bpy.context.preferences.system.ui_scale) if q and not dehors else None
        if t:
            vise.update(ou=t[0], boite=t[1], trait=t[2], texte=t[3])
        if dispo_gestes.lache(self.d, self.quoi, vise["ou"]) is None:       # rien ne changerait : rien de bleu
            vise.update(ou=None, boite=None, trait=None, texte="")
        dock_dessin.redessine()

    def pose(self, w, x, y, but):
        if but is None:
            return
        if but["do"] == "FENETRE":
            but = {**but, "r": _place(w, x, y, self.quoi)}
        d = dispo_gestes.lache(self.d, self.quoi, but)
        if d:
            docking.commit(d, self.quoi[1] if self.quoi[0] == "volet" else None)


classes = (AK_OT_pane_grip,)
_keys = []


def register():
    for c in classes:
        bpy.utils.register_class(c)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if kc:                                              # « Screen Editing » est lu avant les boutons, « Region Context Menu » après : le vide des en-têtes, sans gêner ce qu'ils contiennent
        for n in ("Screen Editing", "Region Context Menu"):
            km = kc.keymaps.new(name=n, space_type="EMPTY")
            i = km.keymap_items.new("nemo_kit.pane_grip", "LEFTMOUSE", "PRESS")
            i.properties.vide = n == "Region Context Menu"
            _keys.append((km, i))


def unregister():
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
