"""Monte la pile d'effets d'un calque : un modificateur par effet, dans le bon ordre, et les matières qui vont avec."""
import bpy
from . import boite, caches, fx_auras, fx_bend, fx_brule, fx_dedans, fx_dosage, fx_dosage_lu, fx_encre, fx_feu, fx_flou, fx_juste, fx_lentille, fx_noir, fx_passages, fx_plus, fx_remue, legeres, matieres_copie, plume_masque, souligne, sous_texte      # noqa: F401 : fx_lentille et fx_remue rangent leurs calculs dans fx_bend et fx_plus
from .fx_geo import MOD, VERSION, bulge, by_letter, deform, displace, echo, from_home, group, halo, mask, outline_bare, pin, tile, tile_image, turb, twirl, wave
from .fx_noeuds import BOX, drive, image_node
from .fx_pile import aim, carte, full, prop, stack
from .fx_reste import leftover, repeat
from .fx_table import F, FX, GEO
from .langue import fr
from .net import Net
from .reperes import scenes

HOLES = ("wipe", "radial", "stores", "rough", *sorted(fx_plus.CUT))


def tints_of(o, i):
    """Effets de couleur qui agissent sur le contour i : ceux placés après lui, ceux des dossiers, et tous les volets"""
    from .fx_color import COLORS
    out, past = [], False
    for n, k, on, home in full(o):
        past |= n == i
        a = 0 if home else aim(o, n, k)
        if on and a != 1 and (k in HOLES or k in COLORS and (past or home or a == 2)):
            out.append((n, k, home))
    return out


def alone(m, o):
    """Personne d'autre que ce calque ne se sert de cette matière : un calque renommé garde celle qui porte son ancien nom"""
    if not m.users:
        return True
    U = bpy.data.user_map(subset={m})[m]
    G = {g for g in U if isinstance(g, bpy.types.NodeTree)}
    return not any(isinstance(u, bpy.types.Object) and u != o for u in U.union(*bpy.data.user_map(subset=G).values() if G else ()))


def material(kind, i, o=None, letters=False, extra=(), tints=(), size=(1, 1)):
    """Matière d'un contour, d'une ombre ou d'une lueur : lit ses réglages sur le calque, donc partagée entre calques.
    Un calque qui a des caches ou des effets de couleur (o) reçoit la sienne, découpée et teintée comme lui.
    tints : [(numéro, sorte, dossier ou None), …], les effets qui agissent aussi sur ce contour"""
    name = f"AK {fr(FX[kind][0])} {i} v{VERSION}" + " (lettres)" * letters + "".join(f" ({e})" for e in sorted(extra)) + (f" · {o.name}" if o else "")
    m = bpy.data.materials.get(name)
    if m and o:
        for q in [bpy.data.materials.get(n) for n in (name, *(f"{name}.{k:03}" for k in range(1, 5)))]:
            if q and alone(q, o):
                bpy.data.materials.remove(q)
        m = None
    if m and m.get("ak_bloc"):
        return m
    from .dossier_effets import held
    from .fx_color import color_step
    from .fx_alpha import alpha_step
    from .fx_noeuds import attr
    from . import eclairage
    m = m or bpy.data.materials.new(name)               # celle d'un projet d'avant les blocs est refaite sur place
    m["ak_interne"] = m["ak_bloc"] = True
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = kind != "tube"         # à demi transparente, une corde ne montre pas ses brins l'un à travers l'autre
    nt = m.node_tree
    nt.nodes.clear()
    net = Net(nt)
    al = net.math("MULTIPLY", net.math("MULTIPLY", attr(net, "ak_opacite"), .01), net.math("SUBTRACT", 1.0, held(net, attr(net, "ak_trans"))))
    from .comp_lu import holes
    from .mattes_image import shade
    from .caches import live
    if o and live(o):
        al = net.math("MULTIPLY", al, shade(net, o))
    for k in holes(net, o) if o else ():                # une compo posée est rognée à son cadre, contours et ombres compris
        al = net.math("MULTIPLY", al, k)
    for k in leftover(net, extra):
        al = net.math("MULTIPLY", al, k)
    if letters:
        al = net.math("MULTIPLY", al, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_lettre").outputs["Fac"])
    if kind in PARTED - {"grains", "feu"}:
        from .fx_pieces import AGE, GONE
        read = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs["Fac"]
        al = net.math("MULTIPLY", al, net.math("SUBTRACT", 1.0, read(GONE)))
    if kind not in {"stroke", "tube", "extrude", "relief", *PARTED}:
        al = net.math("MULTIPLY", al, fx_flou.veil(net) if "fin" in extra else net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_a").outputs["Fac"])
    if kind == "shadow":
        al = net.math("MULTIPLY", al, net.math("MULTIPLY", attr(net, prop(i, "opacite")), .01))
    color = attr(net, prop(i, "couleur"), True)
    if kind in fx_dedans.BODY:
        al, color = fx_dedans.paint(net, kind, i, o, al, color)
    if kind == "boite":
        al, color = boite.paint(net, i, al)
    if kind == "souligne":
        al = souligne.paint(net, i, al)
    if kind in PARTED - {"grains", "feu"}:
        color = net("ShaderNodeMix", {0: read(AGE), 6: color, 7: attr(net, prop(i, "couleur2"), True)}, data_type="RGBA").outputs[2]
    if kind == "stroke":                                # dégradé : « ak_gr » va de 0 à 1 dans la géométrie du trait
        color = net("ShaderNodeMix", {0: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_gr").outputs["Fac"], 6: color, 7: attr(net, prop(i, "couleur2"), True)}, data_type="RGBA").outputs[2]
    if kind in {"tube", "extrude"}:                     # clarté calculée dans la géométrie : en aplats, ou en passage doux
        tone = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_ton").outputs["Fac"]
        ease = lambda a, b: net("ShaderNodeMapRange", {0: tone, 1: a, 2: b}, interpolation_type="SMOOTHSTEP").outputs[0]
        k, shine = ease(.15, .9), None
        if kind == "tube":
            hard = net.math("GREATER_THAN", attr(net, prop(i, "rendu")), .5)
            both = lambda a, b: net("ShaderNodeMix", {0: hard, 2: a, 3: b}).outputs[0]
            k, shine = both(k, ease(.56, .59)), both(ease(.86, 1.0), ease(.935, .95))
        color = net("ShaderNodeMix", {0: k, 6: attr(net, prop(i, "ombre"), True), 7: color}, data_type="RGBA").outputs[2]
        if shine is not None:
            color = net("ShaderNodeMix", {0: net.math("MULTIPLY", shine, net.math("MULTIPLY", attr(net, prop(i, "reflet")), .01)), 6: color, 7: (1, 1, 1, 1)}, data_type="RGBA").outputs[2]
    dose = fx_dosage.lue(extra)
    if dose:                                            # un effet dosé : ce qu'il ajoute au calque se voit d'autant moins
        al = net.math("MULTIPLY", al, fx_dosage.matiere(net, i, dose).v)
    clear = net("ShaderNodeBsdfTransparent", {0: (1, 1, 1, 1)}).outputs[0]
    for n, k, home in tints:
        part, old = fx_dosage.du_calque(net, o, n, home), color
        hole = alpha_step(net, k, n, color, False, home, size, home or o) if k in HOLES else None
        color = color_step(net, k, n, color, home, size, home or o)
        if part is not None:
            color, hole = fx_dosage.melange(net, part, old, color, [hole])
            hole = next(iter(hole), None)
        if hole is not None:
            al = net.math("MULTIPLY", al, hole)
    if "fin" in extra:
        fx_flou.seated(net)
    from .fx_color import touched
    color = touched(net, extra, color)
    if kind == "grains":
        from .fx_grains_dessin import shade as grain
        sh = grain(net, i, al, *(int(next(e[1:] for e in extra if e[0] == k and e[1:].isdigit())) for k in "dm"))
    elif kind == "feu":
        sh = fx_feu.shade(net, i, al, o)
    elif kind == "glow":                                # la lueur s'ajoute à ce qu'il y a derrière
        k = net.math("MULTIPLY", al, net.math("MULTIPLY", attr(net, prop(i, "force")), .01))
        sh = net("ShaderNodeAddShader", {0: net("ShaderNodeEmission", {0: color, 1: k}).outputs[0], 1: clear}).outputs[0]
    elif eclairage.SUR in extra and kind != "shadow":
        sh = eclairage.nuance(net, color, (al, clear))
    else:
        sh = net("ShaderNodeMixShader", {0: al, 1: clear, 2: net("ShaderNodeEmission", {0: color, 1: 1.0}).outputs[0]}).outputs[0]
    net("ShaderNodeOutputMaterial", {0: sh})
    return m


BODY = {"pin": pin, "tile": tile, "disp": None, "echo": echo, "boole": None, "mask": mask, "repeat": repeat, "turb": turb, "wave": wave, "twirl": twirl, "bulge": bulge}
PARTED = {"particles", "grains", "spectrum", "scope", "reseau", "feu"}             # dessinent autre chose que le calque, de leurs deux couleurs
BARE = {"forme", "camembert", "angles", "rope", "corner", "pucker", "zigzag", "offset", "trim", "turb", "wave", "twirl", "bulge", "disp", "pin", *fx_plus.BEND}      # rendent des tracés, pas une surface
BEND = ("turb", "wave", "twirl", "bulge", "disp", "pin", *fx_plus.BEND)
COPIES = ("repeat", "cloneur")
MARKED = {"effector", "cloneur", *fx_plus.FOLD}                    # laissent une marque sur chaque copie : la matière doit savoir de quel effet
HALO = ["Rayon", "Direction", "Distance", "Sorte", "Large"]


def fusible(o, i):
    """Une fusion a besoin d'un autre calque, ou d'au moins deux tracés dans celui-ci"""
    return isinstance(o.get(prop(i, "avec")), bpy.types.Object) or o.type == "FONT" or len(o.data.splines) > 1


def clear(o):
    ad = o.animation_data
    for c in [c for c in ad.drivers if c.data_path.startswith(f'modifiers["{MOD}')] if ad else ():
        ad.drivers.remove(c)
    for m in [m for m in o.modifiers if m.name.startswith(MOD)]:
        matieres_copie.enleve(o, m)


def ordered(o, on, homes, letters, img):
    """→ (effets dans l'ordre où ils se montent, {effet : fond ou contour seul})"""
    order = [(i, k) for g in GEO for i, k in on if k == g and not (k == "disp" and (img or carte(o, i) is None)) and not (k == "tile" and not img) and not (k in fx_plus.UV and img) and not (k == "boole" and not fusible(o, i)) and not (k == "choke" and o.type not in {"CURVE", "FONT"})]
    if not img:
        blur = [(i, k) for i, k in on if k == "blur"]
        sharp = caches.DRAWN in o and not plume_masque.used(o)                                      # un masque dessiné sans contour progressif : son bord reste celui du tracé
        order += (blur or [(i, k) for i, k in on if k == "mask" and not sharp])[:1]                 # en dernier : l'ombre et la lueur partent de la forme nette
    order += [(i, k) for i, k in on if k in fx_dedans.BODY and not img]
    order += [(i, k) for i, k in on if k == "tile" and not img] + [(i, k) for i, k in on if k in fx_plus.FOLD and not img] + [(i, k) for i, k in on if k in PARTED] + [(i, k) for i, k in on if k in COPIES] + [(i, k) for i, k in on if k == "effector"] + [(i, k) for i, k in on if k == "echo"]
    if any(k == "tube" for _i, k in order):             # le tube remplace le trait
        order = [q for q in order if q[1] != "stroke"]
    if o.type != "CURVE":
        order = [q for q in order if q[1] != "rope"]
    if letters:                                         # la boîte coupe le texte une fois ses contours posés
        at = 1 + max((n for n, q in enumerate(order) if q[1] in GEO[:GEO.index("shatter") + 1]), default=-1)
        order[at:at] = [(i, "coupe") for i in sous_texte.cuts(o)]
    if o.type in {"CURVE", "FONT"} and not letters:     # les tracés arrivent nus : les remplir avant de les copier, ou à la fin
        todo, order, bare = order, [], True
        for q in todo:
            if bare and q[1] in {*COPIES, "effector", "echo"}:
                order.append((0, "fond"))
            bare = q[1] in BARE
            order.append(q)
        if order and bare:
            order.append((0, "fond"))
    aims = {}
    if not letters and any(k == "stroke" for _i, k in order):        # effets réservés au fond ou au contour : juste avant le trait
        aims = {i: a for i, k in order if homes.get(i) is None and k in BARE and (a := aim(o, i, k))}
        late = [q for q in order if q[0] in aims]
        order = [q for q in order if q[0] not in aims]
        at = next(n for n, q in enumerate(order) if q[1] == "stroke")
        order[at:at] = ([(0, "part")] if late else []) + late
    return order, aims


class Pile:
    """La pile d'un calque pendant qu'elle se monte : ce que chaque effet doit savoir des autres"""

    def __init__(self, o, homes, letters, own, img, order, aims):
        from . import eclairage, fx_rough
        self.o, self.homes, self.letters, self.own, self.img, self.aims = o, homes, letters, own, img, aims
        self.extra = {k if k not in MARKED else f"{k}{i}" for i, k in order if k in {"echo", *MARKED} or k == "tile" and not img} | ({eclairage.SUR} if eclairage.est(o) else set())
        self.has_stroke = any(k == "stroke" for _i, k in order)
        self.mat, self.strokes = o.active_material, {}
        self.scene = next(iter(scenes(o)), bpy.context.scene)
        self.order, self.rough = fx_rough.sort_out(o, order, homes)

    def recipe(self, i, kind, maker, name):
        """→ (corps, nom du groupe, autre calque lu, réglages à la place des siens, liens de plus)"""
        from . import fx_grains, fx_grains_trace, fx_path, fx_rough
        o, body, far, qs, more = self.o, BODY.get(kind), None, None, {}
        if kind in sous_texte.SOCKETS:
            body, name, more = sous_texte.recipe(o, i, kind)
            return body, name, None, None, more
        if kind == "rough":
            body, name, ins, more = fx_rough.recipe(o, self.order, i, aim(o, i, kind) if self.homes.get(i) is None else 0)
            qs = [(k, n, F) for n, k in ins.items()]
        elif kind == "stroke" and self.rough:
            body, name = (lambda net, geo, I: fx_path.stroke(net, geo, I, True)), name + " (brut)"
        if kind == "tile" and self.img:
            body, name = tile_image, name + " (image)"
        elif kind == "disp":
            far = carte(o, i)
            pic = image_node(far).image
            body, name = displace(pic), f"{name} · {pic.name} {'×'.join(map(str, legeres.taille(pic)))}"
        elif kind == "echo":
            from .fx_time import holder
            far = holder(o)
        if kind in fx_bend.BODY:
            body, name = fx_bend.recipe(o, i, kind, body, name)
        if maker:
            body, name = maker.recipe(o, i, kind, name, self.letters)
            if kind == "particles":                     # sa trace : un grain reste là où il est né
                from .fx_time import holder
                far = holder(o)
            if kind == "feu":
                far, qs = fx_feu.garde(o, i), []
            if kind == "grains":                        # les réglages relevés à la naissance passent par la trace
                far, qs = fx_grains_trace.holder(o, i), fx_grains.SOLO
        body, name, far = self.fitted(i, kind, body, name, far)
        if self.dosed(i, kind):
            name, more = f"{name} ({', '.join(fx_dosage.marque(o, i))})", more | {n: prop(i, k) for k, n in fx_dosage.ENTREES}
        if i in self.aims and kind != "part":
            body, name = fx_path.only(body, self.aims[i]), name + (" (fond seul)" if self.aims[i] == 1 else " (contour seul)")
        return body, name, far, qs, more

    def dosed(self, i, kind):
        """Une déformation dosée se règle dans sa géométrie ; le reste, dans les matières"""
        return kind in BEND and fx_dosage.on(self.o, i)

    def fitted(self, i, kind, body, name, far):
        """Le même effet, selon ce qu'est le calque (lettres, tracés, dossier) et ce que disent ses listes"""
        from . import fx_forme, fx_more, fx_parts, fx_path, fx_rope
        from . import fx_cloneur
        from .fx_time import holder
        from .comp import size_units
        o, letters, order, how, h = self.o, self.letters, self.order, deform, self.homes.get(i)
        if kind in BEND and o.type not in {"MESH", "GREASEPENCIL"}:
            how, name = (by_letter, name + " (lettres)") if letters else (outline_bare, name + " (contour)")
        if self.dosed(i, kind):
            body = fx_dosage.moins(body, fx_dosage.sorte(o, i), deform)      # chaque point ne fait qu'une partie du chemin
        if kind in BEND and h:
            x, y, *size = h[BOX][4:] if h.get(BOX) else (0, 0, *size_units(self.scene))

            def inside(net, geo, I, f=body, w=from_home(how)):
                w.home, w.frame = I["Dossier"], (*size, x, y)
                return f(net, geo, I, w)
            body, name = inside, name + " (dossier) {:g}×{:g}".format(*size) + (" {:g} {:g}".format(x, y) if h.get(BOX) else "")
        elif how is not deform:
            body = lambda net, geo, I, f=body, w=how: f(net, geo, I, w)
        elif kind == "boole":
            far = o.get(prop(i, "avec"))
            op = int(o.get(prop(i, "mode"), 1))
            body, name = fx_path.boole(op, far is None, o.type == "FONT"), f"{name} ({fx_path.OPS[op]}{', seul' if far is None else ''}{', texte' if o.type == 'FONT' else ''})"
        elif kind == "rope":
            far = fx_rope.holder(o)
        elif kind == "forme":
            sort = int(o.get(prop(i, "genre"), 3))
            body, name = fx_forme.body(sort), f"{name} ({sort})"
        elif kind == "effector":
            far, band, out = o.get(prop(i, "zone")), o.get(prop(i, "genre"), 0) > .5, o.get(prop(i, "agit"), 0) > .5
            far = far if isinstance(far, bpy.types.Object) else None
            whole = next(q for q in order if q[1] in {*COPIES, "effector"})[0] == i
            body, name = fx_more.effector(i, whole, band, out), f"{name} {i}" + " (seul)" * whole + " (bande)" * band + " (dehors)" * out
        elif kind == "repeat" and any(k == "effector" for _n, k in order):
            last = [n for n, k in order if k in COPIES][-1] == i
            body, name = (lambda net, geo, I: repeat(net, geo, I, True)) if last else body, name + " (en pièces)" * last
        elif kind == "cloneur":
            body, name = fx_cloneur.recipe(o, i, name)
            far = holder(o)
        elif kind == "tube":
            sort = fx_more.SORTS[int(o.get(prop(i, "genre"), 1))]
            body, name = fx_more.tube(sort), f"{name} ({sort})"
        elif kind == "mask" and plume_masque.used(o):
            body, name = (plume_masque.follow, name + " (bord doux)") if caches.DRAWN in o else (plume_masque.carry, name + " (plume)")
        elif (kind in fx_path.BODY or kind in fx_parts.BODY or kind in {"mask", *fx_dedans.BODY}) and letters:
            body, name = (lambda net, geo, I, f=body: f(net, geo, I, True)), name + " (lettres)"
        return body, name, far

    def given(self, i, kind, far):
        """Les matières et les calques que lit le groupe"""
        from .comp import size_units
        o, own, h, extra = self.o, self.own, self.homes.get(i), self.extra | fx_dosage.marque(self.o, i)
        paint = lambda *a: material(kind, i, own or (o if tints_of(o, i) else None), self.letters, *a)
        if kind in sous_texte.SOCKETS:
            tints = tints_of(o, i)
            return sous_texte.given(o, i, kind, lambda k: material(k, i, own or (o if tints else None), False, extra, tints, size_units(self.scene)), [bpy.data.materials.get(n) for n in self.strokes.values()])
        out = {"Matière 2": paint(extra, tints_of(o, i), size_units(self.scene))} if kind in {"stroke", "tube", "extrude"} else {"Matière 2": material(kind, i, o, self.letters, extra, tints_of(o, i), size_units(self.scene))} if kind in fx_dedans.BODY else {"Dossier": h or far} if h or far else {}
        if kind == "shatter":                           # les deux premiers contours, ou les deux tons d'un relief
            out.update(zip(("Matière 2", "Matière 3"), [bpy.data.materials.get(n) for n in self.strokes.values()]))
        if kind in PARTED:
            out["Matière 2"] = material(kind, i, o if kind == "feu" else own, False, extra | self.grain(i, kind))
            x = o.get(prop(i, "carte")) if kind == "particles" else None
            out["Calque"] = x if isinstance(x, bpy.types.Object) and x != o else None
        if kind == "grains":
            from .fx_grains_trace import source, value
            on = lambda k: x if isinstance(x := value(o, i, k), bpy.types.Object) and x != o else None
            out.update({"Calque": on("carte"), "Mur": on("mur"), "Émetteur": source(o, i)})
        if kind == "feu":
            out.update(fx_feu.given(o, i))
        if kind == "cloneur":
            from . import fx_cloneur
            out.update({s: fx_cloneur.given(o, i, k) for k, s in fx_cloneur.SOCKETS.items()})
        if kind in {"stroke", "tube", "extrude"}:
            self.strokes[i] = out["Matière 2"].name
            if kind == "extrude":                       # le biseau se dessine après la forme, les flancs avant : il lui faut sa matière
                out["Matière 3"] = paint(extra | {"biseau"}, tints_of(o, i))
                self.strokes[-i] = out["Matière 3"].name
        return out

    def grain(self, i, kind):
        """Le dessin et le mélange des grains : ils changent la matière"""
        from .fx_grains_trace import value
        return {f"d{int(value(self.o, i, 'dessin'))}", f"m{int(value(self.o, i, 'fusion'))}"} if kind == "grains" else set()

    def made(self, m, i, kind, maker):
        from . import fx_cloneur, fx_grains
        """Un effet qui a son propre groupe → ({entrée : réglage}, {entrée : valeur})"""
        o, h, qs = self.o, self.homes.get(i), FX[kind][3] if kind in FX else []
        body, name, far, other, more = self.recipe(i, kind, maker, fr(FX[kind][0]) if kind in FX else "Fond" if kind == "fond" else "Fond à part")
        qs = qs if other is None else other
        m.node_group = group(name, [fr(q[1]) for q in qs if q[2] == F] + list(maker.MORE[kind] if maker else ()) + [n for _k, n in fx_dosage.ENTREES if self.dosed(i, kind)], body, bool(kind in BEND and h) or far is not None or kind == "effector", fx_grains.SOCKETS[1:] if kind == "grains" else fx_feu.SOCKETS if kind == "feu" else tuple(fx_cloneur.SOCKETS.values()) if kind == "cloneur" else sous_texte.SOCKETS.get(kind, kind == "particles"))
        link = {fr(q[1]): prop(i, q[0]) for q in qs if q[2] == F} | more
        if kind == "rough" and o.type == "GREASEPENCIL" and "Encre" in o.modifiers:      # sur les traits, avant qu'ils deviennent des surfaces
            o.modifiers.move(len(o.modifiers) - 1, o.modifiers.find("Encre"))
        return link, self.given(i, kind, far)

    def soft(self, m, i, kind):
        """Ombre, lueur, flou ou contour progressif : le même groupe pour tous"""
        order, letters, extra = self.order, self.letters, self.extra | fx_dosage.marque(self.o, i)
        under = self.has_stroke and kind in ("blur", "feather")          # un groupe à part : les flous sans contour, et ceux des vieux projets, gardent le leur
        place = fx_juste.pose if kind == "shadow" and fx_juste.est(self.o, i, self.homes.get(i)) else None
        if kind == "shadow":
            place = fx_juste.etage(order, i, place)
        name = "Halo" + " (lettres)" * bool(letters) + " (sous le contour)" * under + (place.nom if place else "")
        fine = fx_flou.fine(self.o, i, self.homes.get(i))
        m.node_group = fx_flou.pose(letters, under, place) if fine else group(name, HALO, lambda net, geo, I: halo(net, geo, I, letters, under, place=place))
        if kind == "feather" and plume_masque.used(self.o):
            m.node_group = group("Contour progressif (plume)", HALO, plume_masque.melt)
        link, over = {"Rayon": prop(i, {"shadow": "lissage", "feather": "doux"}.get(kind, "rayon"))}, kind in ("blur", "feather")
        wide = kind == "glow" or self.has_stroke or any(k == "blur" for _i, k in order) and kind != "blur"
        fixed = {"Sorte": 1.0 if over else 0.0, "Large": float(kind == "glow" if fine else wide), "Bords mêlés": float(wide), "Matière 2": self.mat if over else material(kind, i, self.own, letters, {*extra, "fin"} if fine else extra)}
        fixed["Matière 3"] = next((bpy.data.materials.get(self.strokes[n]) for n, k in order if k == "stroke" and n in self.strokes), None)
        if kind == "shadow":
            link.update({"Direction": prop(i, "direction"), "Distance": prop(i, "distance")})
        return link, fixed

    def wire(self, m, i, kind, maker, link, fixed):
        for it in m.node_group.interface.items_tree:
            if it.in_out != "INPUT" or it.name == "Géométrie":
                continue
            s = getattr(m.properties.inputs, it.identifier)
            if it.name in link:
                for c in range(4) if it.socket_type == "NodeSocketColor" else (None,):
                    drive(self.o, m, it.identifier, link[it.name], c)
            elif maker and it.name in maker.MORE[kind]:
                maker.clock(self.o, m, it.identifier, it.name, i, self.scene)
            elif it.name == "Matière":
                s.value = self.mat
            elif it.name in fixed:
                s.value = fixed[it.name]

    def build(self):
        from . import fx_audio, fx_grains, fx_maille, fx_pieces, fx_reseau
        seen = set()
        for i, kind in self.order:
            if (i, kind) in seen:                       # deuxième passage du masque : son contour progressif, un flou
                kind = "feather"
            seen.add((i, kind))
            m = self.o.modifiers.new(f"{MOD}{FX[kind][0] if kind in FX else 'Fond' if kind == 'fond' else 'Fond à part' if kind == 'part' else 'Découpe' if kind == 'coupe' else 'Contour progressif'} {i}", "NODES")
            m.show_in_editmode = kind not in sous_texte.SOCKETS or not int(self.o.get(prop(i, "par"), 0))
            maker = next((m_ for m_ in (fx_pieces, fx_audio, fx_reseau, fx_grains, fx_maille, fx_feu) if kind in m_.MORE), None)      # effets qui lisent l'heure
            link, fixed = self.made(m, i, kind, maker) if kind in BODY or maker or kind in sous_texte.SOCKETS else self.soft(m, i, kind)
            self.wire(m, i, kind, maker, link, fixed)


def _net(o):
    """Le contour net par-dessus le flou date de la 0.8.6. Un vieux calque refait le note : sans cette marque, ses reflets dans les autres compos ne verraient rien de changé.
    Un reflet ne note rien lui-même, il reçoit la marque de son origine"""
    from .comp_lu import OF
    on = {k for _i, k, act in stack(o) if act}
    want = "stroke" in on and bool(on & {"blur", "feather"})
    if want != ("ak_net" in o) and OF not in o:
        if want:
            o["ak_net"] = 1
        else:
            del o["ak_net"]


def build(o):
    from . import comp_lu, fx_more, fx_parts, fx_path, fx_rope, fx_rough, lettres_flou, mattes_image, text_range
    if o.type not in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}:
        return
    clear(o)
    _net(o)
    on, homes = [(i, k) for i, k, act, _h in full(o) if act], {i: h for i, _k, _on, h in full(o)}
    letters = text_range.build(o, o.active_material)
    own = o if caches.live(o) or comp_lu.frames(o) or fx_dosage_lu.dessinees(o) else None               # avec des caches, ses propres matières
    BODY.update(fx_path.BODY, **fx_parts.BODY, **fx_bend.BODY, **fx_dedans.BODY, forme=None, cloneur=None, rope=fx_rope.body, tube=fx_more.tube("tube"), extrude=fx_more.extrude, effector=fx_more.effector, stroke=fx_path.stroke, fond=fx_path.fond, part=fx_path.part, rough=fx_rough.fond())
    img = image_node(o)
    p = Pile(o, homes, letters, own, img, *ordered(o, on, homes, letters, img))
    p.build()
    if letters:
        lettres_flou.fin(o, o.active_material)
    if o.type in {"CURVE", "FONT"} and "ak_roto" not in o:      # rempli par Blender, le tracé d'origine serait perdu pour les effets
        want = "NONE" if p.order and not letters or "Remplissage" in o.modifiers else "BOTH"
        if o.data.fill_mode != want:
            o.data.fill_mode = want
    if caches.DRAWN in o:
        o["ak_bord"] = int(plume_masque.used(o))
    if own:
        mattes_image.build(o, [bpy.data.materials.get(n) for n in p.strokes.values()])
