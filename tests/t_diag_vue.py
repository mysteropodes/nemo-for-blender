"""Diagnostic, pas un essai : ce que contient chaque tranche de la vue des modes de fusion, étape par étape"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
t0 = time.time()
def moy(off):
    b = off.texture_color.read(); b.dimensions = off.width * off.height * 4; p = np.array(b, np.float32).reshape(-1, 4); return [round(float(v), 3) for v in p.mean(0)]
def dis(*a): print("DIAG", round(time.time() - t0, 1), *a, flush=True)
def nue(n, **m):
    """La vue de Blender seule, sans la fusion"""
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); sp = a.spaces.active; r3 = sp.region_3d; off = gpu.types.GPUOffScreen(r.width, r.height, format="RGBA16F")
    proj = r3.window_matrix if not m.get("slab") else fusion._slab(r3.window_matrix, r3.view_matrix.inverted().translation.z, -fusion.FAR, fusion.FAR)
    off.draw_view3d(S(), W().view_layer, sp, r, r3.view_matrix, proj, do_color_management=False, draw_background=False); dis(n, moy(off))
def tranches():
    if not hasattr(fusion, "_vraie"):
        fusion._vraie = fusion._slice, fusion._pass
        def sl(scene, at, lo, hi, samples, clear, off, cut): fusion._vraie[0](scene, at, lo, hi, samples, clear, off, cut); dis("  tranche", round(lo, 3), round(hi, 3), "clear", clear, "cut", cut, moy(off))
        def pa(mode, a, b, org, bg=None): fusion._vraie[1](mode, a, b, org, bg); dis("  passe", mode, [round(float(v), 3) for v in np.array(gpu.state.active_framebuffer_get().read_color(0, 0, 200, 200, 4, 0, "FLOAT").to_list(), np.float32).reshape(-1, 4).mean(0)])
        fusion._slice, fusion._pass = sl, pa
def moteur(): sp = A("VIEW_3D").spaces.active; dis("rendu", S().render.engine, sp.shading.type, "taa", S().eevee.taa_samples, "gpu", gpu.platform.backend_type_get(), "prog", fusion.program(S(), fusion.shown(S()) if hasattr(fusion, "shown") else [], 1)[:6])
def fond(): C["B"].active_material.ak_mode = "MULTIPLY"; W().view_layer.update(); fusion.refresh(S())
def fin(): dis("vue", {k: (v if isinstance(v, (int, float, str, bool, type(None))) else type(v).__name__) for k, v in fusion._view.items()}); (v, va) = vu(); dis("vu", [round(float(q), 3) for q in v.reshape(-1, 3).mean(0)])
L = [debut, cadre, rien, moteur]
for i in range(4): L += [lambda i=i: nue(f"vue seule {i}"), lambda i=i: nue(f"vue coupée {i}", slab=True), rien]
L += [tranches, fond, rien, rien, lisse, fin, *[rien] * 10, lisse, fin, lambda: nue("vue seule, fin")]
lance(L)
