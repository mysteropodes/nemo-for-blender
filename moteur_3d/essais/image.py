"""Le même modèle par Blender et par le moteur 3D : l'image, l'écart, le temps. blender --python image.py -- sortie"""
import sys,os,time,traceback,importlib,math,ctypes as C,bpy
import numpy as np
from mathutils import Matrix,Vector
ICI=os.path.dirname(__file__); SORTIE=sys.argv[-1]; os.makedirs(SORTIE,exist_ok=True)
K=next(k for k in bpy.context.preferences.addons.keys() if k.endswith("nemo_kit")); kit=lambda n: importlib.import_module(K+"."+n)
D=bpy.data; L,H=1920,1080
def dit(*a): print("ESSAI",*a,flush=True)
class Trois:
    def __init__(s,l,h):
        s.d=C.CDLL(ICI+"/../target/release/libnemo_3d.so"); s.d.nm3_ouvre.restype=C.c_void_p; s.m=C.c_void_p(s.d.nm3_ouvre(l,h)); s.l,s.h=l,h; s.images={None:0}; s.mats={}; s.n=0
    def num(s): s.n+=1; return s.n
    def image(s,i,vraie):
        if (i,vraie) in s.images: return s.images[i,vraie]
        p=np.empty(i.size[0]*i.size[1]*4,np.float32); i.pixels.foreach_get(p); p=(p.reshape(i.size[1],i.size[0],4)[::-1]*255+.5).astype(np.uint8).copy(); n=s.num()
        s.d.nm3_image(s.m,n,i.size[0],i.size[1],p.ctypes.data_as(C.c_void_p),int(vraie)); s.images[i,vraie]=n; return n
    def matiere(s,m):
        if m in s.mats: return s.mats[m]
        b=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); I=b.inputs; im=[0]*4; relief=1
        def d(nom):
            q=I[nom]; x=q.links[0].from_node if q.is_linked else None
            while x and x.type!="TEX_IMAGE":
                x=next((l.from_node for i in x.inputs for l in i.links if l.from_node.type in {"TEX_IMAGE","SEPARATE_COLOR","NORMAL_MAP","MIX","MATH"}),None)
            return x and x.image
        c,r,nor,e=d("Base Color"),d("Roughness"),d("Normal"),d("Emission Color")
        if c: im[0]=s.image(c,True)
        if r: im[1]=s.image(r,False)
        if nor: im[2]=s.image(nor,False)
        if e: im[3]=s.image(e,True)
        f=I["Emission Strength"].default_value; v=(*((1,1,1,1) if c else I["Base Color"].default_value),*[x*f for x in ((1,1,1) if e else I["Emission Color"].default_value[:3])],0,1 if r else I["Roughness"].default_value,1 if d("Metallic") else I["Metallic"].default_value,relief)
        n=s.num(); s.d.nm3_matiere(s.m,n,(C.c_float*11)(*v),(C.c_uint32*4)(*im)); s.mats[m]=n; return n
    def ciel(s,i):
        p=np.empty(i.size[0]*i.size[1]*4,np.float32); i.pixels.foreach_get(p); p=p.reshape(i.size[1],i.size[0],4)[::-1].copy(); s.d.nm3_ciel(s.m,i.size[0],i.size[1],p.ctypes.data_as(C.c_void_p)); z=(C.c_float*8)(); s.d.nm3_soleil(s.m,z); s.soleil=list(z); dit('soleil',[round(x,3) for x in z])
    def maille(s,me,poids=None):
        """→ [(forme, rang de matière)]"""
        me.calc_loop_triangles(); nt=len(me.loop_triangles); nl=len(me.loops)
        q=lambda c,a,n,t: (lambda x:(c.foreach_get(a,x),x)[1])(np.empty(n,t))
        T=q(me.loop_triangles,"loops",nt*3,np.int32); M=q(me.loop_triangles,"material_index",nt,np.int32); V=q(me.loops,"vertex_index",nl,np.int32)
        P=np.zeros((nl,10),np.float32); P[:,:3]=q(me.vertices,"co",len(me.vertices)*3,np.float32).reshape(-1,3)[V]; P[:,3:6]=q(me.corner_normals,"vector",nl*3,np.float32).reshape(-1,3)
        if me.uv_layers.active: P[:,6:8]=q(me.uv_layers.active.uv,"vector",nl*2,np.float32).reshape(-1,2); P[:,7]=1-P[:,7]
        B=P.view(np.uint8).reshape(nl,40)
        if poids is None: B[:,36]=255
        else: B[:,32:36],B[:,36:]=poids[0][V],poids[1][V]
        # les coins pareils ne font qu'un point
        cle=np.zeros(nl,np.uint64)
        for k in range(10): cle=(cle^P.view(np.uint32)[:,k].astype(np.uint64))*np.uint64(0x9E3779B97F4A7C15); cle^=cle>>np.uint64(29)
        _u,un,inv=np.unique(cle,return_index=True,return_inverse=True); P=P[un]; out=[]; T=inv[T].reshape(-1,3).astype(np.uint32)
        for k in np.unique(M):
            f=T[M==k].ravel().copy(); g=np.unique(f); r=np.zeros(len(P),np.uint32); r[g]=np.arange(len(g)); f=r[f]; p=P[g].copy(); n=s.num()
            s.d.nm3_maille(s.m,n,len(p),p.ctypes.data_as(C.c_void_p),f.size,f.ctypes.data_as(C.c_void_p)); out.append((n,int(k)))
        return out
    def dessine(s,proj,vue,oeil,persp,fond,objets,os=None,force=1.0,centre=None,rayon=1):
        v=np.zeros(76,np.float32); v[:16]=np.array(proj@vue,np.float32).T.ravel()
        v[16:20]=(*oeil,1) if persp else (*oeil,0); v[20:32]=(1,0,0,0, 0,0,1,0, 0,-1,0,0); v[72]=force
        x,y,z,large,*coul=s.soleil[:7]
        if sum(coul)>1e-4:
            d=Vector((x,z,-y)); R=d.to_track_quat("Z","Y").to_matrix().to_4x4(); R.translation=centre+d*rayon*2; O=Matrix.Diagonal((1/rayon,1/rayon,-1/(2*rayon),1)); O[2][3]=-1; O=O@R.inverted()
            # profondeur : de -1 (près) à 1 (loin)
            v[48:52]=(*d,rayon/512); v[52:56]=(*[c*force for c in coul],1/2048); v[56:72]=np.array(O,np.float32).T.ravel(); v[73]=1; v[74]=.0046
        o=np.zeros((len(objets),32),np.float32); q=np.zeros((len(objets),2),np.uint32)
        for i,(f,m,M,b) in enumerate(objets):
            o[i,:16]=np.array(M,np.float32).T.ravel(); N=np.array(M.to_3x3().inverted().transposed(),np.float32); o[i,16:28]=np.pad(N.T,((0,0),(0,1))).ravel(); q[i]=f,m
            if b is not None: o[i,28:].view(np.uint32)[:2]=b,1
        t=np.empty(s.l*s.h*4,np.uint8); n=0 if os is None else len(os)
        r=s.d.nm3_dessine(s.m,v.ctypes.data_as(C.c_void_p),(C.c_float*4)(*fond),len(objets),o.ctypes.data_as(C.c_void_p),q.ctypes.data_as(C.c_void_p),n,os.ctypes.data_as(C.c_void_p) if n else None,t.ctypes.data_as(C.c_void_p),C.c_uint64(t.size))
        assert r==0; return t.reshape(s.h,s.l,4)
def png(a,nom):
    i=D.images.new("x",a.shape[1],a.shape[0]); i.colorspace_settings.name="sRGB"; b=a.astype(np.float32)/255; b[...,3]=1; i.pixels.foreach_set(b[::-1].ravel()); i.filepath_raw=SORTIE+"/"+nom; i.file_format="PNG"; i.save(); D.images.remove(i)
def med(L): return round(1000*float(np.median(L)),1)
def motif(nom,f,couleur):
    n=1024; y,x=np.mgrid[0:n,0:n]/n; i=D.images.new(nom,n,n,is_data=not couleur); a=np.ones((n,n,4),np.float32); a[...,:3]=f(x,y); i.pixels.foreach_set(a.ravel()); i.pack(); return i
def boules(t):
    me=D.meshes.new("Boule"); import bmesh; b=bmesh.new(); b.loops.layers.uv.new('UVMap'); bmesh.ops.create_uvsphere(b,u_segments=128,v_segments=64,radius=1,calc_uvs=True); b.to_mesh(me); b.free(); me.shade_smooth(); out=[]
    R=[(c,r,m) for m in (0,1) for c,r in (((.8,.1,.05),.05),((.1,.3,.8),.35),((.85,.7,.3),.7))]
    for i,(c,r,m) in enumerate(R):
        mt=D.materials.new("M%d"%i); mt.use_nodes=True; n=mt.node_tree.nodes["Principled BSDF"]; n.inputs["Base Color"].default_value=(*c,1); n.inputs["Roughness"].default_value=r; n.inputs["Metallic"].default_value=m
        if i in (1,4):
            T=mt.node_tree; x=T.nodes.new("ShaderNodeTexImage"); x.image=D.images.get("Damier") or motif("Damier",lambda x,y: np.where(((x*16).astype(int)+(y*8).astype(int))[...,None]%2,(.9,.85,.8),(.1,.25,.45)),True); T.links.new(x.outputs[0],n.inputs["Base Color"])
            z=T.nodes.new("ShaderNodeTexImage"); z.image=D.images.get("Creux") or motif("Creux",lambda x,y: np.stack([.5+.25*np.sin(x*200),.5+.25*np.sin(y*100),np.full(x.shape,.93)],-1),False); nm=T.nodes.new("ShaderNodeNormalMap"); T.links.new(z.outputs[0],nm.inputs["Color"]); T.links.new(nm.outputs[0],n.inputs["Normal"])
        o=D.objects.new("B%d"%i,me.copy()); o.data.materials.append(mt); o.location=((i%3)*2.3,0,(1-i//3)*2.3); t.collection.objects.link(o); out.append(o)
    return out
def va():
    AI,AC,AG,M3=kit("apercu_image"),kit("apercu_cadre"),kit("apercu_garde"),kit("modele3d"); W=bpy.context.window_manager.windows[0]; AG.reglages().apercu=False
    bpy.ops.nemo_kit.start()
    for _ in range(10): yield .1
    c=D.scenes.new("Essai"); kit("comp").setup(c,L,H,25,4,(.02,.025,.03),"3D"); W.scene=c
    for _ in range(4): yield .1
    a,_=M3.ajoute(bpy.context,kit("parcours").__file__.replace("parcours.py","fusee.glb")); kit("ambiance").prete(bpy.context,"interior")
    vrai=M3.lis
    def lis(ch,scene):
        t=D.scenes.new("t"); R=boules(t); t.view_layers[0].update(); k=M3._range("Boules",R); kit("comp").drop_scene(t); return k,25
    M3.lis=lis; b,_=M3.ajoute(bpy.context,"b.glb"); M3.lis=vrai
    w=kit("comp").size_units(c)[0]; a.location.x-=w*.28; b.location.x+=w*.18; c.view_settings.view_transform="Standard"
    for _ in range(8): yield .2
    c.frame_set(5); at=AI.place(c); at[0].view_layer.update(); dg=at[0].view_layer.depsgraph; q=AC.mesure(c,at); cam=c.camera.evaluated_get(dg); vue=cam.matrix_world.normalized().inverted(); proj=AC.projection(c,dg,*q[:2])
    dit("taille",q[2],"éch",c.eevee.taa_samples,"raytracing",c.eevee.use_raytracing,"ombres",c.eevee.use_shadows,"caméra",cam.data.type)
    E=[]
    for k in range(4): t=time.perf_counter(); o=AI._une(c,at,16,(L,H),vue,proj,False); x=np.array(o.texture_color.read().to_list() if k==3 else 0); o.texture_color.read(); E.append(time.perf_counter()-t)
    png(x.reshape(H,L,4)[::-1],"blender.png"); 
    T=Trois(L,H); T.ciel(kit("ambiance").du(c)["ak_ambiance_image"]); objets=[]
    for l in (a,b):
        e=l.evaluated_get(dg); me=e.data
        for f,k in T.maille(me): objets.append((f,T.matiere(e.material_slots[k].material.original),e.matrix_world.copy(),None))
    pts=np.array([l.matrix_world@Vector(p) for l in (a,b) for p in l.evaluated_get(dg).bound_box]); centre=(pts.max(0)+pts.min(0))/2; rayon=float(np.linalg.norm(pts-centre,axis=1).max()); dit('monde',c.world.sun_threshold,c.world.use_sun_shadow,c.world.sun_angle)
    oeil=cam.matrix_world.translation if cam.data.type=="PERSP" else cam.matrix_world.to_3x3().col[2]
    fond=[*(n.inputs[0].default_value for n in c.world.node_tree.nodes if n.type=="BACKGROUND" and not n.name.startswith("AK_amb"))][0]
    R=[]
    for k in range(6): t=time.perf_counter(); y=T.dessine(proj,vue,oeil,cam.data.type=="PERSP",(*fond[:3],1),objets,centre=Vector(centre),rayon=rayon); R.append(time.perf_counter()-t)
    png(y,"moteur.png"); d=np.abs(x.reshape(H,L,4)[::-1][...,:3].astype(int)-y[...,:3].astype(int)).max(-1); png(np.repeat(np.clip(d*4,0,255)[...,None],4,-1).astype(np.uint8),"ecart_x4.png")
    dit("blender 16 éch.",med(E),"ms · moteur",med(R[1:]),"ms · écart moyen",round(d.mean(),2),"· points à plus de 8 :",round((d>8).mean()*100,2),"% · plus de 32 :",round((d>32).mean()*100,2),"%")
    yield .1
def tourne(g):
    def f():
        try: return next(g)
        except StopIteration: pass
        except Exception: traceback.print_exc()
        sys.stdout.flush(); os._exit(0)
    return f
bpy.app.timers.register(tourne(va()),first_interval=3)
