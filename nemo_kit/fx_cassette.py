"""Cassette vidéo, arrivée avec la 0.8.5 : tout ce qui est dessous passe par un vieux magnétoscope."""
from . import fx_plus
from .fx_palette import shown
from .fx_papier import noise
from .fx_plus import N, grey, seen, times
from .fx_remue import clock, rand

WEIGHTS = (.299, .587, .114)


def vhs(net, img, v, _col, x, y, w, h, read, _size, _opt):
    t = clock(net) * v("vitesse") * .01 + v("evolution") / 360
    now = (t * 24 + .001).floor()                       # la neige change 24 fois par seconde
    row = (y / 2).floor()
    # les lignes ne partent pas toutes du même point ; tout en bas, la tête de lecture décroche
    wave = N(net, noise(net, y, t * 90, 70.0, 1.3, 1.0)["Fac"]) - .5
    jump = rand(net, row, now, 4.7)[0] - .5
    low = (y - h * .5 + h * .07).span(0, h * .07) * v("bas") * .01
    tear = N(net, noise(net, y * 3, t * 400, 30.0, 7.7, 2.0)["Fac"])
    X = x - wave * v("ondule") * 3 - jump * v("ondule") * .35 - low * low * (tear + .3) * w * .16
    # deux bandes de neige qui descendent
    band = N(net, 0.0)
    for size, rate, at in ((.05, .11, .2), (.025, -.17, .65)):
        band = band.least(1 - abs((y / h - t * rate + at).fract() - .5).span(size * .3, size, True))
    streak = rand(net, ((X + jump * 260) / 26).floor(), row, now + 11.0)[0].over(.8)
    snow = streak * band.least(low * .8) * v("bandes").least(v("bas") * low.over(0)) * .01
    X = X - band * jump * v("bandes") * .2
    # la clarté reste nette, la couleur traîne vers la droite
    sharp = read(X, y, edge="Extend")
    near = shown(net, sharp)
    y0, smear = net.vec("DOT_PRODUCT", near, WEIGHTS), None
    for k in range(6):
        c = shown(net, read(X - v("bave") * (k / 5), y, edge="Extend"))
        c = net.vec("SUBTRACT", c, grey(net, net.vec("DOT_PRODUCT", c, WEIGHTS)))
        smear = c if smear is None else net.vec("ADD", smear, c)
    pale = v("delave") * .01
    out = net.vec("ADD", grey(net, N(net, y0) * (1 - pale * .22) + pale * .09), times(net, smear, (1 - pale * .45) / 6))
    fuzz = (rand(net, (x / 2).floor(), row, now)[1] - .5) * v("neige") * .004
    out = net.vec("ADD", out, grey(net, fuzz + snow * .75))
    out = seen(net, net.vec("MAXIMUM", out, (0, 0, 0)), True)
    return net("CompositorNodeSetAlpha", {"Image": out, "Alpha": net("CompositorNodeSeparateColor", {0: sharp}).outputs["Alpha"], "Type": "Replace Alpha"}).outputs[0]


fx_plus.WHOLE["vhs"] = vhs
