"""Défauts trouvés en relisant la 0.8.5, partie 7 : les effets, les préréglages et la palette"""
import json, os, sys, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import coins, coins_angles, comp, curves, dossier, expr_notes, fx, fx_cadre, fx_grains_vie, fx_pile, fx_points, fx_table, palette, presets, units
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context
def calque(kind, nom="Calque", **k): A.add_layer(kind=kind, **k); o = C.object; o.name = nom; C.view_layer.update(); return o
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def regle(k, n): return next(q for q in fx_table.FX[k][3] if q[0] == n)
def lus(o, i): return {k: tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v for k, v in o.items() if k.startswith(f"fx{i}_") and not isinstance(v, bpy.types.ID)}
def presque(a, b): return a.keys() == b.keys() and all((x == y) if isinstance(x, str) else all(abs(p - q) < 1e-4 for p, q in zip(x, y)) if isinstance(x, tuple) else abs(x - y) < 1e-4 for x, y in ((a[k], b[k]) for k in a))

# ---- 1. « Déformer » sur un dossier : à la taille de sa compo à lui
noms = []
for w, h in ((640, 360), (360, 640)):
    compo(w, h); a = calque("SOLID", "Dedans"); seul(a); A.folder(do="NEW"); c = next(o for o in C.scene.objects if dossier.is_ctl(o)); fx.add(C, c, "warp"); C.view_layer.update()
    noms.append({m.node_group.name for m in a.modifiers if m.type == "NODES" and m.node_group and "(dossier)" in m.node_group.name})
ok("« Déformer » sur un dossier : un groupe par taille de compo", noms[0] and noms[1] and not noms[0] & noms[1], noms)

# ---- 2. le cadre suit l'alignement, les poignées et les points
compo(); t = calque("TEXT", "Mot"); t.data.body = "Bonjour"; t.data.align_x = "LEFT"; g = fx_cadre.frame(t); t.data.align_x = "RIGHT"; d = fx_cadre.frame(t); ok("cadre d'un texte aligné autrement", g[0] > -.1 and d[2] < .1, (g, d))
f = calque("ELLIPSE", "Rond"); a = fx_cadre.frame(f); p = f.data.splines[0].bezier_points[0]; p.handle_left_type = p.handle_right_type = "FREE"; p.handle_left = p.handle_left * 3; p.handle_right = p.handle_right * 3; ok("cadre d'un tracé dont on tire les poignées", fx_cadre.frame(f) != a, a)
s = calque("SOLID", "Fond"); a = fx_cadre.frame(s); s.data.vertices[0].co.x -= 1; b = fx_cadre.frame(s); ok("cadre d'une image dont un coin bouge", abs(a[0] - b[0] - 1) < 1e-5 or a[0] != b[0], (a, b))

# ---- 3. un préréglage garde les courbes, la vie des grains et « Agit sur », et la liste déroulante son choix
def passe(o, p): d = json.loads(json.dumps(presets.read(o, "NONE", "EFFETS"))); return presets.apply(C, p, d, 1)
compo(); a, b = calque("RECT", "De"), calque("RECT", "Vers"); i = fx.add(C, a, "curves"); curves.shape(a, i, [(0, 0), (.5, .9), (1, 1)]); curves.shape(a, i, [(0, .2), (1, 1)], 0); passe(a, b); ok("préréglage : les courbes", curves.points(b, 1) == curves.points(a, i), curves.points(b, 1))
a, b = calque("RECT", "De"), calque("RECT", "Vers"); i = fx.add(C, a, "grains"); fx_grains_vie.write(fx_grains_vie.tree(a, i), {"taille": [(0, .2), (.4, 1), (1, .1)]}); passe(a, b); ok("préréglage : la vie des grains", fx_grains_vie.read(a, i) == fx_grains_vie.read(b, 1), fx_grains_vie.read(b, 1))
a, b = calque("RECT", "De"), calque("RECT", "Vers"); fx.add(C, a, "stroke"); i = fx.add(C, a, "turb"); a[f"fx{i}_vise"] = 2; fx.rebuild(a); passe(a, b); ok("préréglage : « Agit sur »", fx_pile.aim(b, 2, "turb") == 2)
a, b = calque("RECT", "De"), calque("RECT", "Vers"); i = fx.add(C, a, "menu"); fx.set_param(a, i, regle("menu", "elements"), "\n".join("abcdef")); fx.set_param(a, i, regle("menu", "choix"), 5); passe(a, b); ok("préréglage : le choix d'une longue liste", b["fx1_choix"] == 5, b["fx1_choix"])

# ---- 4. « Réinitialiser » : comme à la pose
for k in ("degrade", "cloneur", "boite", "tube", "spectrum", "rramp", "flare", "menu", "grains", "curves", "forme", "transfo", "stroke"):
    o = calque("TEXT" if k == "boite" else "RECT", k); i = fx.add(C, o, k); a = lus(o, i); seul(o)
    for q in fx_table.FX[k][3]:
        if q[2] == fx_table.F and k != "grains": fx.set_param(o, i, q, q[3] + 7)
        if q[2] == fx_table.C: fx.set_param(o, i, q, (.2, .4, .6, 1))
    A.fx_edit(do="RESET", i=i); b = lus(o, i); ok(f"réinitialiser « {fx_table.FX[k][0]} » : comme à la pose", presque(a, b), {n: (a.get(n), b.get(n)) for n in {*a, *b} if a.get(n) != b.get(n)})
o = bpy.data.objects.new("Dessin", D.grease_pencils.new("Dessin")); C.scene.collection.objects.link(o); y = o.data.layers.new("Un")
for f in (3, 11): y.frames.new(f).drawing.add_strokes([3])
seul(o); i = fx.add(C, o, "turn"); a = lus(o, i); A.fx_edit(do="RESET", i=i); ok("réinitialiser « Dessin au curseur » garde ses dessins", lus(o, i) == a and a[f"fx{i}_b"] == 11, (a, lus(o, i)))

# ---- 5. un effet neuf n'hérite pas du lien de palette de l'ancien
o = calque("RECT", "Teint"); i = fx.add(C, o, "shadow"); w = palette.new("p", [(1, 0, 0)]).swatches[0]; palette.dress(C, o, w, "FX", True); lie = palette.links(o); seul(o); A.fx_edit(do="REMOVE", i=i); j = fx.add(C, o, "glow"); q = regle("glow", "couleur"); fx.set_param(o, j, q, (0, 1, 0, 1)); palette.find(w.uid).color = (0, 0, 1)
ok("un effet neuf ne suit pas la teinte de l'effet supprimé", lie and j == i and not palette.links(o) and tuple(o[f"fx{j}_couleur"])[:3] == (0, 1, 0), (lie, palette.links(o), tuple(o[f"fx{j}_couleur"])))

# ---- 6. chaque coin : l'animation de l'arrondi passe aux quatre, et revient
o = calque("RECT", "Coins"); o.ak_round = 10; i = coins.corner(o)[0]; p = fx_pile.path(i, "rayon")
for f, v in ((1, 10), (20, 60)): o[fx_pile.prop(i, "rayon")] = v * 1.0; o.keyframe_insert(p, frame=f)
def cles(p): return [[(round(k.co.x), round(k.co.y)) for k in fc.keyframe_points] for fc in T.curves_for(o, p)]
seul(o); A.coins_angles(); s = coins_angles.of(o); ok("régler chaque coin garde l'animation", all(cles(fx_pile.path(s[0], k)) == [[(1, 10), (20, 60)]] for k in ("hg", "hd", "bg", "bd")), [cles(fx_pile.path(s[0], k)) for k in ("hg", "hd", "bg", "bd")])
A.coins_angles(); i = coins.corner(o); ok("et le retour à un seul aussi", i and cles(fx_pile.path(i[0], "rayon")) == [[(1, 10), (20, 60)]], (i, [fc.data_path for fc in T.curves_of(o)]))

# ---- 7. Échap en tirant un point : ni clé ni arrondi en plus
C.scene.frame_set(1); o = calque("RECT", "Point"); i = fx.add(C, o, "twirl"); p = fx_pile.path(i, "x"); [o.keyframe_insert(p, frame=f) for f in (1, 20)]; C.scene.frame_set(10); C.view_layer.update()
g = types.SimpleNamespace(coin=False, mesh=False, i=i, names=("x", "y"), was=[o[f"fx{i}_x"], o[f"fx{i}_y"]], keys={(fc.data_path, fc.array_index): {round(k.co.x, 3) for k in fc.keyframe_points} for fc in T.curves_of(o)}, fx={n for n, _k, _on in fx_pile.stack(o)}); OP = fx_points.AK_OT_fx_point; g.put = lambda o, v: OP.put(g, o, v)
g.put(o, (50, 60)); n = len(cles(p)[0]); OP.back(g, o); ok("Échap après avoir tiré un point animé : pas de clé en plus", n == 3 and [x for x, _y in cles(p)[0]] == [1, 20], (n, cles(p)))
o = calque("RECT", "Coin"); g = types.SimpleNamespace(coin=True, mesh=False, i=0, names=(), was=[0, 0], keys={}, fx=set()); g.put = lambda o, v: OP.put(g, o, v); g.put(o, (20, 20)); n = len(fx_pile.stack(o)); OP.back(g, o); ok("Échap après avoir tiré l'arrondi : pas d'effet en plus", n == 1 and not fx_pile.stack(o), fx_pile.stack(o))

# ---- 8. les couleurs d'un texte
L = lambda t: [palette.hexa(c) for _n, c in palette.read_text(t)]
ok("couleurs d'un SVG : ni les nombres ni les noms", L('<svg><style>#facade{fill:#ff0000}</style><path fill="url(#abcdef)" stroke="#00FF00" d="M 12.345678,0.123456 L 100000,33.500000"/></svg>') == ["FF0000", "00FF00"], L('<svg><style>#facade{fill:#ff0000}</style><path fill="url(#abcdef)" stroke="#00FF00" d="M 12.345678,0.123456 L 100000,33.500000"/></svg>'))
ok("une adresse, une liste, du CSS avec transparence", L("https://coolors.co/ff0000-00ff00-123456") == ["FF0000", "00FF00", "123456"] and L("#FF000080 #00ff00ff #123") == ["FF0000", "00FF00", "112233"], L("#FF000080 #00ff00ff #123"))
