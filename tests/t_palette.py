"""Palettes reliées aux calques"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import palette as P, fx, layers, aplats, shape_look
wm = bpy.context.window_manager; compo(400, 200)
def forme(k, x, c):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=k, color=c); o = bpy.context.object; o.scale = (.25,) * 3; o.location.x = x; return o
def choisir(*L):
    for o in bpy.context.scene.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0] if L else None
R, V, B = P.from_hex("FF3020"), P.from_hex("20C040"), P.from_hex("3F6BF5")
a, b, c = forme("RECT", -1.4, R), forme("RECT", 0, R), forme("ELLIPSE", 1.4, V)
ok("hexa aller-retour", [P.hexa(x) for x in (R, V, B)] == ["FF3020", "20C040", "3F6BF5"])
choisir(); bpy.ops.nemo_kit.palette(do="COMP"); p = P.current()
ok("relevé : deux teintes, la plus portée d'abord", [P.hexa(w.color) for w in p.swatches] == ["FF3020", "20C040"] and len(P.wearers(bpy.context.scene, p.swatches[0].uid)) == 2)
p.swatches[0].color = B; q = rendu("pal1")
ok("changer la teinte change ses deux calques au rendu, pas l'autre", proche(q(60, 100)[:3], (0x3F, 0x6B, 0xF5)) and proche(q(200, 100)[:3], (0x3F, 0x6B, 0xF5)) and proche(q(340, 100)[:3], (0x20, 0xC0, 0x40)), (q(60, 100), q(340, 100)))
choisir(c); wm.ak_pal_where = "LINE"; bpy.ops.nemo_kit.swatch(uid=p.swatches[0].uid)
ok("contour posé et relié", c.ak_line_on and P.close(c.ak_line_color, B) and len(P.links(c)) == 2, P.links(c))
p.swatches[0].color = R; ok("le contour suit", P.close(c.ak_line_color, R))
wm.ak_pal_where = "FILL"; bpy.ops.nemo_kit.duplicate(); d = bpy.context.object; p.swatches[1].color = (1, 1, 1); ok("une copie reste reliée", d != c and P.close(aplats.flat_color(d), (1, 1, 1)) and P.close(aplats.flat_color(c), (1, 1, 1)))
choisir(d); bpy.ops.nemo_kit.palette(do="FREE"); p.swatches[1].color = V; ok("détachée, elle garde sa couleur", P.close(aplats.flat_color(d), (1, 1, 1)) and P.close(aplats.flat_color(c), V))
wm.clipboard = "https://coolors.co/264653-2a9d8f-e9c46a  .x{color:#F4A261}"; bpy.ops.nemo_kit.palette(do="PASTE"); n = P.current()
ok("codes collés (adresse et css)", not bpy.app.background and [P.hexa(w.color) for w in n.swatches] == ["264653", "2A9D8F", "E9C46A", "F4A261"] or [P.hexa(x) for _n, x in P.read_text("https://coolors.co/264653-2a9d8f-e9c46a  .x{color:#F4A261}")] == ["264653", "2A9D8F", "E9C46A", "F4A261"])
if n == p or len(n.swatches) != 4: n = P.new("Autre", [P.from_hex(h) for h in ("264653", "2A9D8F", "E9C46A", "F4A261")])
choisir(); bpy.ops.nemo_kit.palette(do="SWAP"); ok("échange de palette, teinte pour teinte", P.hexa(aplats.flat_color(a)) == "264653" and P.hexa(aplats.flat_color(c)) == "2A9D8F", [P.hexa(aplats.flat_color(o)) for o in (a, b, c)])
choisir(a, b, c); bpy.ops.nemo_kit.palette(do="SPREAD"); L = [P.hexa(aplats.flat_color(o)) for o in P.bench.picked(bpy.context)]; ok("répartir dans l'ordre", L == ["264653", "2A9D8F", "E9C46A"], L)
bpy.ops.nemo_kit.swatch_edit(do="PICK", i=1); ok("trouver les calques d'une teinte", len(bpy.context.selected_objects) >= 1 and all("ak_teintes" in o for o in bpy.context.selected_objects))
import struct
def bloc(n, v): s = (n + "\0").encode("utf-16-be"); d = struct.pack(">H", len(n) + 1) + s + b"RGB " + struct.pack(">3fH", *v, 0); return struct.pack(">HI", 1, len(d)) + d
f = OUT + "/essai.ase"; open(f, "wb").write(b"ASEF" + struct.pack(">HHI", 1, 0, 2) + bloc("Corail", (1, .5, .25)) + bloc("Nuit", (0, 0, .2)))
bpy.ops.nemo_kit.palette_open(filepath=f); ok("fichier .ase", [(w.name, P.hexa(w.color)) for w in P.current().swatches] == [("Corail", "FF8040"), ("Nuit", "000033")], [(w.name, P.hexa(w.color)) for w in P.current().swatches])
im = bpy.data.images.new("photo", 60, 20); im.pixels[:] = [v for y in range(20) for x in range(60) for v in ((1, 0, 0, 1) if x < 30 else (0, 0, 1, 1) if x < 50 else (1, 1, 0, 1))]
C = {P.hexa(x) for x in P.dominant(im)}; ok("couleurs dominantes d'une image", C == {"FF0000", "0000FF", "FFFF00"}, C)
n = len(P.every()); bpy.ops.nemo_kit.palette(do="DELETE"); ok("supprimer une palette", len(P.every()) == n - 1)
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/pal.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/pal.blend"); ok("gardée dans le projet", len(P.every()) == n - 1 and any("ak_teintes" in o for o in bpy.data.objects))
print("FIN")
