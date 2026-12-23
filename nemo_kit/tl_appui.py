"""Où la souris a vraiment appuyé.
Un clic de la timeline lance souvent un autre geste (tirer une valeur, une ligne, un fil…). Blender donne alors à ce geste le dernier état connu de la souris, pas le clic :
si l'affichage a du retard, la main est déjà plus loin et le début du mouvement serait perdu. Le geste reprend donc l'événement du clic."""
_down = None


def starts(invoke):
    """Habille le clic qui lance d'autres gestes"""
    def run(self, context, event):
        global _down
        old, _down = _down, event                       # l'événement n'est lisible que pendant cet appel
        try:
            return invoke(self, context, event)
        finally:
            _down = old
    return run


def follows(invoke):
    """Habille le départ d'un geste lancé par un clic"""
    def run(self, context, event):
        return invoke(self, context, _down or event)
    return run
