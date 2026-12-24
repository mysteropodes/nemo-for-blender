"""Quelles images l'aperçu garde, dans quel ordre, et lesquelles partent. Du calcul pur : se joue aussi sans Blender (python3 tests/t_apercu_memoire.py)"""
import os
try: from bl_ext.user_default.nemo_kit.apercu_memoire import ordre, suites, Reserve
except ImportError: exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit", "apercu_memoire.py"), encoding="utf-8").read())
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
ok("de la tête à la fin, puis le début", ordre(3, 0, 5) == [3, 4, 5, 0, 1, 2]); ok("tête hors de la zone", ordre(9, 2, 4) == [2, 3, 4] == ordre(0, 2, 4)); ok("une seule image", ordre(7, 7, 7) == [7])
ok("morceaux de la barre", suites([14, 12, 20, 13]) == [(12, 14), (20, 20)] and suites([]) == [])
R = Reserve(100)
for f in range(10): R.pose(f"k{f}", f"img{f}", 10, 4)
ok("pleine sans dépasser", len(R) == 10 and R.total == 100 and R.tient(10) == 10); R.pose("k3", "neuve", 10, 16); ok("remplacée, comptée une fois", R.total == 100 and R.finesse("k3") == 16 and R.partis == ["img3"] and R.prend("k3") == "neuve"); R.partis.clear()
plan = {f: f"k{f}" for f in range(8)}; r = R.rangs(plan, ordre(4, 0, 7)); R.allege(r, 10); ok("ce qui ne sert plus part d'abord", R.partis == ["img8"], R.partis)
R.allege(r, 30); ok("puis le plus loin de la tête", R.partis == ["img8", "img9", "neuve"], R.partis); ok("sous la limite", R.total + 30 <= R.limite)
r = R.rangs({0: "a", 1: "b", 2: "a"}, [2, 0, 1]); ok("deux images pareilles, une seule place", r == {"a": 0, "b": 1}, r)
R.allege(R.rangs(plan, ordre(4, 0, 7)), 95); ok("la plus utile reste la dernière", R.total == 0 or list(R.images) == ["k4"], list(R.images)); R.vide(); ok("vidée", len(R) == 0 and R.total == 0 and R.prend("k4") is None and R.finesse("k4") == 0); ok("plus grosse que la limite : une place quand même", Reserve(5).tient(10) == 1)
print("FIN", flush=True)
