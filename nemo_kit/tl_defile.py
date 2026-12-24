"""Pendant qu'on tire un fil ou un calque, la liste défile d'elle-même quand la souris arrive en haut ou en bas, et à la molette."""
import time
from .reperes import T

EDGE = 26                                               # la bande sensible, en haut et en bas de la liste
SLOW, GAIN, FAST = 130, 8, 1800                        # pixels par seconde : à l'entrée de la bande, par pixel en plus, au maximum
WHEEL = {"WHEELUPMOUSE": -40, "WHEELDOWNMOUSE": 40}


class _Move:
    """Un battement d'horloge lu comme un mouvement de souris"""
    type, value = "MOUSEMOVE", "NOTHING"

    def __init__(self, event):
        self._e = event

    def __getattr__(self, k):
        return getattr(self._e, k)


def speed(low, high, y, u):
    """Pixels par seconde pour une souris à cette hauteur : > 0 vers le bas de la liste. Plus on dépasse, plus ça va vite"""
    e = min(u(EDGE), (high - low) / 4)
    d = low + e - y if y < low + e else high - e - y if y > high - e else 0
    return 0 if not d else (1 if d > 0 else -1) * min(u(FAST), u(SLOW) + abs(d) * GAIN)


def _ends(context):
    t = T()
    return t.foot(context.region)[1], t.marker_band(context.region)[0]


def seen(context, y):
    """Cette hauteur est-elle dans la partie visible de la liste ?"""
    low, high = _ends(context)
    return low <= y < high


def held(context, y):
    """La hauteur visible la plus proche : au-delà du bord, c'est la dernière ligne qu'on voit qui compte"""
    low, high = _ends(context)
    return max(low + 1, min(high - 1, y))


def _rate(context, y):
    return speed(*_ends(context), y, T().px)


def awake(op, y, rate, u):
    """Un geste commencé tout près du bord ne défile pas tant que la souris n'a pas quitté la bande, ou avancé vers le bord : sinon la liste filait dès l'appui"""
    if not getattr(op, "sleep", None):
        op.sleep = [y, rate]
    y0, r0 = op.sleep
    if r0 and (rate * r0 <= 0 or (y0 - y) * r0 > u(4) * abs(r0)):
        op.sleep[1] = 0
    return not op.sleep[1]


def _pull(op, context, event):
    """La vitesse de défilement que demande ce geste, 0 s'il dort encore"""
    y = event.mouse_region_y
    v = _rate(context, y)
    return v if awake(op, y, v, T().px) else 0


def _roll(context, d):
    """Défile de d pixels → ce dont les lignes ont bougé pour de vrai"""
    sc, t = context.scene, T()
    was = sc.ak_defile
    t.scroll(context, context.region, was + d)
    if sc.ak_defile != was:
        t.redraw()
    return sc.ak_defile - was


def _clock(op, context, on):
    c = getattr(op, "clock", None)
    if on and not c:
        op.clock, op.tick, op.rest = context.window_manager.event_timer_add(1 / 60, window=context.window), time.perf_counter(), 0.0
    elif c and not on:
        context.window_manager.event_timer_remove(c)
        op.clock = None


def rolling(live):
    """Habille le modal d'un geste. live(op, event) : ce geste fait-il défiler en ce moment ? Le geste a une méthode rolled(d) : ses points de départ suivent les lignes"""
    def dress(modal):
        def run(self, context, event):
            going, clock = live(self, event), getattr(self, "clock", None)
            if going and event.type in WHEEL or going and event.type == "TRACKPADPAN":
                d = _roll(context, WHEEL[event.type] * T().ui_scale() if event.type in WHEEL else event.mouse_y - event.mouse_prev_y)
                if d:
                    self.rolled(d)
                    modal(self, context, _Move(event))
                return {"RUNNING_MODAL"}
            if event.type == "TIMER":
                if not clock:
                    return {"RUNNING_MODAL"}
                now = time.perf_counter()
                self.rest += _pull(self, context, event) * min(.1, now - self.tick) if going else 0
                self.tick, n = now, int(self.rest)
                self.rest -= n
                d = _roll(context, n) if n else 0
                if not d:
                    return {"RUNNING_MODAL"}
                self.rolled(d)
                event = _Move(event)
            out = modal(self, context, event)
            _clock(self, context, out == {"RUNNING_MODAL"} and live(self, event) and _pull(self, context, event) != 0)
            return out
        run.__doc__ = modal.__doc__
        return run
    return dress
