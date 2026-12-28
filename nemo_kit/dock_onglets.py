"""Ce qu'on peut prendre dans une zone pour la déplacer : les points du titre d'un volet, un onglet, le bas de la bande d'onglets pour tout le groupe, l'en-tête de la compo, de la timeline ou de Kease.
Blender ne dit pas où il a dessiné ses onglets : on refait son calcul (interface_panel.cc, panel_category_tabs_draw)."""
import blf
import bpy
from . import docking, onglets_icones, panes, peek, voir, zones

bande = onglets_icones.bande                            # largeur de la bande d'onglets, en points d'interface


def region_volets(context):
    r = context.region
    return r if context.area and r and r.type == "UI" and panes.side_of(context.area) else None


def montres(r):
    """Les onglets que Blender montre dans cette région, dans son ordre à lui, ou [] s'il ne le dit pas. Il ne les donne que dans son refus d'un nom inconnu"""
    try:
        r.active_panel_category = "§"
    except TypeError as e:
        return str(e).partition(" not found in ('")[2].rpartition("')")[0].split("', '")
    except AttributeError:
        pass                                            # région pas encore dessinée
    return []


def visibles(g, r, context):
    """Les onglets de ce groupe qu'on voit, de haut en bas. Sans réponse de Blender : ceux dont un volet au moins s'affiche en ce moment"""
    noms, out = {t[0] for t in docking._now["G"].get(g, ())}, []
    L = [n for n in montres(r) if n in noms]
    if L:
        return L
    for t in docking._now["G"].get(g, ()):
        for k in t[1]:
            c = docking._class.get(k)
            try:
                if c and (not hasattr(c, "poll") or c.poll(context)):
                    out.append(t[0])
                    break
            except (AttributeError, TypeError, RuntimeError):
                pass
    return out


def onglets(g, r, context):
    """[(nom, y bas, y haut)] des onglets, du haut vers le bas, en pixels de la région"""
    L, u = visibles(g, r, context), context.preferences.system.ui_scale
    if len(L) < 2:                                      # un seul onglet : Blender ne le dessine pas
        return []
    blf.size(0, context.preferences.ui_styles[0].widget.points * u)
    marge, entre = round(6 * u) + 2 * max(1, round(context.preferences.system.pixel_size)), round(4 * u)
    carre = round(bande() * u) - 3 if onglets_icones.actif() else 0      # en icônes, tous les onglets ont la même hauteur
    out, y = [], r.height - entre
    for n in L:
        h = carre or round(blf.dimensions(0, n)[0]) + 2 * marge
        out.append((n, y - h, y))
        y -= h + entre
    if y < 0:                                           # la bande ne tient pas : Blender la serre, ou la fait défiler
        k = r.height / (r.height - y)
        out = [(n, r.height - (r.height - a) * k, r.height - (r.height - b) * k) for n, a, b in out]
    return out


def bord(r):
    """Où finissent les volets et où commence la bande d'onglets"""
    u = bpy.context.preferences.system.ui_scale
    return max((q[3] for q in peek.panels(r)), default=r.width - bande() * u)


def quoi(context, x, y):
    """Ce qu'on tient en appuyant là, ou None : le reste appartient à Blender"""
    r = region_volets(context)
    if r is None or not docking._now:
        return None
    u, g, L = context.preferences.system.ui_scale, panes.side_of(context.area), peek.panels(r)
    q = next((q for q in L if q[5] <= y <= q[4] and q[3] - 19 * u <= x <= q[3]), None)
    k = docking.name(q[0]) if q else None
    if k:
        return "volet", k
    T = onglets(g, r, context)
    if x < r.width - bande() * u or not T:
        return None
    n = next((n for n, a, b in T if a <= y <= b), None)
    if n:
        return "onglet", g, n
    return ("zone", g) if y < T[-1][1] else None


def titre(context, x, y):
    """Le volet dont le titre est là, hors de ses points"""
    r = region_volets(context)
    q = next((q for q in peek.panels(r) if q[5] <= y <= q[4] and q[1] <= x <= q[3]), None) if r else None
    return docking.name(q[0]) if q else None


def rang(g, r, y, context):
    """Où un onglet lâché à cette hauteur irait dans la bande : (rang dans le groupe, hauteur du trait), ou (None, None) après le dernier"""
    T = onglets(g, r, context)
    noms = [t[0] for t in docking._now["G"].get(g, ())]
    for n, a, b in T:
        if y > (a + b) / 2:
            return noms.index(n), b + 2
    return None, T[-1][1] - 2 if T else None


def zone_de(w, x, y):
    """(nom, zone) sous la souris dans cette fenêtre"""
    return next(((k, a) for k, a in zones.zones(w.screen).items() if a.x <= x < a.x + a.width and a.y <= y < a.y + a.height), (None, None))


def tete(context):
    """La zone dont on est dans l'en-tête : la compo, la timeline ou Kease, ou None"""
    a, r = context.area, context.region
    if a is None or r is None or r.type != "HEADER" or panes.side_of(a):
        return None
    k = next((k for k, q in zones.zones(context.window.screen).items() if q == a), "")
    return k if k in ("VIEW", "TIME", "KEASE") or voir.est(k) else None


def prise(context, x, vide):
    """La zone que ce point de son en-tête permet de tenir, ou None. vide : aucun bouton n'a pris le clic. Sinon, seulement ses deux bouts, les points et le coin d'en face : là, Blender couperait la zone en deux avant qu'on sache s'il y a un bouton"""
    k = tete(context)
    return k if k and (vide or min(x, context.region.width - x) < 12 * context.preferences.system.ui_scale) else None
