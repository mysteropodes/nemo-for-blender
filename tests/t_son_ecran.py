"""À l'écran : trois sons de suite dans la file, puis un export direct ; Blender 5.2 les écrit en arrière-plan"""
import os, sys, shutil, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import renders
D = os.environ["S"] + "/out/son_file"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D); P = {"t": 0}
def pose():
    S().sequence_editor_create().strips.new_sound("bip", os.environ["S"] + "/snd/bip.wav", 1, 0); S().frame_end = 49
    for k, c in (("a", "MP3"), ("b", "AAC"), ("c", "WAV")): renders.add(S(), f"{D}/{k}", "SOUND").codec = c
def file():
    with vue(): bpy.ops.nemo_kit.queue("EXEC_DEFAULT", do="RUN")
def attend():
    P["t"] += 1
    if renders._now and P["t"] < 200: Q.insert(0, attend)
def direct():
    with vue(): bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=D + "/d", kind="SOUND", codec="MP3", launch=True)
def duree(f): r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", D + "/" + f], capture_output=True, text=True).stdout.strip(); return float(r) if r.replace(".", "").isdigit() else 0
def fini(): L = {f: duree(f) for f in ("a.mp3", "b.aac", "c.wav", "d.mp3")}; ok("quatre sons de deux secondes, aucun reste", all(abs(v - 2) < .15 for v in L.values()) and len(os.listdir(D)) == 4 and [x.state for x in S().ak_rendus] == ["DONE"] * 3, (L, os.listdir(D), [x.state for x in S().ak_rendus]))
Q = [pose, rien, rien, file, rien, attend, *[rien] * 6, direct, attend, *[rien] * 4, fini]
deroule(Q)
