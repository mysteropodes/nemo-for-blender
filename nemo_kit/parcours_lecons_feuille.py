"""Les leçons des parcours guidés, suite : la feuille d'exposition, où un numéro tapé dans une case montre ce dessin"""
import bpy
from . import anim2d, cases, docking, feuille, feuille_dessin, parcours_lieux as at
from .parcours_gestes import Course, S, Step, bigger, every, head, pick, playing, yes
from .parcours_lecons_2d import NAME, line, swing


def shown():
    return docking.en_vue(feuille_dessin.VOLET)


def shut():
    if shown():
        bpy.ops.nemo_kit.arrange_pane(pane=feuille_dessin.VOLET, do="HIDE")
    return False


def opened():
    """La feuille devant, montrée depuis le début, le calque de trait choisi"""
    if not shown():
        docking.montre(feuille_dessin.VOLET)
    feuille_dessin.haut.clear()
    return bpy.context.view_layer.objects.active != line() and pick(NAME)


def cells(a, b):
    """Les cases du calque, de l'image a à l'image b"""
    for w, area in at.areas("NLA_EDITOR"):
        r = next((r for r in area.regions if r.type == "UI"), None)
        v = feuille_dessin.vues.get(r.as_pointer()) if r and shown() else None
        q = next((c for c in v.cols if c[0] == line()), None) if v else None
        if q:
            return at.place(w, r, q[1], max(v.y0, v.y(b + 1)), q[2], min(v.y1, v.y(a)))
    raise at.Away("La feuille d'exposition est fermée.", "Ouvrir", opened)


def frames():
    return tuple(anim2d.keys(line())) if line() else ()


def times():
    """Combien de fois le dessin 1 est posé"""
    return list(feuille.numeros(line()).values()).count("1") if line() else 0


def chosen():
    """La case de l'image 12, prête à recevoir un numéro"""
    cases.span = ((NAME,), 12, 12)
    return head(12)


def again():
    """Le dessin 1 remis à l'image 12"""
    return times() < 2 and feuille.pose(line(), 12, 12, "1") == ""


exposing = Course("feuille", "La feuille d'exposition", swing, [
    Step("Ouvre la feuille", "Clique sur Feuille d'expo. Les images descendent, et chaque calque a sa colonne.",
         lambda: at.cell_bar("feuille"), shown, yes, shut),
    Step("Choisis une case", "Clique dans la colonne du dessin, vers l'image 12.",
         lambda: cells(11, 13), lambda: S().frame_current, lambda was, now: now != was and 10 <= now <= 14, lambda: every(head(0), opened())),
    Step("Rappelle un dessin", "La souris sur la feuille, tape 1, puis ‹Entrée› : le premier dessin revient ici. C'est le même, pas une copie.",
         lambda: cells(12, 12), times, bigger, lambda: every(opened(), chosen())),
    Step("Tiens-le plus longtemps", "Tire vers le bas le petit trait qui finit le dessin 1 : la suite recule d'autant.",
         lambda: cells(3, 3), frames, lambda was, now: len(now) > 1 and now[1] > was[1], lambda: every(opened(), again(), head(0))),
    Step("Regarde", "‹Entrée› lance la lecture.",
         lambda: at.framed(), playing, yes, lambda: every(opened(), again())),
], end="Un numéro qui n'existe pas encore laisse une case vide, qui attend son dessin. Clic droit : tout le reste.", tip="Ranger les dessins par numéro, image par image")
