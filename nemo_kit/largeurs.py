"""La largeur d'un volet dans sa zone, et la place des bords entre zones. Blender ne donne aucune commande pour la première et refuse la seconde tant que la souris est au-dessus d'une zone.
On écrit donc deux champs dans la mémoire de Blender, ceux qu'il écrit lui-même quand on tire un bord à la souris. Leur place vient de peek (la description que Blender range dans ses fichiers), et chaque écriture est d'abord vérifiée : au moindre doute, rien n'est écrit."""
import bpy
from . import peek
from .natif import C as ctypes

VOLETS = {"NLA_EDITOR": "UI"}                           # éditeur : la région qui doit remplir toute la zone
BORD = 1                                                # ce qui reste à la région principale : Blender en veut au moins un point
_essais = {}                                            # volets cachés qu'on a déjà fait replacer à cette taille : une fois suffit, sinon l'écran clignoterait


def _large(r):
    """Le champ « largeur » d'une région, en points d'interface, ou None s'il ne dit pas ce qu'on attend"""
    if not peek.ready():
        return None
    F, g = peek.fields("ARegion"), r.as_pointer()
    lu = [ctypes.c_short.from_address(g + F[k]).value for k in ("winx", "winy")]
    q = ctypes.c_short.from_address(g + F["sizex"])
    return q if lu == [r.width, r.height] and 0 <= q.value < 20000 else None


def chez(a):
    """Dans la fenêtre de cette zone. Montrer ou cacher une région replace la zone, et Blender plante s'il ne sait pas dans quelle fenêtre : depuis une minuterie, il ne le sait pas toujours"""
    w = next((w for w in bpy.context.window_manager.windows if w.screen == a.id_data), None)
    return bpy.context.temp_override(window=w, screen=w.screen, area=a) if w else None


def largeur(r):
    q = _large(r)
    return q.value if q else 0


def cache(a):
    """Blender a caché le volet, faute de place à un moment donné : la région principale, vide, prend toute la zone"""
    p = next((r.width for r in a.regions if r.type == "WINDOW"), 0)
    return p > max(4, a.width - 4)


def regle(a, r, points, force=False):
    """Donne sa largeur à une région, puis fait replacer la zone. Vrai si elle a changé. force : replacer même si la largeur retenue est déjà la bonne"""
    q, n, ici = _large(r), int(max(1, min(20000, points))), chez(a)
    if q is None or ici is None or q.value == n and not force:
        return False
    q.value = n
    sp = a.spaces.active                                # la bascule de l'en-tête est le seul réglage qui fait replacer toute la zone
    on = sp.show_region_header
    with ici:
        sp.show_region_header = not on
        sp.show_region_header = on
    return True


def suit():
    """Chaque volet remplit sa zone, quelle que soit sa taille. Vrai si l'un d'eux a changé. La liste des canaux, si elle s'est rouverte, se referme.
    Une largeur retenue plus grande que la zone : Blender cache le volet, et continue de donner la largeur qu'il avait. Il ne le remontre qu'en replaçant la zone"""
    k, out = bpy.context.preferences.system.ui_scale, False
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            r = next((r for r in a.regions if r.type == VOLETS.get(a.type)), None)
            sp = a.spaces.active
            if not r or not sp.show_region_ui or sp.show_region_header or a.width <= 40:
                continue
            if getattr(sp, "show_region_channels", False) and sp.dopesheet.filter_text[:1] == "§":      # la liste des canaux s'est rouverte : elle n'a rien à montrer ici
                with chez(a):
                    sp.show_region_channels = False
                out = True
            ici, vide = a.as_pointer(), cache(a)
            force = vide and _essais.get(ici) != (a.width, k)
            if vide:
                _essais[ici] = (a.width, k)
            else:
                _essais.pop(ici, None)
            if force or abs(a.width - BORD - r.width) > 1 or largeur(r) * k > a.width:
                out |= regle(a, r, (a.width - BORD) / k, force)
    return out


def _sourde(screen):
    """Le champ « région sous la souris » de l'écran, vérifié : vide, ou l'une de ses régions"""
    if not peek.ready():
        return None
    q = ctypes.c_size_t.from_address(screen.as_pointer() + peek.fields("bScreen")["active_region"])
    known = {r.as_pointer() for a in screen.areas for r in a.regions}
    if not hasattr(bpy.types.Window, "global_areas") and "global_areas" not in bpy.types.Window.bl_rna.properties:
        return q                                        # Blender 5.2 ne dit pas quelles régions a la barre du haut : la place du champ, elle, est sûre
    for w in bpy.context.window_manager.windows:
        if w.screen == screen:
            known |= {r.as_pointer() for a in w.global_areas for r in a.regions}
    return q if q.value == 0 or q.value in known else None


def pousse(w, x, y, delta):
    """Déplace le bord qui passe par ce point, comme à la souris"""
    q = _sourde(w.screen)
    if q is None or not round(delta):
        return False
    old, q.value = q.value, 0
    try:
        with bpy.context.temp_override(window=w):
            return "FINISHED" in bpy.ops.screen.area_move("EXEC_DEFAULT", x=round(x), y=round(y), delta=round(delta))
    except RuntimeError:
        return False
    finally:
        q.value = old
