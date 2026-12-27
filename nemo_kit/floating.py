"""Les fenêtres détachées et ce qu'elles montrent. Chacune porte sur son écran le nom que lui donne la disposition (« W1 »…) ; ce qu'il y a dedans se lit comme dans la principale (zones.py)."""
import bpy
from . import etapes, fenetres_os, kease, panes, units, voir, zones
from .dispositions import dans_ecran
from .fenetres_os import _cocoa_windows, _send, _title  # noqa : les essais s'en servent

PANES = {"L": "Projet et effets", "R": "Propriétés", "KEASE": "Kease", "VIEW": "Composition", "TIME": "Timeline", **{f"V{i}": f"Viewer {i + 1}" for i in range(1, voir.MAX + 1)}}
boutons = []                                            # dessinent un autre bouton que « détacher » dans certains volets ; docking s'inscrit ici
titres = [lambda k: PANES.get(k, k)]                    # le nom d'une zone ; docking y met le sien, il connaît les onglets
_todo, _do = etapes._todo, etapes.fais


_agrandies = {}                                         # fenêtre : son nom, que perd l'écran d'une zone agrandie


def pane(w):
    """Le nom que la disposition donne à cette fenêtre, ou « » si ce n'est pas une des nôtres"""
    if not w.parent:
        return ""
    if w.screen.show_fullscreen:
        return _agrandies.get(w.as_pointer(), "")
    n = _agrandies[w.as_pointer()] = str(w.screen.get("ak_volet", ""))
    return n


def main():
    return bpy.context.window_manager.windows[0]


def _volets(nom):
    """« W1 », ou les noms de la 0.8 : une fenêtre de volets. L'éditeur d'expression, lui, n'en est pas une"""
    return nom[:1] == "W" and nom[1:].isdigit() or nom in PANES or nom.startswith("F:")


def nos():
    """{nom: fenêtre} des fenêtres de volets détachées"""
    return {n: w for w in bpy.context.window_manager.windows[1:] if _volets(n := pane(w))}


def docked(key):
    return zones.zones(main().screen).get(key)


def floating(key):
    return next((w for w in nos().values() if key in zones.zones(w.screen)), None)


def state(key):
    return "FLOAT" if floating(key) else "DOCK" if docked(key) else ""


def titre(w):
    """Le nom affiché par une fenêtre : ce que montre sa plus grande zone"""
    if not _volets(pane(w)):
        return w.screen.name.partition(".")[0]
    return titres[0](next(iter(zones.zones(w.screen)), ""))


ctx = zones.ctx


# ---------------------------------------------------------------- ouvrir, fermer, placer
def ouvre(nom, zone, lieu=None):
    """Ouvre une fenêtre qui montre cette zone, à cette place"""
    w, Z = main(), zones.zones(main().screen)
    a = Z.get(zone) or next((q for k, q in Z.items() if zones.groupe(k) == zones.groupe(zone)), Z["VIEW"])
    old, avant = {q.as_pointer() for q in bpy.context.window_manager.windows}, fenetres_os.liste()
    with ctx(w, a):
        bpy.ops.screen.area_dupli("INVOKE_DEFAULT")
    new = next((q for q in bpy.context.window_manager.windows if q.as_pointer() not in old), None)
    if new is None:
        return
    new.screen["ak_volet"] = nom
    fenetres_os.apprend(new, avant)
    if zone not in zones.zones(new.screen):
        zones.habille(new.screen.areas[0], zone)
    new.screen.name = titre(new)
    hold()
    if lieu:
        fenetres_os.pose(new, dans_ecran(lieu, fenetres_os.ecrans()), titre(new))
    yield .05


def echelle(w):
    """Points de la souris pour une unité de place de fenêtre (2 sur un écran Retina)"""
    return max(1, round(max((a.x + a.width for a in w.screen.areas), default=w.width) / max(1, w.width)))


def sous(w, x, y, sauf=None):
    """(fenêtre, x, y) sous la souris, les fenêtres détachées d'abord : elles sont au-dessus. La souris a le droit de sortir de la fenêtre d'où l'on part : Blender continue de dire où elle est.
    sauf : la fenêtre qu'on déplace, on vise ce qu'il y a dessous"""
    k = echelle(w)
    gx, gy = w.x + x / k, w.y + y / k
    T = fenetres_os.dessus()
    for q in [*sorted(nos().values(), key=lambda q: T.index(titre(q)) if titre(q) in T else len(T)), main()]:
        if q != sauf and 0 <= gx - q.x < q.width and 0 <= gy - q.y < q.height:
            j = echelle(q)
            return q, (gx - q.x) * j, (gy - q.y) * j
    return None, x, y


def place(w, r):
    """Met une fenêtre ouverte à cette place, si elle n'y est pas"""
    la = fenetres_os.lieu(w, titre(w))
    if r and la and any(abs(a - b) > 2 for a, b in zip(la, r)):
        fenetres_os.pose(w, dans_ecran(r, fenetres_os.ecrans()), titre(w))


def entiere(w):
    """Une fenêtre dont une zone est agrandie revient à toutes ses zones"""
    if w.screen.show_fullscreen:
        with ctx(w, w.screen.areas[0]):
            bpy.ops.screen.back_to_previous()
        yield .05


def ferme(nom):
    w = nos().get(nom)
    if w:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()


def hold():
    """Donne son nom à chaque fenêtre détachée et l'accroche à la principale ; rappelée quand Blender rouvre un projet ou remet ses titres"""
    fenetres_os.tient(main(), [(w, titre(w)) for w in bpy.context.window_manager.windows[1:] if pane(w)])


# ---------------------------------------------------------------- chaque onglet a sa compo
_scenes = {}                                            # onglet : la compo qu'il affichait
_last = [None, None]


def keep_scene():
    """Chaque onglet a sa compo. Avec une fenêtre détachée, Blender la perd en changeant d'onglet : il retient celle de l'onglet quitté."""
    w = main()
    ws, s = w.workspace.name, w.scene
    old = bpy.data.scenes.get(_scenes.get(ws, ""))
    if len(bpy.context.window_manager.windows) > 1 and _last[0] not in (None, ws) and _last[1] == s.name and old and old != s and w.workspace.use_pin_scene:
        w.scene = s = old
    _scenes[ws] = s.name
    _last[:] = [ws, s.name]


def forget():
    _scenes.clear()
    _agrandies.clear()
    _last[:] = [None, None]
    fenetres_os.oublie()


# ---------------------------------------------------------------- le bouton des en-têtes
def button(l, context, key):
    """Petit bouton dans l'en-tête d'un volet : le détacher, ou le rattacher"""
    if any(f(l, context) for f in boutons):
        return
    key = panes.side(context) or key
    on = bool(context.window and context.window.parent)
    o = l.operator("nemo_kit.pane", text="", icon="FULLSCREEN_EXIT" if on else "WINDOW", emboss=False)
    o.pane, o.do = key, "DOCK" if on else "FLOAT"


def _kease_button(self, context):
    s = context.space_data
    if s.type == "NODE_EDITOR" and s.tree_type == kease.TREE and units.at_space(main().workspace):
        button(self.layout, context, "KEASE")


def register():
    bpy.types.NODE_HT_header.append(_kease_button)
    panes.veille += [hold, keep_scene]
    panes.ouvert.append(forget)


def unregister():
    for L, f in ((panes.veille, hold), (panes.veille, keep_scene), (panes.ouvert, forget)):
        L.remove(f)
    bpy.types.NODE_HT_header.remove(_kease_button)
