"""Les brosses à texture, à la souris : dessiner en voyant la texture pendant le geste, la page « Texture » de l'atelier, le choix de l'image, annuler. Les captures se regardent."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import *
from bl_ext.user_default.nemo_kit import anim2d, pelure_traits, brosses as br, brosses_atelier as at, brosse_texture as tx, brosses_vitrine as V, paint, panes
Z = {}
onde = lambda y, a=300, b=1600: [(x, y + 40 * math.sin((x - a) / 110)) for x in np.linspace(a, b, 26)]
def neuf(): br.choix.name = f"essai_brosses_{os.getpid()}.json"; br.choix.now = None; br.FILE = f"essai_mes_brosses_{os.getpid()}.json"; br._etat["mes"] = {}; br.pick("Encre"); br.held().taille = 60; at.ici.update(edit=False, traits=[])
def calque_(): return bpy.context.view_layer.objects.active
def fini(): m = calque_().modifiers[paint.MOD]; return m.show_viewport
def numeros(): a = dr().attributes.get(tx.NUM); return [q.value for q in a.data] if a else []
def fait(**k):
    def f():
        with vue(): bpy.ops.nemo_kit.brosse_range(**k)
    return f
def page(k):
    def f():
        with vue(): bpy.context.window_manager.ak_brosse_page = k
    return f
def image(n):
    with vue(): bpy.ops.nemo_kit.brosse_image(name=n)
def va(f):
    with vue(): S().frame_set(f)
    if f > 1 and not any(q.frame_number == f for q in lay().frames): lay().frames.new(f); anim2d.touch(calque_())
def vus():
    with vue(): return pelure_traits.shown(bpy.context)
def choix():
    r = next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI"); ev(r.x + r.width * .4, r.y + r.height * .5)
    with bpy.context.temp_override(window=W(), area=next(a for a in W().screen.areas if panes.side_of(a) == "R"), region=r): bpy.ops.wm.call_panel(name="AK_PT_brosse_images")
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, neuf, *PAUSE, trace(onde(120)), *PAUSE, dit("sans texture : les traits bruts pendant qu'on dessine", lambda: not fini() and paint.ENCRE not in calque_())]
for i, k in enumerate(("Craie grasse", "Brosse à soies", "Chevrons", "Chaîne", "Corde")):
    Q += [lambda k=k: (br.pick(k), setattr(br.held(), "taille", 70), Z.update(n=n())) and None, rien, trace(onde(260 + 130 * i)), *PAUSE, dit(f"{k} : posée avec sa texture", lambda: n() == Z["n"] + 1 and numeros()[-1], lambda: (Z["n"], n(), numeros()[-3:]))]
Q += [loin, *PAUSE, dit("la texture se voit sans quitter le dessin, pelure d'oignon allumée", lambda: S().ak_onion and not S().ak_onion_line and calque_().mode != "OBJECT" and fini(), lambda: (S().ak_onion, calque_().mode, fini())), shot("traits"),
      lambda: br.pick("Perles"), note("n", n), geste(lambda: [*tire(*ecr(400, 950), 500, 0, fin=False), lambda: Z.update(cours=(n(), numeros()[-1])) and None, shot("pendant"), lambda: touche("ESC"), rien, lambda: ev(*ecr(700, 950), "LEFTMOUSE", "RELEASE")]), *PAUSE,
      dit("pendant le geste aussi ; Échap retire le trait", lambda: Z["cours"][0] > M["n"] and Z["cours"][1] and n() == M["n"], lambda: (M["n"], Z["cours"], n())), note("n", n), annule, *PAUSE, dit("annuler retire un trait", lambda: n() == M["n"] - 1, lambda: (M["n"], n())),
      lambda: va(5), *PAUSE, trace(onde(500)), *PAUSE, loin, *PAUSE, dit("sur le dessin suivant, celui d'avant reste en contour, par le kit", lambda: len(anim2d.keys(calque_())) == 2 and fini() and not lay().use_onion_skinning and vus() == [calque_()], lambda: (anim2d.keys(calque_()), fini(), lay().use_onion_skinning, vus())), shot("pelure"), lambda: va(1), *PAUSE,
      fait(do="EDIT", name="Craie grasse"), *PAUSE, page("MATIERE"), *PAUSE, *PAUSE, shot("page_texture"), choix, *PAUSE, *PAUSE, shot("choix_image"), esc, *PAUSE, lambda: image("hachures"), *PAUSE, dit("choisir une image la met sur la brosse", lambda: br.held().image == "hachures" and br.changed()), shot("hachures"),
      lambda: setattr(br.held(), "sorte", "DOTS"), *PAUSE, shot("tampons"), lambda: image(""), *PAUSE, dit("aucune : la brosse redevient pleine", lambda: br.held().image == ""), shot("aucune"), fait(do="CLOSE"), *PAUSE, *PAUSE, shot("liste"), lambda: br.pick(br.PLAIN)]
deroule(Q)
