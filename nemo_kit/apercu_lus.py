"""L'aperçu en mémoire : parmi les propriétés ajoutées à une compo, celles qui comptent pour l'image. Le kit y range aussi des notes (la taille du dernier export, les repères,
les remarques…) et un script peut y mettre ce qu'il veut : rien de cela ne se voit tant que ni le kit, ni un pilote, ni une matière ne le lit."""
import re
from . import comp_lien, decor_marques, film_marques, finesse, fusion_ordre, temps_lecture

# ce que le kit lit pour montrer ou rendre la compo. Une nouvelle propriété dont l'image dépend se note ici
KIT = {"ak_compo", "ak_net", "ak_flou_pas", "ak_profondeur", "ak_start", "ak_film_de", "ak_film_signe", "ak_index_noms", "ak_sans", "ak_lecteur", "ak_decor_vue", "ak_decor_avant", "ak_mp_ici", "ak_coupe",
       finesse.MARQUE, decor_marques.MARQUE, decor_marques.MONDE, comp_lien.HERE, film_marques.BARE, temps_lecture.FLAG, temps_lecture.REEL, fusion_ordre.ASIDE, fusion_ordre.TURN, fusion_ordre.PACKED}
ENTRE = re.compile(r"""\[\s*["']([^"']+)["']\s*\]""")
_lus = set()                                            # ce qu'un pilote ou une matière a lu depuis le démarrage : on n'en retire rien


def note(*textes):
    """Les propriétés que nomme un chemin ou une expression de pilote"""
    for t in textes:
        _lus.update(ENTRE.findall(t))


def note_nom(nom):
    """Celle que lit un nœud Attribut réglé sur la compo"""
    _lus.add(nom)
    note(nom)


def combien():
    return len(_lus)


def compte(nom):
    return nom in KIT or nom in _lus
