"""Ce que l'iPad ne permet pas, dit en clair : une app n'y lance pas un autre programme."""
from . import machine


def sans_programme(quoi):
    """Pourquoi cette commande ne marche pas ici, ou une chaîne vide ailleurs que sur iPad"""
    return f"{quoi} demande un autre programme, et l'iPad ne permet pas d'en lancer : à faire sur un ordinateur" if machine.IPAD else ""
