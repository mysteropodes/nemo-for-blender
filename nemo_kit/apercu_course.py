"""Qui calcule l'aperçu d'une compo le plus vite, sur cette machine : le moteur 2D ou Blender ? Le temps qui sépare deux images le dit : tout y est, dessin de la carte graphique, ouvertures de la compo, retours à la vue. Le moins rapide laisse la place."""
import collections
import time

DERNIERS, ASSEZ = 24, {True: 10, False: 4}              # images dont on se souvient ; combien il en faut de chacun pour juger
MARGE = 1.1                                             # à si peu près, c'est pareil : le moteur garde la main, son image est déjà finie
_temps = {}                                             # {compo: {qui: ses derniers temps}}
_lents = {}                                             # {compo où le moteur a perdu: ce que Blender y mettait}
_finesses = {}                                          # {compo: les échantillons d'une première passe de Blender}
_avant = [None, None, 0.0]                              # compo, qui, quand : la dernière image commencée


def blender(compo, n):
    """Blender commence une image en n échantillons. Seules les premières passes se comparent : une image qu'on affine n'est attendue par personne"""
    if n < _finesses.get(compo, n + 1):
        _finesses[compo] = n
        _temps.get(compo, {}).pop(False, None)
        _avant[1] = None                                # celle d'avant était plus fine
    commence(compo, False, n == _finesses[compo])


def commence(compo, qui, compte=True):
    """Une image commence. qui : True, le moteur ; False, Blender. compte : faux quand elle ne dit rien, comme la première, qui met le moteur en route"""
    t = time.perf_counter()
    if _avant[0] == compo and _avant[1] is not None:
        _temps.setdefault(compo, {}).setdefault(_avant[1], collections.deque(maxlen=DERNIERS)).append(t - _avant[2])
    _avant[:] = compo, qui if compte else None, t


def coupe():
    """Une pause : le temps qui passe n'est plus celui d'une image"""
    _avant[1] = None


def temps(compo, qui):
    """Ce que met une image, en secondes, ou None si l'on n'en a pas vu assez"""
    L = _temps.get(compo, {}).get(qui, ())
    return sum(L) / len(L) if len(L) >= ASSEZ[qui] else None


def lent(compo):
    """Le moteur a-t-il perdu ?"""
    b = temps(compo, False)
    if compo in _lents:
        if b is None or b < 1.5 * _lents[compo]:
            return True
        del _lents[compo]                               # la compo s'est alourdie : il a de nouveau sa chance
        _temps[compo].pop(True, None)
    m = temps(compo, True)
    if m is None or b is None or m <= MARGE * b:
        return False
    _lents[compo] = b
    return True


def oublie():
    _temps.clear()
    _lents.clear()
    _finesses.clear()
    _avant[:] = None, None, 0.0
