"""Barre flottante : la souris qui va vers le menu ouvert passe sur les boutons voisins sans le changer, même lentement.
Tant qu'elle reste dans le triangle qui va du bouton quitté au menu, et qu'elle bouge, le menu tient."""
import bpy

REST, LOOKS = .5, 5                                     # arrêtée plus longtemps que ça sur un autre bouton : c'est lui qu'elle voulait. On regarde en plusieurs fois :
                                                        # si Blender met une demi-seconde à redessiner, la souris a bougé sans qu'il l'ait encore vu
seen = {"from": None, "menu": None}                     # où la souris a quitté le bouton du menu ouvert ; cadre du menu à l'écran
_last = [None, 0]                                       # la dernière place de la souris, et combien de regards l'y ont trouvée


def inside(a, box, x, y):
    """Vrai dans le triangle qui va de a au bord du menu"""
    if box[1] <= a[1] <= box[3]:
        return False
    edge = box[3] if a[1] > box[3] else box[1]
    k, pixel = (a[1] - y) / (a[1] - edge), 1 / abs(a[1] - edge)      # la souris compte en pixels entiers : un de marge, au départ aussi, où une main lente reste à la même hauteur
    near = min(1.0, k + pixel)
    return near > -1e-6 and k <= 1 and a[0] + (box[0] - a[0]) * near - 2 <= x <= a[0] + (box[2] - a[0]) * near + 2


def choose(over, h, at):
    """Le menu à montrer quand la souris est en at, sur h"""
    was, tile, at = over["open"], h[1] if h and h[0] == "tile" else "", tuple(at)
    if at != _last[0]:
        _last[:] = at, 0
    if tile and tile == was:
        seen["from"] = at
        return was
    box = seen["menu"]
    if was and box and box[0] <= at[0] <= box[2] and box[1] <= at[1] <= box[3]:
        seen["from"] = None                             # arrivée
        return was
    if was and seen["from"] and box and inside(seen["from"], box, *at) and _last[1] < LOOKS:
        if not bpy.app.timers.is_registered(_later):
            _later.over = over
            bpy.app.timers.register(_later, first_interval=REST / LOOKS)
        return was
    if h and not tile and h[0] not in {"handle", "grip", "fold"}:
        return was                                      # entre deux boutons
    seen["from"] = at if tile else None
    return tile


def _later():
    """La souris s'est arrêtée en route : rien ne le dit à la barre, il faut y revenir"""
    over = _later.over
    if not seen["from"] or not over["open"]:
        return None
    _last[1] += 1
    if _last[1] < LOOKS:
        return REST / LOOKS
    h = over["hot"]
    over["open"], seen["from"] = h[1] if h and h[0] == "tile" else "", None
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()
    return None


def forget():
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
    seen.update({"from": None, "menu": None})
