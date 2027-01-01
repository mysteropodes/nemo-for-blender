"""Un personnage animé de plus en plus lourd : Blender contre le moteur 3D, os envoyés seuls"""
import sys,os
ICI=os.path.dirname(os.path.abspath(__file__))
exec(open(ICI+"/blender.py").read().split("def med(L)")[0].replace('CAS=A[0].split(",")','CAS=A'))
S1=open(ICI+"/image.py").read(); exec(S1[:S1.index("def motif(")].replace("os.path.dirname(__file__)","ICI").replace("os.makedirs(SORTIE,exist_ok=True)","pass"))
def va():
    AI,AC,AG,M3=kit("apercu_image"),kit("apercu_cadre"),kit("apercu_garde"),kit("modele3d"); W=bpy.context.window_manager.windows[0]; AG.reglages().apercu=False
    bpy.ops.nemo_kit.start(); T=None
    for _ in range(10): yield .1
    for n in map(int,A[0].split(",")):
        c=D.scenes.new("P%d"%n); kit("comp").setup(c,L,H,25,4,(.02,.025,.03),"3D"); W.scene=c
        for _ in range(4): yield .1
        modele("perso",n,c,M3); l=M3.modeles(c)[0]; kit("ambiance").prete(bpy.context,"interior"); c.view_settings.view_transform="Standard"
        for _ in range(6): yield .2
        c.frame_set(1); at=AI.place(c); at[0].view_layer.update(); dg=at[0].view_layer.depsgraph; q=AC.mesure(c,at); cam=c.camera.evaluated_get(dg); vue=cam.matrix_world.normalized().inverted(); proj=AC.projection(c,dg,*q[:2])
        def b(f,k):
            t=time.perf_counter(); c.frame_set(f); at[0].view_layer.update(); u=time.perf_counter(); o=AI._une(c,at,k,(L,H),vue,proj,False); o.texture_color.read(); return u-t,time.perf_counter()-u,o
        b(1,1); R16=[b(f,16)[:2] for f in range(2,6)]; R1=[b(f,1)[:2] for f in range(6,10)]; x=np.array(b(40,16)[2].texture_color.read().to_list(),np.uint8).reshape(H,L,4)[::-1]
        # le moteur : la forme une fois, puis les os
        coll=l[kit("decor_marques").MODELE]; o=next(z for z in coll.objects if z.type=="MESH"); s=next(z for z in coll.objects if z.type=="ARMATURE"); t=time.perf_counter()
        if T is None: T=Trois(L,H); T.ciel(kit("ambiance").du(c)["ak_ambiance_image"])
        V=len(o.data.vertices); qui=np.zeros((V,4),np.uint8); po=np.zeros((V,4),np.float32); nb=np.zeros(V,int)
        for v in o.data.vertices:
            for g in v.groups:
                if nb[v.index]<4: qui[v.index,nb[v.index]]=g.group; po[v.index,nb[v.index]]=g.weight; nb[v.index]+=1
        po/=np.maximum(po.sum(1,keepdims=True),1e-6); pq=(po*255).round().astype(np.uint8); pq[:,0]+=255-pq.sum(1,dtype=int).astype(np.uint8)
        F=T.maille(o.data,(qui,pq)); lu=time.perf_counter()-t; m=T.matiere(l.material_slots[0].material)
        P=M3.noeuds(l).nodes["Place"]; G=Matrix.LocRotScale(Vector(P.inputs["Translation"].default_value),P.inputs["Rotation"].default_value.to_quaternion(),Vector(P.inputs["Scale"].default_value))
        N=[g.name for g in o.vertex_groups]; seule=D.scenes.new("os"); seule.collection.objects.link(s); dg2=seule.view_layers[0].depsgraph
        oeil=cam.matrix_world.translation
        def r(f):
            t=time.perf_counter(); seule.frame_set(f); e=s.evaluated_get(seule.view_layers[0].depsgraph); M=np.array([(e.matrix_world@e.pose.bones[k].matrix@s.data.bones[k].matrix_local.inverted()) for k in N],np.float32).transpose(0,2,1).copy(); u=time.perf_counter()
            W=l.matrix_world@G; return u-t,(lambda y:(time.perf_counter()-u,y))(T.dessine(proj,vue,oeil,True,(.02,.025,.03,1),[(k,m,W,0) for k,_ in F],M,centre=W@Vector((0,0,0)),rayon=1.5*W.to_scale()[0]))
        # même place du calque que Blender à l'image 40
        c.frame_set(40); r(1); Q=[(a,z[0]) for a,z in (r(f) for f in range(2,10))]; y=r(40)[1][1]; d=np.abs(x[...,:3].astype(int)-y[...,:3].astype(int)).max(-1)
        if n==int(A[0].split(",")[0]): png(x,"perso_blender.png"); png(y,"perso_moteur.png")
        f=lambda R: "%s + %s"%(med([a for a,_ in R]),med([a for _,a in R]))
        dit(n*1000,"triangles | Blender 16 éch. : avancer + dessin",f(R16),"| 1 éch.",f(R1),"| moteur : os + dessin",f(Q),"| lecture une fois",round(lu,1),"s | écart moyen",round(d.mean(),2),"plus de 32 :",round((d>32).mean()*100,2),"%")
        W.scene=D.scenes[0]; yield .1
def tourne(g):
    def f():
        try: return next(g)
        except StopIteration: pass
        except Exception: traceback.print_exc()
        sys.stdout.flush(); os._exit(0)
    return f
bpy.app.timers.register(tourne(va()),first_interval=3)
