"""Tirer une valeur dans la timeline, avec les touches d'After : Maj = 10 fois plus, Cmd = 10 fois plus fin, changement de touche en route"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import skin, tl_places
P = {}
def prep():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="SOLID")
    o = bpy.context.object; o.name = "A"; T.show(o, {"location"})
def pt():
    r = G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=r): s = next(q for q in T.rows(bpy.context, r)[1] if q[0].name == "A" and q[1] == "location")
    return r.x + T.px(tl_places.VALUE + 8), r.y + (s[2] + s[3]) / 2
def bas(): P["p"] = pt(); P["v"] = O("A").location.x; ev(*P["p"]); ev(*P["p"], "LEFTMOUSE", "PRESS")
def va(dx, **m): return lambda: ev(P["p"][0] + dx, P["p"][1], **m)
def haut(dx): return lambda: ev(P["p"][0] + dx, P["p"][1], "LEFTMOUSE", "RELEASE")
def lu(n, v): return lambda: ok(n, abs((O("A").location.x - P["v"]) * 100 - v) < .6, (O("A").location.x - P["v"]) * 100)
def encart():
    a = A("DOPESHEET_EDITOR")
    with bpy.context.temp_override(window=W(), area=a): a.spaces.active.show_region_hud = True
    r = G("DOPESHEET_EDITOR", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.nemo_kit.reveal("INVOKE_DEFAULT", True, prop="P")
def retire(): ok("l'encart de la dernière action quitte la timeline", not A("DOPESHEET_EDITOR").spaces.active.show_region_hud); T.show(O("A"), {"location"})
deroule([esc, prep, rien, encart, *[rien] * 22, retire, rien, rien, bas, va(20), va(40), haut(40), rien, lu("sans touche : 40 px", 40), bas, va(20, shift=True), va(40, shift=True), haut(40), rien, lu("Maj : 400 px", 400),
 bas, va(20, oskey=True), va(40, oskey=True), haut(40), rien, lu("Cmd : 4 px", 4), bas, va(20), va(30, shift=True), va(40), haut(40), rien, lu("Maj en cours de route : 20 + 100 + 10", 130),
 bas, va(30), lambda: touche("ESC"), rien, rien, lu("Échap remet la valeur", 0)], .12)
