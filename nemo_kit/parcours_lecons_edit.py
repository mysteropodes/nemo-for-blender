"""Les leçons des parcours guidés, suite : le mode Edit, où l'on coupe un montage, le relie à un autre et en fait un film"""
import bpy
from . import edit_clips as ec, edit_dessin_montage as dm, edit_faire as F, edit_mode as M, edit_range as er, parcours_lieux as at
from .edit_place import port
from .edit_plan import trouve
from .edit_plume import Plume
from .parcours_etat import MARK
from .parcours_gestes import Course, S, Step, bigger, every, playing, quiet, yes

ICI = "ak_parcours_montage"                             # sur les deux montages de l'exemple : leur numéro dans le plan
LOIN = 600                                              # ils se posent à cette distance sous ce que le plan montre déjà


# ---------------------------------------------------------------- l'exemple
def _plans(context, s, *L):
    """Des formes l'une après l'autre, deux secondes chacune"""
    for n, (nom, sorte, couleur) in enumerate(L):
        o = at.shape(nom, sorte, 420, (640, 360), couleur)
        ec.sale(s)
        ec.borne(s, ec.lis(s).clip(o.name), s.frame_start + n * 50, s.frame_start + n * 50 + 49)
    ec.accorde(s)


def make(s):
    """Deux montages côte à côte, sous ce qu'il y a déjà dans le bac à sable"""
    w, t = bpy.context.window, er.mesure().tout()
    s.name, s[ec.MONTAGE] = "Début", 1
    x, y = (t[0], t[1] + t[3] + LOIN) if t else (0, 0)
    _plans(bpy.context, s, ("Rond", "ELLIPSE", at.SUN), ("Carré", "RECT", at.SKY))
    d = ec.nouveau(s, "Suite")
    d.name, d[MARK] = "Suite", s[MARK]              # la leçon continue quand il s'affiche
    w.scene = d
    _plans(bpy.context, d, ("Étoile", "STAR", at.LEAF))
    w.scene = s
    for q in (s, d):
        q[ICI] = er.montage(q, x, y)["id"]
        x += 400
    er.ecris()


def montages():
    """Les numéros des deux montages, dans l'ordre"""
    L = sorted((s[ICI] for s in bpy.data.scenes if ICI in s and MARK in s and trouve(er.lis(), s[ICI])), key=lambda i: int(i[1:]))
    if len(L) < 2:
        raise at.Away("Un montage de l'exemple a été supprimé.", "Recommencer la leçon", at.again)
    return L


# ---------------------------------------------------------------- où c'est
def unite():
    """Un point d'interface en pixels ; sans fenêtre, Blender répond zéro"""
    return M.u() or 1


def _place(*R):
    """Ces rectangles du bac à sable, comptés en points depuis le haut"""
    q = M.zone()
    if q is None:
        raise at.Away("Le mode Edit est fermé.", "Ouvrir", sandbox)
    (w, _a, r), u, out = q, unite(), []
    for x, y, b, h in R:
        out += at.place(w, r, x * u, r.height - (y + h) * u, (x + b) * u, r.height - y * u)
    return out


def _rect(i):
    p = er.mesure()
    return M.vue.ecran(p.rect(trouve(p.d, i)))


def opener():
    x, y, w, h = dm.boite_ouvrir(_rect(montages()[0]))
    return _place((x - 4, y - 4, w + 8, h + 8))


def clip():
    i = montages()[0]
    if M.vue.ouvert != i:
        raise at.Away("Le montage est refermé.", "Ouvrir", inside)
    return _place(M.place(er.mesure(), i).boite(M.montage(i).clips[0]))


def sheet():
    return _place((0, 0, M.vue.W, M.vue.H))


def ends():
    """Le rond du premier montage, puis le second"""
    a, b = montages()
    x, y = port(_rect(a))
    return _place((x - 11, y - 11, 22, 22), _rect(b))


def both():
    x, y, w, h = _rect(montages()[0])
    a, _b, c, _d = _rect(montages()[1])
    return _place((x - 14, y - 26, a + c - x + 28, h + 40))


def area():
    z = zone()
    if z is None:
        raise at.Away("La zone de l'exemple a été supprimée.", "Recommencer la leçon", at.again)
    return _place(dm.boite_onglet(Plume(M.vue.W, M.vue.H, unite()), z["n"], M.vue.zone(er.mesure(), z)))


# ---------------------------------------------------------------- ce qui se mesure
def opened():
    return M.vue.ouvert == montages()[0]


def cuts():
    return len(M.montage(montages()[0]).clips)


def link():
    a, b = montages()
    return next((q for q in er.lis()["liens"] if (q["a"], q["b"]) == (a, b)), None)


def zone():
    """La zone qui fait une compo des deux montages"""
    p, L = er.mesure(), montages()
    return next((z for z in p.d["zones"] if z["compo"] and all(p.dans(z, trouve(p.d, i)) for i in L)), None)


# ---------------------------------------------------------------- remise en place
def sandbox():
    """Edit ouvert sur le bac à sable, les deux montages au milieu. Rien là-dedans n'est à retenir pour l'annulation"""
    neuf = not M.on()
    if neuf:
        M.entre_mode(bpy.context)
        a = M.zone()[1]
        M.vue.W, M.vue.H, M.E["vu"] = a.width / unite(), a.height / unite() - 26, True
    v = M.vue
    if neuf or v.ouvert or v.vise:
        p = er.mesure()
        r = p.tout([trouve(p.d, i) for i in montages()])
        v.ouvert, v.e, v.vise, M.E["outil"] = None, 0.0, None, "V"
        v.x, v.y, v.k = v.cadre((r[0] - 60, r[1] - 60, r[2] + 120, r[3] + 90), .8)
        M.redessine()
    return False


def inside():
    """Le premier montage ouvert en grand, l'outil de sélection en main : Échap ne rend d'abord que l'outil"""
    if not M.on():
        sandbox()
    if not opened():
        M.entre(bpy.context, montages()[0])
    M.E["outil"] = "V"
    return False


def linked():
    if link():
        return False
    p = er.mesure()
    p.relier(*montages())
    er.ecris()
    return True


def enclosed():
    """La zone, et son film marqué : la leçon continue quand il s'affiche"""
    neuf = zone() is None
    if neuf:
        M.sel[:] = [(i,) for i in montages()]
        p = er.mesure()
        p.englober(F.choisis(p), er.noms())
        F.accorde()
        M.sel.clear()
    s = M.scene_de(zone()["id"])
    if s is None or MARK in s:
        return neuf
    s[MARK] = M.scene_de(montages()[0])[MARK]
    return True


editing = Course("edit", "Du bac à sable au film", make, [
    Step("Ouvre un montage", "Le bouton Edit, en haut, mène à ce bac à sable. Chaque montage est une compo. Ce petit bouton l'ouvre en grand.",
         opener, opened, yes, sandbox),
    Step("Coupe un plan", "Tape ‹C›, l'outil Couper, puis clique au milieu de ce plan.",
         clip, cuts, bigger, inside),
    Step("Reviens au bac à sable", "‹Échap› : le montage reprend sa place parmi les autres.",
         sheet, lambda: M.vue.ouvert is None, yes, inside),
    Step("Relie les deux montages", "Tire ce rond jusqu'à l'autre montage : la flèche dit lequel vient après.",
         ends, lambda: link() is not None, yes, sandbox),
    Step("Fais-en un film", "Clique sur le nom d'un montage, puis ‹Maj›+clic sur l'autre, et tape ‹Cmd+G› : la zone autour d'eux devient une compo.",
         both, lambda: zone() is not None, yes, lambda: every(sandbox(), linked())),
    Step("Regarde le film", "Clique sur le nom de la zone, puis ‹Espace› : les montages se suivent dans l'ordre des flèches.",
         area, playing, yes, lambda: every(sandbox(), quiet(), linked(), enclosed())),
], end="Pose autant d'essais que tu veux à côté : seul ce qui est relié entre dans le film. ‹Maj S› ouvre la bibliothèque de sons.", tip="Couper, relier des montages et en faire un film dans Edit")
