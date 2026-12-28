"""Les leçons des parcours guidés, suite : la file de rendu, et le rendu pendant lequel on continue à travailler"""
from . import parcours_lieux as at, renders
from .parcours_gestes import Course, S, Step, more
from .parcours_lieux import shape, words


def film(s):
    shape("Soleil", "ELLIPSE", 260, (400, 380), at.SUN)
    words("Bonjour", 150, (820, 400))


def en_file():
    """La leçon reprise au milieu : la compo est déjà dans la file"""
    if len(S().ak_rendus):
        return False
    renders.add(S())
    return True


def volet():
    return at.pane("Rendu", "AK_PT_queue")


rendering = Course("rendu", "Rendre en continuant à travailler", film, [
    Step("Mets la compo en file", "Clique sur « Ajouter la compo ».", volet, lambda: [q.path for q in S().ak_rendus], more),
    Step("Mets-la une deuxième fois", "La même compo peut sortir en plusieurs formats : clique encore.", volet, lambda: [q.path for q in S().ak_rendus], more),
    Step("Choisis le format", "Ouvre le menu MP4 H.264 et prends-en un autre.", volet, lambda: [q.kind for q in S().ak_rendus], lambda was, now: len(was) == len(now) and now != was, en_file),
    Step("Laisse un fichier de côté", "Décoche une compo : elle reste dans la file, sans se rendre.", volet, lambda: [q.on for q in S().ak_rendus], lambda was, now: now.count(False) > was.count(False), en_file),
], end="« Lancer le rendu » rend tout ce qui est coché, en arrière-plan : tu continues à travailler, et l'avancement s'affiche au-dessus de la compo.", tip="File de rendu et rendu en arrière-plan")
