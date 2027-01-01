"""La leçon sur la vue de la compo : voir ce qui dépasse du cadre, et suspendre l'actualisation le temps de régler"""
from . import hors_cadre, parcours_lieux as at, vue_figee
from .parcours_gestes import Course, S, Step, every, off, pick, pose, take, yes
from .parcours_lieux import obj, shape, words


def sun_on_the_edge(s):
    shape("Soleil", "ELLIPSE", 260, (1230, 420), at.SUN)
    words("Bonjour", 130, (600, 400))


def around(on):
    """Le cadre ouvert ou non. Faux si c'était déjà le cas"""
    if hors_cadre.montre(S()) == on:
        return False
    hors_cadre.bascule(S())
    return True


def held(on):
    """La vue suspendue par la commande du menu, si la touche ne le fait pas déjà"""
    if vue_figee.suspendue() != on:
        vue_figee.suspend(on)
    return False


beyond = Course("autour", "Au-delà du cadre", sun_on_the_edge, [
    Step("Ouvre le cadre", "Ce bouton montre ce qui dépasse de la compo. Le rendu, lui, s'arrête toujours au cadre.",
         lambda: at.footer("wide"), lambda: hors_cadre.montre(S()), yes, lambda: every(around(False), held(False))),
    Step("Sors le soleil", "Tire-le hors du cadre : il reste visible, tu le retrouves et tu l'animes sans le perdre.",
         lambda: at.layer("Soleil"), lambda: pose("Soleil") if obj("Soleil") else None, None, lambda: every(around(True), held(False), pick("Soleil"), take("SELECT"))),
    Step("Suspends la vue", "Appuie sur Verr. Maj, ou coche Suspendre l'actualisation dans le menu Affichage. Un trait rouge entoure la compo.",
         lambda: at.canvas(), vue_figee.suspendue, yes, lambda: every(around(True), held(False))),
    Step("Travaille sans attendre", "Clique ailleurs dans la règle : la tête avance, l'image ne se recalcule pas.",
         lambda: at.ruler(), lambda: S().frame_current, lambda was, now: abs(now - was) >= 3, lambda: held(True)),
    Step("Reprends", "Appuie de nouveau sur Verr. Maj, ou décoche la commande du menu : la compo se remet à jour.",
         lambda: at.canvas(), vue_figee.suspendue, off, lambda: held(True)),
], end="Sur une compo lourde, suspends la vue, règle, puis reprends.", tip="Voir autour de la compo, et suspendre la vue avec Verr. Maj")
