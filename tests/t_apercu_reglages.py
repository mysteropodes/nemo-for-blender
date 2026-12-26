"""Chaque réglage que Blender connaît, changé un par un : si l'image change et que l'aperçu la croit toujours bonne, c'est un échec. PART=1/4 : un quart des réglages. FUSION=1 : avec modes de fusion"""
import os, re, sys, time; sys.path.insert(0, os.path.dirname(__file__)); os.environ["CAS"] = "rien"
import ecran; vrai_lance, ecran.lance = ecran.lance, lambda *a, **k: None
exec(open(os.path.join(os.path.dirname(__file__), "t_apercu_faux.py")).read()); lance = vrai_lance
PART, SUR = map(int, (os.environ.get("PART") or os.environ.get("PARTIE") or "1/1").rstrip("f").split("/")); FI = 26
PASSE = {"preview_pixel_size",      # la résolution change la taille de l'image, pas ce qu'elle montre : la comparaison au pixel n'a pas de sens. t_apercu_zoom l'éprouve
         "depsgraph", "rna_type", "name", "original", "library", "override_library", "asset_data", "preview", "animation_data", "users", "session_uid", "tag", "bl_rna", "frame_current", "frame_subframe", "frame_float", "frame_current_final", "tool_settings", "window_managers", "mode", "camera", "engine", "use_nodes", "is_evaluated", "sequence_editor",
         "enabled", "hide_value",      # la prise d'un nœud : le kit n'y touche pas. Un Blender 5.3.1 neuf, sans le kit, se fige aussi sur l'entrée d'un arbre de géométrie (vérifié le 24/12)
         "ak_2d", "ak_channel", "ak_exposure", "ak_alpha", "ak_see_shot", "ak_compo", "ak_timeline"}
if bpy.app.version < (5, 3): PASSE.add("preview_pause")      # Cycles 5.2 y cherche la fenêtre où l'on clique : changé par un script, il s'arrête, avec ou sans le kit
def sujets():
    s = S(); q = AI.permis(s); AG.plan(s); L, vus, todo = [], set(), [s, *s.objects]
    while todo:
        x = todo.pop(0); f = AC._fiches.get(x.session_uid)
        if f is None or x.session_uid in vus or isinstance(x, bpy.types.Image): continue
        vus.add(x.session_uid); L.append(x); todo.extend(f.refs)
    return L
def marche(x, chemin, n=0):
    """(chose, réglage) de tout ce qu'un élément contient"""
    for p in x.bl_rna.properties:
        if p.identifier in PASSE or p.identifier.startswith("bl_"): continue
        try: v = getattr(x, p.identifier)
        except Exception: continue
        if p.type == "POINTER":
            if v is not None and (not isinstance(v, bpy.types.ID) or v.is_embedded_data) and n < 4: yield from marche(v, chemin + "." + p.identifier, n + 1)
        elif p.type == "COLLECTION":
            if n < 5:
                for i, y in enumerate(list(v)[:40 if p.identifier in {"nodes", "inputs", "outputs", "modifiers", "constraints", "layers"} else 1]):
                    if not isinstance(y, bpy.types.ID): yield from marche(y, f"{chemin}.{p.identifier}[{i}]", n + 1)
        elif not p.is_readonly and p.type in {"FLOAT", "INT", "BOOLEAN", "ENUM", "STRING"}: yield x, p, chemin + "." + p.identifier
def autre(p, v):
    if p.type == "BOOLEAN": return [not v[0], *v[1:]] if getattr(p, "is_array", False) else not v
    if p.type == "FLOAT": f = lambda a: a + .37 if a + .37 <= p.hard_max else a - .37; return [f(v[0]), *v[1:]] if getattr(p, "is_array", False) else f(v)
    if p.type == "INT": f = lambda a: a + 1 if a + 1 <= p.hard_max else a - 1; return [f(v[0]), *v[1:]] if getattr(p, "is_array", False) else f(v)
    if p.type == "STRING": return None if getattr(p, "subtype", "") in {"FILE_PATH", "DIR_PATH"} or not v else v + "x"
    K = [i.identifier for i in p.enum_items]; return (None if p.is_enum_flag or len(K) < 2 or v not in K else K[(K.index(v) + 1) % len(K)])
def choix():
    """Deux exemplaires de chaque réglage suffisent, mais tous ceux des effets posés"""
    n, L = {}, []
    for x in sujets():
        for y, p, chemin in marche(x, x.id_type + " " + x.name):
            if re.fullmatch(r"ak_[a-z]+\d+(_\d+)?", p.identifier) and not y.is_property_set(p.identifier): continue
            k = x.id_type + (y.bl_idname if isinstance(y, bpy.types.Node) else "") + re.sub(r"\[\d+\]", "", chemin.replace(x.name, "")); n[k] = n.get(k, 0) + 1
            if n[k] <= 2: L.append((x, p, chemin))
    return L
def chose(x, chemin):
    """Ce que désigne ce chemin, relu à chaque fois : un bout de maillage gardé d'une image à l'autre est jeté par Blender, et le relire le fait tomber"""
    return eval("x" + chemin[len(x.id_type + " " + x.name):].rpartition(".")[0], {"x": x})
def monte2(): AG.reglages().apercu_memoire = 256; S().frame_set(FI); C["liste"] = choix()[PART - 1::SUR]; C["n"] = [0, 0, 0, 0]; C["base"] = prises([FI], 1)[FI]; print("INFO réglages", len(C["liste"]), flush=True); C["fin"] = time.perf_counter() + float(os.environ.get("DUREE", 150 if logiciel() else 70))
def ecarte(a, b): return a.shape != b.shape or (np.abs(a - b).max(2) > 12).sum() > 6
def un():
    """Une poignée de réglages à chaque pas"""
    t = time.perf_counter(); s = S(); vl = W().view_layer; n = C["n"]
    while C["liste"] and time.perf_counter() - t < .5:
        el, p, chemin = C["liste"].pop(0)
        try: x = chose(el, chemin); v = getattr(x, p.identifier); v = v[:] if getattr(p, "is_array", False) else v; w = autre(p, v); av = AG.plan(s)
        except Exception: continue
        if w is None or not av: n[3] += 1; continue
        with open(os.path.join(ecran.OUT, "dernier.txt"), "w", encoding="utf-8") as h: h.write(f"{chemin} : {str(v)[:60]} -> {str(w)[:60]}")        # si Blender tombe, voilà le coupable
        try: setattr(chose(el, chemin), p.identifier, w)
        except Exception: n[3] += 1; continue
        try:
            vl.update(); ap = AG.plan(s); n[0] += 1
            if ap and ap[1].get(FI) == av[1].get(FI):
                n[1] += 1; r = prises([FI], 1)
                if r and ecarte(r[FI], C["base"]):
                    setattr(chose(el, chemin), p.identifier, v); vl.update(); AG.plan(s); b = prises([FI], 1)[FI]       # la référence elle-même a pu glisser
                    if not ecarte(r[FI], b): C["base"] = b; continue
                    C["base"] = b; n[2] += 1; ok("l'aperçu le voit : " + chemin, False, (v if not hasattr(v, "__len__") else str(v[:4]), str(w)[:40], int((np.abs(r[FI] - C["base"]).max(2) > 12).sum()) if r[FI].shape == C["base"].shape else "taille"))
        finally:
            try: setattr(chose(el, chemin), p.identifier, v); vl.update()
            except Exception: pass
        if n[0] % 40 == 0:
            b = prises([FI], 1)
            if b and ecarte(b[FI], C["base"]): print("INFO la base a bougé vers", chemin, flush=True); C["base"] = b[FI]
    return ecran.ATTENDS if C["liste"] and time.perf_counter() < C["fin"] else None
def bilan2(): n = C["n"]; ok("assez de réglages essayés", n[0] > 50, n); print("INFO essayés", n[0], "dits sans effet", n[1], "FAUX", n[2], "impossibles", n[3], "reste", len(C["liste"]), flush=True)
lance([monte, *[rien] * 6, monte2, un, bilan2], .12)
