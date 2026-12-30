"""Changer la cadence d'une compo sans changer sa vitesse"""
from . import bench, dessins_curseur, encres, expr_commandes, expr_notes, feuille, feuille_numeros, liens, modele3d_temps, physique_notes, remap, son_fondu, tc
from .anim2d import FAR
from .reperes import T


def curves(s):
    """Toutes les courbes qui servent à cette compo : calques, tracés, matières, réglages de la scène"""
    seen, out = set(), []
    for o in s.objects:
        if o and "ak_cp_de" in o:                       # le contenu d'une compo posée a ses clés dans la sienne
            continue
        for x in (o, o.data, *[m.material for m in o.material_slots], *[m.material.node_tree for m in o.material_slots if m.material]) if o else ():
            if x and x not in seen and x.animation_data and x.animation_data.action:
                seen.add(x)
                out += list(T().curves_of(x))
    return out + (list(T().curves_of(s)) if s.animation_data and s.animation_data.action else [])


def redraw(o, at, k):
    """Les dessins de ce calque passent de l'image f à l'image at(f), avec leurs couleurs, leurs liens et le curseur qui les choisit"""
    g, gone, kept = o.data, set(), set()
    for lay in g.layers:
        F, seen = sorted((f.frame_number for f in lay.frames), reverse=k > 1), {}
        for f in F:
            n = at(f)
            if n in seen:
                lay.frames.remove(f)                    # deux dessins sur la même image : le premier traité reste
                gone.add(f)
            else:
                seen[n] = f
                kept.add(f)
                lay.frames.move(f, f + FAR)             # en deux temps : l'image d'arrivée peut encore porter un dessin qui n'est pas parti
        for n, f in seen.items():
            lay.frames.move(f + FAR, n)
    gone -= kept                                        # il reste dans un autre sous-calque : ses couleurs et ses réglages aussi
    dessins_curseur.slider(o, {}, at)
    encres.follow(o, {f: at(f) for f in encres.inks(g)}, gone)
    liens.follow(g, {f: at(f) for f in (*liens.notes(g), *feuille_numeros.notes(g))}, gone)


def set_fps(s, fps):
    """Change la cadence sans changer la vitesse : clés, barres, marqueurs et zone de travail gardent leur place en secondes"""
    old, fps = bench.fps(s), tc.exact(fps)
    k, a = fps / old, s.frame_start
    if abs(k - 1) < 1e-6:
        return
    if tc.rate(old)[0] == tc.rate(fps)[0]:              # 24 et 23,976 : mêmes images, lues à peine plus lentement
        k = 1.0
    remap.scale(curves(s), a, k)
    at = lambda f: round(a + (f - a) * k)
    for o in s.objects:
        if "ak_cp_de" in o:
            continue
        if o.ak_duree:
            T().set_span(o, at(o.ak_entree), max(at(o.ak_entree), at(o.ak_sortie + 1) - 1))
        physique_notes.revise(o, (at, k))
        if "ak_start" in o:
            o["ak_start"] = a + (o["ak_start"] - a) * k
        son_fondu.cadence(o, k)
    modele3d_temps.cadence(s, a, k)
    for o in {o.data: o for o in s.objects if o.type == "GREASEPENCIL" and "ak_cp_de" not in o}.values():       # les dessins 2D changent d'image
        redraw(o, at, k)
    for m in s.timeline_markers:
        m.frame = at(m.frame)
    feuille.cadence(s, at)
    if s.use_preview_range:
        s.frame_preview_start, s.frame_preview_end = at(s.frame_preview_start), at(s.frame_preview_end + 1) - 1
    now = at(s.frame_current)
    s.frame_end = max(a, at(s.frame_end + 1) - 1)
    tc.apply(s, fps)
    s.ak_tc_start = round(s.ak_tc_start * k)
    s.frame_set(now)
    modele3d_temps.accorde(s)
    for o in s.objects:                                 # les expressions sont écrites image par image
        if expr_notes.KEY in o and "ak_cp_de" not in o:
            for p, r in expr_notes.recs(o).items():
                if r.get("on"):
                    expr_commandes.put(o, p, r["t"], comme=r)
