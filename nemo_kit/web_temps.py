"""Le temps d'un export Lottie : ce que lit chaque calque à chaque image de la compo, et quand il se voit.
Un calque d'un dossier au temps remappé (ou d'une compo posée) lit une autre image que celle de la compo ; un dessin d'un jeu ne se voit que quand son numéro est choisi."""
from . import dossier, jeu, precomp, tl_vue
from .temps_lecture import case, clock


class Temps:
    def __init__(self, context, s, F):
        self.F, self.say = F, tl_vue.judge(s)
        L, C = [o for o in s.objects if o], [clock(s, f) for f in F]
        T = {o: [at(o) for at in C] for o in L}
        self.other = {o: t for o, t in T.items() if t != F}         # ceux qui ne lisent pas l'image de la compo
        self.sets = [o for o in L if jeu.VIEW in o]
        self.place, self.on = {o: [] for o in self.other}, {o: [] for o in {*self.other, *self.sets}}
        if not self.on:
            return
        now = s.frame_current
        for n, f in enumerate(F):
            s.frame_set(f)
            context.view_layer.update()
            dg, out = context.evaluated_depsgraph_get(), precomp.outside(s, f)
            for o in self.other:
                self.place[o].append(o.evaluated_get(dg).matrix_world.copy())
            for o in self.on:
                a, b = self.say(o)[1]
                self.on[o].append(a <= case(T[o][n]) <= b and o not in out and (jeu.VIEW not in o or jeu.vu(o)))
        s.frame_set(now)

    def read(self, o):
        """L'image que lit ce calque, pour chaque image de la compo"""
        return self.other.get(o, self.F)

    def shown(self, o, up):
        """L'œil, les solos, les guides, les dossiers masqués"""
        return self.say(o)[0] and not any(dossier.ctl(c) and not dossier.ctl(c).ak_visible for c in up)

    def spans(self, o, up):
        """[(première image, dernière image)] où ce calque se voit, ou None : ses bornes et celles de ses dossiers suffisent"""
        V = self.on.get(o)
        if V is None:
            K = [dossier.ctl(c) for c in up]
            if not any(k in self.other for k in K):
                return None
            V = [True] * len(self.F)
        cut = [f for n, f in enumerate(self.F) if V[n] and (n == 0 or not V[n - 1])]
        end = [f for n, f in enumerate(self.F) if V[n] and (n == len(V) - 1 or not V[n + 1])]
        return list(zip(cut, end))

    def blink(self, R, v):
        """Une opacité fixe v pendant ces passages, éteinte entre eux : des clés qui ne glissent pas"""
        K = []
        for a, b in R:
            K += [{"t": a - self.F[0], "s": [v], "h": 1}, {"t": b - self.F[0] + 1, "s": [0], "h": 1}]
        return K[:-1]
