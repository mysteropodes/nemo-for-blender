"""Les raccourcis d'After au clavier : outils, propriétés, calques, et l'option qui les coupe."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tools, fx, fx_pile, shortcuts, trace
B = lambda: bpy.context.view_layer.objects.active
def cur():
    with vue(): return tools.current(bpy.context)
def mode(m):
    with vue(): return bpy.ops.object.mode_set(mode=m)
def tl(k, **m): return lambda: touche(k, "DOPESHEET_EDITOR", **m)
def v(k, **m): return lambda: touche(k, **m)
def prep():
    with vue():
        for n in ("A", "B", "C"):
            bpy.ops.nemo_kit.add_layer(kind="RECT"); B().name = n
        fx.add(bpy.context, O("A"), "mask"); T.pick(bpy.context, [O("A")])
rev = lambda n="A": set(T.shown(O(n)))
def outil(ou):
    f = v if ou == "compo" else tl
    L = []
    for k, m, want in (("H", {}, "HAND"), ("Z", {}, "ZOOM"), ("W", {}, "ROTATE"), ("Y", {}, "ANCHOR"), ("C", {}, "ORBIT"), ("C", {}, "PAN"), ("C", {}, "DOLLY"), ("ONE", {}, "ORBIT"), ("TWO", {}, "PAN"), ("THREE", {}, "DOLLY"),
                       ("G", {}, "PEN"), ("C", {}, "ORBIT"), ("Q", {}, "RECT"), ("T", {"oskey": True}, "TEXT"), ("P", {"oskey": True}, "PUPPET"), ("V", {}, "SELECT")):
        L += [f(k, **m), rien, lambda k=k, w=want: ok(f"{k} depuis {ou} : {w}", cur() == w, cur()), rien]
    return L
def attend(): bpy.app.timers.register(lambda: None, first_interval=.1)
deux = lambda k, f: [lambda: (T.show(O("A"), ()), T.pick(bpy.context, [O("A")])), pause, lambda: (f(k)(), f(k)()), rien, rien]
def pause(): R["t"] = 0; shortcuts.AK_OT_reveal_more.last[:] = ["", 0.0]
P = int(os.environ.get("PART", 0))
Q = [esc, rien, prep, rien, *(outil("compo") if P in (0, 1) else []), *(outil("timeline") if P in (0, 2) else []),
     lambda: T.pick(bpy.context, [O("A")])]
for n, ou, f in ((3, "compo", v), (4, "timeline", tl)):
    if P not in (0, n): continue
    Q += [pause, lambda: T.show(O("A"), ()), f("F"), rien, rien, lambda ou=ou: ok(f"F ({ou}) : contour progressif", rev() == {'["fx1_doux"]'}, rev()),
          *deux("M", f), lambda ou=ou: ok(f"MM ({ou}) : tout le masque", {'["fx1_doux"]', '["fx1_ext"]'} <= rev(), rev()),
          lambda: (setattr(O("A"), "rotation_euler", (0, 0, 1)), setattr(O("A"), "scale", (1, 1, 1))), *deux("U", f), lambda ou=ou: ok(f"UU ({ou}) : modifiees", "rotation_euler" in rev() and "scale" not in rev(), rev()),
          pause, lambda: T.show(O("A"), ()), f("E"), rien, rien, lambda ou=ou: ok(f"E ({ou}) : effets", rev() == set(fx_pile.paths(O("A"))), rev()),
          pause, f("A"), rien,
          f("L", oskey=True), rien, lambda ou=ou: ok(f"Cmd+L ({ou})", O("A").hide_select), f("L", oskey=True, shift=True), rien, lambda ou=ou: ok(f"Cmd+Maj+L ({ou})", not O("A").hide_select),
          f("NUMPAD_2"), rien, lambda ou=ou: ok(f"numero 2 ({ou})", [o.name for o in T.picked_layers(bpy.context)] == [T.layers(bpy.context)[1].name], [o.name for o in T.picked_layers(bpy.context)]),
          lambda: T.pick(bpy.context, [O("A")]), lambda: R.update(s=O("A").scale.x, r=O("A").rotation_euler.z), f("NUMPAD_PLUS"), rien, f("NUMPAD_PLUS", oskey=True), rien,
          lambda ou=ou: ok(f"pave + ({ou})", abs(R["r"] - O("A").rotation_euler.z - .01745) < 1e-3 and abs(O("A").scale.x - R["s"] - .01) < 1e-4, (O("A").rotation_euler.z, O("A").scale.x)),
          lambda: (R.update(n=len(bpy.data.objects)), S().frame_set(20)), f("X"), rien, lambda ou=ou: ok(f"X n'efface rien ({ou})", len(bpy.data.objects) == R["n"]), f("D"), rien, lambda ou=ou: ok(f"D n'efface rien ({ou})", len(bpy.data.objects) == R["n"]),
          f("I", alt=True), rien, lambda ou=ou: ok(f"Alt+I coupe le debut ({ou})", T.span_of(O("A"), S())[0] == 20, T.span_of(O("A"), S())), lambda: O("A").__setattr__("ak_duree", False),
          f("F2"), rien, lambda ou=ou: ok(f"F2 deselectionne ({ou})", not bpy.context.selected_objects), lambda: T.pick(bpy.context, [O("A")]), lambda: R.update(x=O("A").location.x), f("RIGHT_ARROW"), rien,
          lambda ou=ou: ok(f"fleche : 1 pixel ({ou})", abs(O("A").location.x - R["x"] - .01) < 1e-5, O("A").location.x - R["x"])]
def compte(): return sum(len(k.keymap_items) for k in bpy.context.window_manager.keyconfigs.addon.keymaps)
if P in (0, 1): Q += [lambda: R.update(k=compte()), lambda: setattr(shortcuts.prefs(), "after_keys", False), rien, v("H"), rien, lambda: ok("option coupee : H ne fait plus rien d'After", cur() != "HAND" and compte() < R["k"] - 200, (cur(), compte(), R["k"])),
      lambda: setattr(shortcuts.prefs(), "after_keys", True), rien, lambda: ok("option remise", compte() == R["k"], (compte(), R["k"])), v("H"), rien, lambda: ok("H remarche", cur() == "HAND", cur()), v("V"), rien]
deroule(Q, .12)
