"""Où passe le temps quand la 3D devient lourde. blender fichier-vide.blend --python blender.py -- cas,cas…   cas : fixe:100 · perso:100 · decor:100 · objets:1000 (milliers de triangles, sauf « objets »)"""
import sys,os,time,traceback,importlib,math,bpy,mathutils
import numpy as np
A=sys.argv[sys.argv.index("--")+1:]; CAS=A[0].split(","); N=int(os.environ.get("N","8")); GRAND=os.environ.get("GRAND","1")=="1"
K=next(k for k in bpy.context.preferences.addons.keys() if k.endswith("nemo_kit")); kit=lambda n: importlib.import_module(K+"."+n)
D=bpy.data
def dit(*a): print("LOURD",*a,flush=True)
def grille(nom,tris,cx=0,r=1.0,mat=None):
    """Une boule bosselée d'environ tris triangles"""
    n=max(4,int(math.sqrt(tris/4))); m=n*2
    u,v=np.meshgrid(np.linspace(0,2*math.pi,m),np.linspace(.01,math.pi-.01,n+1)); R=r*(1+.05*np.sin(8*u)*np.sin(7*v))
    P=np.stack([cx+R*np.sin(v)*np.cos(u),R*np.sin(v)*np.sin(u),R*np.cos(v)],-1).reshape(-1,3).astype(np.float32)
    i=(np.arange(n)[:,None]*m+np.arange(m-1)).ravel(); F=np.stack([i,i+m,i+m+1,i+1],1).astype(np.int32)
    me=D.meshes.new(nom); me.vertices.add(len(P)); me.vertices.foreach_set("co",P.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index",F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start",np.arange(len(F),dtype=np.int32)*4); me.update(calc_edges=True); me.shade_smooth()
    me.materials.append(mat or matiere(nom)); return D.objects.new(nom,me)
def matiere(nom):
    m=D.materials.new(nom); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=(*np.random.rand(3),1); b.inputs["Roughness"].default_value=.3; return m
def bouge(o,p,a,b,ou=0):
    for f,x in ((1,a),(60,b)):
        v=list(getattr(o,p)); v[ou]=x; setattr(o,p,v); o.keyframe_insert(p,index=ou,frame=f)
def perso(tris,coll,t):
    o=grille("Perso",tris); coll.objects.link(o); d=D.armatures.new("Os"); s=D.objects.new("Os",d); coll.objects.link(s)
    with bpy.context.temp_override(scene=t,view_layer=t.view_layers[0],active_object=s,object=s,selected_objects=[s]):
        t.view_layers[0].objects.active=s; bpy.ops.object.mode_set(mode="EDIT")
        av=None
        for i in range(20):
            b=d.edit_bones.new("os%d"%i); b.head=(0,0,-1+i*.1); b.tail=(0,0,-.9+i*.1); b.parent=av; av=b
        bpy.ops.object.mode_set(mode="OBJECT")
    z=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",z); q=np.clip(((z[2::3]+1)*10).astype(int),0,19)
    for i in range(20):
        g=o.vertex_groups.new(name="os%d"%i); g.add(np.flatnonzero(np.abs(q-i)<=1).tolist(),.5,"REPLACE")
    o.modifiers.new("Os","ARMATURE").object=s; o.parent=s
    for b in s.pose.bones:
        b.rotation_mode="XYZ"
        for f,x in ((1,-.05),(60,.05)): b.rotation_euler=(x,0,0); b.keyframe_insert("rotation_euler",frame=f)
    return [s,o]
def modele(genre,n,c,M3):
    def lis(chemin,scene):
        t=D.scenes.new("NK essai"); w=bpy.context.window; av=w.scene; w.scene=t
        if genre=="perso": L=perso(n*1000,t.collection,t)
        else:
            L=[grille("Piece%d"%i,n*1000/20,(i%5)*2.2,1) for i in range(20)]
            for i,o in enumerate(L): o.location.z=(i//5)*2.2; t.collection.objects.link(o)
        t.view_layers[0].update(); k=M3._range("Modele",L); w.scene=av; kit("comp").drop_scene(t); return k,25
    vrai,M3.lis=M3.lis,lis
    try: o,_=M3.ajoute(bpy.context,"x.glb")
    finally: M3.lis=vrai
    bouge(o,"location",-.5,.5); return o
def scene3d(genre,n):
    t=D.scenes.new("Scene3D"); w=bpy.context.window; av=w.scene; w.scene=t
    k=D.objects.new("Cam",D.cameras.new("Cam")); t.collection.objects.link(k); t.camera=k; k.location=(0,-14,0); k.rotation_euler=(math.pi/2,0,0); bouge(k,"location",-1,1)
    l=D.objects.new("Soleil",D.lights.new("Soleil","SUN")); l.data.energy=3; l.rotation_euler=(.6,.3,0); t.collection.objects.link(l)
    if genre=="objets":
        M=[matiere("m%d"%i) for i in range(10)]; c=int(math.sqrt(n))
        for i in range(n): o=grille("o%d"%i,200,0,.1,M[i%10]); o.location=((i%c-c/2)*.25,(i%7)*.3,(i//c-c/2)*.25*.6); t.collection.objects.link(o)
    elif genre=="perso3d": perso(n*1000,t.collection,t)
    else:
        for i in range(20): o=grille("Piece%d"%i,n*1000/20,((i%5)-2)*2.2,1); o.location.z=((i//5)-1.5)*2.2; t.collection.objects.link(o)
    t.view_layers[0].update(); w.scene=av; return t
def med(L): return round(1000*float(np.median(L)),1)
def va():
    import gpu
    AI,AC,AG=kit("apercu_image"),kit("apercu_cadre"),kit("apercu_garde"); W=bpy.context.window_manager.windows[0]; AG.reglages().apercu=False
    bpy.ops.nemo_kit.start()
    for _ in range(15): yield .1
    dit("carte",gpu.platform.renderer_get(),gpu.platform.backend_type_get())
    for cas in CAS:
        genre,n=cas.split(":"); n=int(n); c=W.scene=D.scenes.new(cas); kit("comp").setup(c,1920,1080,25,4,(0.1,.1,.12),"3D"); W.scene=c
        for _ in range(5): yield .1
        t=time.perf_counter()
        if genre in ("fixe","perso"): modele(genre,n,c,kit("modele3d")); kit("ambiance") 
        else: kit("decor").poser(c,scene3d(genre,n))
        dit(cas,"fait en",round(time.perf_counter()-t,1))
        for _ in range(8): yield .2
        at=AI.place(c)
        if at is None: dit("pas de vue"); continue
        def dess(taille,k=1,mode=None,dos=False):
            dg=at[0].view_layer.depsgraph; q=AC.mesure(c,at); cam=c.camera.evaluated_get(dg); sh=at[3].shading; av=sh.type
            if mode: sh.type=mode
            x=time.perf_counter(); to=AI._une(c,at,k,taille,(mathutils.Matrix.Diagonal((-1,1,-1,1)) if dos else mathutils.Matrix())@cam.matrix_world.normalized().inverted(),AC.projection(c,dg,*q[:2]),False); to.texture_color.read(); d=time.perf_counter()-x
            if mode: sh.type=av
            return d
        c.frame_set(1); at[0].view_layer.update(); x=dess((480,270)); dit(cas,"premier dessin",med([x]))
        R={k:[] for k in ("dos","dosbis","avance","petit","bis","solide","grand","grand16")}
        for f in range(2,2+N):
            x=time.perf_counter(); c.frame_set(f); R["avance"].append(time.perf_counter()-x); R["petit"].append(dess((480,270))); R["bis"].append(dess((480,270)))
            if f<5 and GRAND: R["grand"].append(dess((1920,1080))); R["grand16"].append(dess((1920,1080),16)) if f==2 else 0
        for f in range(30,30+N): c.frame_set(f); R["dos"].append(dess((480,270),dos=True)); R["dosbis"].append(dess((481,270),dos=True))
        for f in range(2,2+N if GRAND else 3): c.frame_set(f); R["solide"].append(dess((480,270),1,"SOLID"))
        H=bpy.app.handlers; G={z:list(getattr(H,z)) for z in ("frame_change_pre","frame_change_post","depsgraph_update_pre","depsgraph_update_post")}
        for z in G: getattr(H,z).clear()
        nu=[]
        for f in range(20,20+N): x=time.perf_counter(); c.frame_set(f); nu.append(time.perf_counter()-x)
        for z in G: getattr(H,z).extend(G[z])
        dit(cas,"| avancer",med(R["avance"]),"sans le kit",med(nu),"| dessin 480 après avance",med(R["petit"]),"redessin",med(R["bis"]),"solide",med(R["solide"]),"| de dos (envoi seul)",med(R["dos"]),"de dos sans avancer",med(R["dosbis"]),"| 1080p",med(R["grand"]) if GRAND else "","1080p 16 éch.",med(R["grand16"]) if GRAND else "","| objets",len(c.objects))
        W.scene=D.scenes[0]
        yield .2
def tourne(g):
    def f():
        try: return next(g)
        except StopIteration: pass
        except Exception: traceback.print_exc()
        sys.stdout.flush(); os._exit(0)
    return f
bpy.app.timers.register(tourne(va()),first_interval=3)
