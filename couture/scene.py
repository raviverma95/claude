"""Builds the studio and renders frames with Cycles.
usage: python scene.py OUTDIR WIDTH SAMPLES frame|a-b[:step] ..."""
import bpy,sys,os,math,time
import numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import motion as M
HERE=os.path.dirname(os.path.abspath(__file__)); H=M.H
VERT=bool(os.environ.get('VERT')); BRAND=os.environ.get('BRAND',''); WOW=BRAND=='wowffer'   # 9:16 reel framing / BuyTech dressing
rng=np.random.default_rng(12)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; col=sc.collection
# ---------------------------------------------------------------- materials
def mat(name,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m,b
def emis(name,color,strength):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    e=nt.nodes.new('ShaderNodeEmission'); o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0],o.inputs[0])
    e.inputs[0].default_value=(*color,1); e.inputs[1].default_value=strength; return m,e
needle,nb=mat('needle',Roughness=.36,Specular_IOR_Level=.55); nt=needle.node_tree
oi=nt.nodes.new('ShaderNodeObjectInfo'); at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='tone'
ad=nt.nodes.new('ShaderNodeMath'); ad.operation='MULTIPLY_ADD'; ad.inputs[1].default_value=.10
ra=nt.nodes.new('ShaderNodeValToRGB'); e=ra.color_ramp.elements
e[0].color=(.004,.030,.010,1); e[1].color=(.050,.190,.042,1); e.new(.5).color=(.012,.085,.022,1)
sb=nt.nodes.new('ShaderNodeMath'); sb.operation='MULTIPLY'; sb.inputs[1].default_value=.90
nt.links.new(oi.outputs['Random'],ad.inputs[0]); nt.links.new(at.outputs['Fac'],sb.inputs[0]); nt.links.new(sb.outputs[0],ad.inputs[2])
nt.links.new(ad.outputs[0],ra.inputs[0]); nt.links.new(ra.outputs[0],nb.inputs['Base Color'])
twig,_=mat('twig',Base_Color=(.045,.022,.010,1),Roughness=.8)
core,_=mat('core',Base_Color=(.002,.010,.004,1),Roughness=1.)
chrome,_=mat('chrome',Base_Color=(.93,.94,.96,1),Metallic=1.,Roughness=.025)
satin,_=mat('satin',Base_Color=(.86,.87,.90,1),Metallic=1.,Roughness=.20)
black,_=mat('gloss black',Base_Color=(.003,.003,.004,1),Roughness=.05,Specular_IOR_Level=.45)
lens,_=mat('lens',Base_Color=(.002,.002,.003,1),Roughness=.012,Specular_IOR_Level=.35)
studio,_=mat('studio red',Base_Color=(.40,.0025,.007,1),Roughness=.9,Specular_IOR_Level=0.)
# reflections see a neutral gradient studio (black flags, silver bounce cards, a band of red floor) so chrome reads as silver
nt=studio.node_tree; lp=nt.nodes.new('ShaderNodeLightPath'); geo=nt.nodes.new('ShaderNodeNewGeometry'); xy=nt.nodes.new('ShaderNodeSeparateXYZ'); mr=nt.nodes.new('ShaderNodeMapRange'); cr_=nt.nodes.new('ShaderNodeValToRGB')
mr.inputs[1].default_value=0; mr.inputs[2].default_value=7.5; e=cr_.color_ramp.elements; e[0].color=(.30,.004,.008,1); e[1].color=(.80,.82,.86,1)
for q_,c_ in((.06,(.16,.004,.007)),(.13,(.018,.016,.018)),(.30,(.05,.05,.056)),(.46,(.42,.43,.46)),(.70,(.20,.21,.23))): e.new(q_).color=(*c_,1)
ge=nt.nodes.new('ShaderNodeEmission'); mx=nt.nodes.new('ShaderNodeMixShader'); L_=nt.links.new; L_(geo.outputs['Position'],xy.inputs[0]); L_(xy.outputs[2],mr.inputs[0]); L_(mr.outputs[0],cr_.inputs[0]); L_(cr_.outputs[0],ge.inputs[0])
L_(lp.outputs['Is Glossy Ray'],mx.inputs[0]); L_(nt.nodes['Principled BSDF'].outputs[0],mx.inputs[1]); L_(ge.outputs[0],mx.inputs[2]); L_(mx.outputs[0],nt.nodes['Material Output'].inputs[0]); studio.cycles.emission_sampling='NONE'
ribbon,_=mat('ribbon',Base_Color=(.42,.002,.007,1),Roughness=.34,Specular_IOR_Level=.3)
silver,_=mat('gift silver',Base_Color=(.74,.75,.78,1),Metallic=.82,Roughness=.22)
bulbm=bpy.data.materials.new('bulb'); bulbm.use_nodes=True; nt=bulbm.node_tree; nt.nodes.clear()
ob_=nt.nodes.new('ShaderNodeObjectInfo'); em=nt.nodes.new('ShaderNodeEmission'); ou=nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(ob_.outputs['Color'],em.inputs[0]); em.inputs[1].default_value=30; nt.links.new(em.outputs[0],ou.inputs[0]); bulbm.cycles.emission_sampling='NONE'
textm,_=emis('type',(1,1,1),1.55); textm.cycles.emission_sampling='NONE'
# ---------------------------------------------------------------- mesh helpers
def mesh(name,v,f,mats,mi=None,smooth=True,tone=None):
    me=bpy.data.meshes.new(name); me.from_pydata(np.asarray(v).tolist(),[],[list(map(int,q)) for q in f])
    for m in mats: me.materials.append(m)
    if mi is not None: me.polygons.foreach_set('material_index',np.asarray(mi,dtype=np.int32))
    me.polygons.foreach_set('use_smooth',np.full(len(me.polygons),smooth))
    if tone is not None: a=me.attributes.new('tone','FLOAT','POINT'); a.data.foreach_set('value',np.asarray(tone,dtype=np.float32))
    me.update(); return me
def obj(name,me,parent=None):
    o=bpy.data.objects.new(name,me); col.objects.link(o); o.parent=parent; return o
def revolve(prof,n=48):
    v=[];f=[]
    for r,z in prof:
        for i in range(n): a=2*math.pi*i/n; v.append((r*math.cos(a),r*math.sin(a),z))
    for j in range(len(prof)-1):
        for i in range(n): k=(i+1)%n; f.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i))
    return v,f
def join(parts):
    V=[];F=[];I=[]
    for v,f,m in parts:
        b=len(V); V+=[tuple(x) for x in v]; F+=[tuple(b+i for i in q) for q in f]; I+=[m]*len(f)
    return V,F,I
# ---------------------------------------------------------------- fir sprigs: every needle is geometry
def sprig(L,n,seed,nl=.030,fork=True):
    r=np.random.default_rng(seed); V=[];F=[];mi=[];T=[]
    axes=[(np.zeros(3),np.array([1.,0,0]),L,n)]
    if fork:
        for s in(-1,1):
            for q in(.28,.55): 
                d=np.array([.76,s*.62,.10*r.normal()]); axes.append((np.array([L*q,0,0]),d/np.linalg.norm(d),L*(.62-.35*q),int(n*(.55-.3*q))))
    for o,d,l,m in axes:
        sag=lambda t:np.array([0,0,-.10*l*t*t])
        a=np.cross(d,[0,0,1.]); a/=np.linalg.norm(a); c=np.cross(a,d)
        b=len(V); R=.0024
        for t,rr in((0,R),(.5,R*.8),(1,R*.35)):
            for k in range(5): w=2*math.pi*k/5; V.append(o+d*l*t+sag(t)+rr*(a*math.cos(w)+c*math.sin(w))); T.append(.3)
        for j in range(2):
            for k in range(5): F.append((b+j*5+k,b+j*5+(k+1)%5,b+(j+1)*5+(k+1)%5,b+(j+1)*5+k)); mi.append(1)
        for i in range(m):
            t=(i+r.random())/m; ph=i*2.39996+r.normal()*.25
            side=a*math.cos(ph)+c*math.sin(ph)*.80+c*.16
            fwd=lerp(.55,1.5,t**3)+.12*r.normal(); dn=side+d*fwd; dn/=np.linalg.norm(dn)
            ln=nl*(1-.35*t**4)*(1+.14*r.normal()); w=np.cross(dn,d+.01); w/=np.linalg.norm(w); up=np.cross(w,dn)
            p=o+d*l*t+sag(t); cu=-.10*ln; hw=.00088
            b=len(V); tn=np.clip(.35+.5*t+.18*r.normal(),0,1)
            V+=[p-w*hw*.6,p+up*hw*.5,p+w*hw*.6, p+dn*ln*.55-w*hw,p+dn*ln*.55+up*hw*.55,p+dn*ln*.55+w*hw, p+dn*ln+up*cu]
            T+=[tn*.6]*3+[tn]*3+[min(1,tn+.2)]
            F+=[(b,b+1,b+4,b+3),(b+1,b+2,b+5,b+4),(b+3,b+4,b+6),(b+4,b+5,b+6)]; mi+=[0]*4
    return mesh('sprig',V,F,[needle,twig],mi,True,T)
lerp=M.lerp
SP=[sprig(.17,190,i) for i in range(5)]; SPS=[sprig(.115,120,20+i,.026) for i in range(3)]; SPA=[sprig(.125,150,40+i,.027,False) for i in range(4)]
# ---------------------------------------------------------------- tree layout
def rad(z): return .73*np.clip(1-(z-.13)/2.12,0,1)**.92+.035
NL=250; q=(np.arange(NL)+.5)/NL
lz=.25+(2.20-.25)*(1-(1-q)**.60)                # limb height: denser near the wide base
az=np.arange(NL)*2.39996+rng.normal(size=NL)*.12
lr=rad(lz)*(1+rng.normal(size=NL)*.045)-.09; lr=np.clip(lr,.045,None)
rise=lerp(-.10,.75,(lz/H)**2.2)                  # droop low, reach up at the crown
tip=np.stack([lr*np.cos(az),lr*np.sin(az),lr*rise],-1)
def basis(d,roll=0.):
    d=d/np.linalg.norm(d); a=np.cross([0,0,1.],d); n=np.linalg.norm(a); a=np.array([0,1.,0]) if n<1e-4 else a/n; c=np.cross(d,a)
    B=np.stack([d,a,c],-1); cr,sr=math.cos(roll),math.sin(roll); return B@np.array([[1,0,0],[0,cr,-sr],[0,sr,cr]])
items=[]   # limb index, local pos, local rot*scale, mesh
for i in range(NL):
    L=np.linalg.norm(tip[i]); d=tip[i]/L; side=np.array([-math.sin(az[i]),math.cos(az[i]),0])
    items.append((i,tip[i]*.93,basis(d+[0,0,.12],rng.normal()*.5)*(1+.1*rng.normal()),SP[rng.integers(5)]))
    n=int(3+L*20)
    for j in range(n):
        t=lerp(.38,.97,(j+rng.random())/n); s=1 if j%2 else -1
        dd=d*lerp(.75,1.,t)+side*s*lerp(.95,.55,t)+np.array([0,0,rng.normal()*.30+.06])
        items.append((i,tip[i]*t+side*s*.02+np.array([0,0,rng.normal()*.025]),basis(dd,rng.normal()*.6)*(1.0+.12*rng.normal()),(SP if L>.3 else SPS)[rng.integers(5 if L>.3 else 3)]))
for k in range(16):  # leader / crown
    a=k*2.4; s=2.06+.012*k; d=np.array([math.cos(a)*.42,math.sin(a)*.42,1.]); i=len(lz)
    lz=np.append(lz,s); az=np.append(az,a); tip=np.vstack([tip,[.03*math.cos(a),.03*math.sin(a),.06]]); items.append((i,np.zeros(3),basis(d),SPS[k%3]))
GZ=M.S_GLASS*H
keep=[]
for it in items:                                  # part the needles in front of the lenses
    p=it[1]+it[2][:,0]*.12+np.array([0,0,lz[it[0]]]); ok=not(abs(p[0])<.37 and abs(p[2]-GZ)<.125 and p[1]<-.285)
    if ok: keep.append(it)
items=keep
def arrays(me):
    n=len(me.vertices); v=np.empty(n*3,np.float32); me.vertices.foreach_get('co',v); t=np.empty(n,np.float32); me.attributes['tone'].data.foreach_get('value',t)
    li=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',li); st=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('loop_start',st); mi=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('material_index',mi)
    return v.reshape(-1,3),t,li,st,mi
AR={m.name:arrays(m) for m in SP+SPS+SPA}
def bake(name,lst):
    V=[];T=[];L=[];S=[];I=[];nv=nl=0
    for p,B,m in lst:
        v,t,li,st,mi=AR[m.name]; V.append(v@B.T+p); T.append(np.clip(t*.55+rng.random()*.42,0,1)); L.append(li+nv); S.append(st+nl); I.append(mi); nv+=len(v); nl+=len(li)
    me=bpy.data.meshes.new(name); me.vertices.add(nv); me.loops.add(nl); S=np.concatenate(S); me.polygons.add(len(S))
    me.vertices.foreach_set('co',np.concatenate(V).astype(np.float32).ravel()); me.loops.foreach_set('vertex_index',np.concatenate(L)); me.polygons.foreach_set('loop_start',S); me.polygons.foreach_set('material_index',np.concatenate(I))
    me.materials.append(needle); me.materials.append(twig); a=me.attributes.new('tone','FLOAT','POINT'); a.data.foreach_set('value',np.concatenate(T).astype(np.float32)); me.update(calc_edges=True); me.shade_smooth(); return me
O_l=[obj('limb',bake('limb%d'%i,[it[1:] for it in items if it[0]==i])) for i in range(len(lz))]
print('sprigs',len(items),'needles ~',sum(len(i[3].polygons)//4 for i in items))
# arms: long sculptural branches
NA=30; A_t=np.linspace(0.0,.98,NA); A_objs=[];A_meta=[]   # meta: side, station, lateral, vertical, forward, scale, roll
for sd in(1,-1):
    for j,t in enumerate(A_t):
        fan=lerp(1.30,.62,t**.8)
        for k in(-1,1):                                   # flat layered side shoots, like a real fir bough
            A_meta.append((sd,j,k*lerp(1.0,.55,t)*(1+.18*rng.normal()),.10*rng.normal()-.10,lerp(.85,1.25,t),fan*(1+.16*rng.normal()),rng.normal()*.5)); A_objs.append(obj('a',(SP if t<.72 else SPS)[rng.integers(3)]))
        if j%2==0 or t>.9:
            A_meta.append((sd,j,.25*rng.normal(),.45+.15*rng.normal(),1.2,fan*.8,rng.normal())); A_objs.append(obj('a',SPS[rng.integers(3)]))
        if j%3==0:
            A_meta.append((sd,j,.3*rng.normal(),-.55,1.0,fan*.8,rng.normal())); A_objs.append(obj('a',SPS[rng.integers(3)]))
arm_wood=[]
for sd in(1,-1):
    me=mesh('armwood',[(0,0,0)]*(24*7),[(j*7+k,j*7+(k+1)%7,(j+1)*7+(k+1)%7,(j+1)*7+k) for j in range(23) for k in range(7)],[twig]); arm_wood.append((sd,obj('armwood',me)))
# dark core stops you seeing through the tree
cs=np.linspace(.09,.93,26); cn=28
core_v=np.array([[rad(z*H)*.56*math.cos(a),rad(z*H)*.56*math.sin(a)] for z in cs for a in np.linspace(0,2*math.pi,cn,endpoint=False)])
grid=lambda m,n:[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)]
core_o=obj('core',mesh('core',np.zeros((len(core_v),3)),grid(26,cn),[core]))
ts=np.linspace(0,.96,30); trunk_v=np.array([[lerp(.045,.010,z)*math.cos(a),lerp(.045,.010,z)*math.sin(a)] for z in ts for a in np.linspace(0,2*math.pi,14,endpoint=False)])
trunk_o=obj('trunk',mesh('trunk',np.zeros((len(trunk_v),3)),grid(30,14),[twig]))
stand=obj('stand',mesh('stand',*revolve([(0,.0),(.27,.0),(.285,.008),(.285,.022),(.27,.032),(.10,.045),(.066,.07),(.062,.15),(.05,.155),(0,.155)],72),[chrome]))
# ---------------------------------------------------------------- ornaments
def ball(R,matl):
    pr=[(R*math.sin(a),-R*math.cos(a)) for a in np.linspace(0,math.pi*.955,30)]; v,f=revolve(pr,48)
    cv,cf=revolve([(R*.26,R*.93),(R*.26,R*1.16),(R*.20,R*1.20),(0,R*1.20)],24)
    tv=[];tf=[]; n1,n2=18,6
    for i in range(n1):
        for j in range(n2):
            a=2*math.pi*i/n1;b=2*math.pi*j/n2; q=R*.13+R*.028*math.cos(b); tv.append((q*math.cos(a),R*.028*math.sin(b),R*1.31+q*math.sin(a)))
            tf.append((i*n2+j,((i+1)%n1)*n2+j,((i+1)%n1)*n2+(j+1)%n2,i*n2+(j+1)%n2))
    V,F,I=join([(v,f,0),(cv,cf,1),(tv,tf,1)]); V=[(x,y,z-R*1.45) for x,y,z in V]; return mesh('orn',V,F,[matl,satin],I)
ORN=[ball(.050,chrome),ball(.040,chrome),ball(.031,chrome),ball(.043,satin)]; RAD=[.050,.040,.031,.043]
o_l=[];o_k=[];pts=[]
for i in rng.permutation(NL):
    p=tip[i]*1.17+[0,0,lz[i]]
    if lz[i]>2.02 or (abs(p[2]-.05-GZ)<.20 and p[1]<-.08) : continue
    if any(np.linalg.norm(p-q_)<.155 for q_ in pts): continue
    pts.append(p); o_l.append(i); o_k.append(rng.choice(4,p=[.34,.30,.24,.12]) if lz[i]<1.6 else rng.choice([1,2]))
o_l=np.array(o_l); o_k=np.array(o_k); O_o=[obj('o',ORN[k]) for k in o_k]; print('ornaments',len(o_l))
phys=M.Physics(lz/H,tip*1.17,o_l,np.array([RAD[k]*1.9 for k in o_k]))
# ---------------------------------------------------------------- fairy lights
bv,bf=revolve([(0,-.0062),(.004,-.0045),(.0062,0),(.0045,.006),(.002,.0095),(0,.011)],10); BU=mesh('bulb',bv,bf,[bulbm])
NB=430; bi=[];bp=[]
for k in range(NB):
    i=rng.integers(NL); t=rng.uniform(.86,1.20); a=np.array([-math.sin(az[i]),math.cos(az[i]),0])*rng.normal()*.045
    p=tip[i]*t+a+[0,0,rng.normal()*.02]; w=p+[0,0,lz[i]]
    if abs(w[0])<.36 and abs(w[2]-GZ)<.12 and w[1]<-.2: continue
    bi.append(i); bp.append(p)
bi=np.array(bi);bp=np.array(bp); B_o=[obj('b',BU) for _ in bi]; bz=(lz[bi]+bp[:,2])/H; btw=rng.random(len(bi))*6.28
glow=[]                                             # warm spill that lights nearby needles
for k in range(16):
    l=bpy.data.lights.new('w','POINT'); l.color=(1,.70,.40); l.shadow_soft_size=.05; o=obj('w',l); o.visible_camera=False; o.visible_glossy=False
    z=lerp(.28,1.98,k/15); glow.append((o,l,z,k*2.4,rad(z)*.98))
# ---------------------------------------------------------------- sunglasses
def rrect(w,h,n=64,e=3.6,cat=.10):
    P=[]
    for i in range(n):
        a=2*math.pi*i/n; c,s=math.cos(a),math.sin(a); x=np.sign(c)*abs(c)**(2/e)*w; y=np.sign(s)*abs(s)**(2/e)*h
        P.append((x*(1+.07*y/h),y*(1+cat*x/w)))
    return np.array(P)
GW,GH=.158,.108
wrap=lambda x:(x**2)*.42      # gentle face curve, +y is into the tree
def loft(rings,closed=False):
    n=len(rings[0]); v=[p for r in rings for p in r]; m=len(rings); f=[]
    for j in range(m if closed else m-1):
        for i in range(n): k=(i+1)%n; jj=(j+1)%m; f.append((j*n+i,jj*n+i,jj*n+k,j*n+k))
    return v,f
parts=[]
for sd in(-1,1):
    def R3(sc_,y): 
        q_=rrect(GW*sc_[0],GH*sc_[1]); q_[:,0]*=sd; q_=q_ if sd>0 else q_[::-1]; X=q_[:,0]+sd*.176; return [(a,y+wrap(a),b) for a,b in zip(X,q_[:,1])]
    fr=[R3((.86,.82),-.006),R3((.88,.845),-.016),R3((.95,.94),-.021),R3((1.,1.),-.012),R3((1.,1.),.012),R3((.95,.94),.018),R3((.86,.82),.012)]
    v,f=loft(fr,True); parts.append((v,f,0))
    ln=[[(a*0+sd*.176+(a-sd*.176)*k,-.004-.013*(1-k*k)+wrap(sd*.176+(a-sd*.176)*k),c*k) for a,y,c in R3((.875,.84),0)] for k in(1,.85,.7,.5,.3,.12,.01)]
    v,f=loft(ln); parts.append((v,f,1))
    # temple arm, sweeping back into the needles
    tr=[]
    for t in np.linspace(0,1,14):
        h_=lerp(.030,.013,t); w_=lerp(.010,.006,t); x=sd*(.330-.055*t**2); y=wrap(.33)-.004+.36*t; z=.045-.05*t**3
        tr.append([(x+w_*c_*sd,y,z+h_*s_) for c_,s_ in [(math.cos(a),math.sin(a)) for a in np.linspace(0,2*math.pi,12,endpoint=False)]])
    v,f=loft(tr); parts.append((v,f,0)); parts.append(([tr[0][i] for i in range(12)],[tuple(range(12))],0))
br=[]
for x in np.linspace(-.042,.042,9): br.append([(x,-.004+.010*math.cos(a)*1.0,.036+.012*(1-(x/.042)**2)+.015*math.sin(a)) for a in np.linspace(0,2*math.pi,12,endpoint=False)])
v,f=loft(br); parts.append((v,f,0))
V,F,I=join(parts); glasses=obj('glasses',mesh('glasses',V,F,[black,lens],I))
m_=glasses.modifiers.new('s','SUBSURF'); m_.levels=1; m_.render_levels=1
# ---------------------------------------------------------------- star
def star_mesh(R,r,d):
    v=[(0,-d,0),(0,d,0)]; f=[]
    for i in range(10): a=math.pi/2+i*math.pi/5; q_=R if i%2==0 else r; v.append((q_*math.cos(a),0,q_*math.sin(a)))
    for i in range(10): a,b=2+i,2+(i+1)%10; f+=[(0,b,a),(1,a,b)]
    return v,f
sv,sf=star_mesh(.175,.072,.045); cv,cf=revolve([(.012,-.20),(.020,-.10),(.014,-.05)],20); V,F,I=join([(sv,sf,0),(cv,cf,0)])
star=obj('star',mesh('star',V,F,[chrome],I,False)); bm=star.modifiers.new('b','BEVEL'); bm.width=.0035; bm.segments=2
# ---------------------------------------------------------------- gifts
def cube(sx,sy,sz,c=(0,0,0)):
    v=[(c[0]+sx*x/2,c[1]+sy*y/2,c[2]+sz*z) for z in(0,1) for x,y in((-1,-1),(1,-1),(1,1),(-1,1))]; return v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def ribbon_loop(R,w,ang,til):
    v=[];f=[];n=26
    for i in range(n):
        t=i/(n-1); a=t*math.pi*2; x=R*(1-math.cos(a))*.62; z=R*.62*math.sin(a)*(.35+.65*t)+R*.16*math.sin(t*math.pi); ww=w*(.35+.65*math.sin(math.pi*t)**.6)
        for s in(-1,1): p=np.array([x,s*ww/2,z+x*til]); v.append((p[0]*math.cos(ang)-p[1]*math.sin(ang),p[0]*math.sin(ang)+p[1]*math.cos(ang),p[2]))
    for i in range(n-1): f.append((2*i,2*i+1,2*i+3,2*i+2))
    return v,f
gifts=[]
if BRAND:
    silver,_=mat('gift white',Base_Color=(.86,.87,.86,1),Roughness=.32,Coat_Weight=.4,Coat_Roughness=.1); ribbon,_=mat('ribbon green',Base_Color=(.006,.006,.007,1) if WOW else (.002,.215,.055,1),Roughness=.32,Specular_IOR_Level=.35)
    logom,lb=mat('logo',Roughness=.4); nt=logom.node_tree; ti=nt.nodes.new('ShaderNodeTexImage'); ti.image=bpy.data.images.load(HERE+('/wowffer-logo.png' if WOW else '/logo-crop.png')); nt.links.new(ti.outputs[0],lb.inputs['Base Color']); nt.links.new(ti.outputs[1],lb.inputs['Alpha'])
def logo_decal(x,y,sx,sy,sz,rot):
    w_=sx*.80; h_=w_*ti.image.size[1]/ti.image.size[0]; z=(sz-.05)*.5; Y=-sy/2-.0025; me=mesh('logo',[(-w_/2,Y,z-h_/2),(w_/2,Y,z-h_/2),(w_/2,Y,z+h_/2),(-w_/2,Y,z+h_/2)],[(0,1,2,3)],[logom],None,False)
    uv=me.uv_layers.new(); [setattr(uv.data[i],'uv',c_) for i,c_ in enumerate([(0,0),(1,0),(1,1),(0,1)])]; o=obj('logo',me); o.location=(x,y,0); o.rotation_euler[2]=rot; gifts.append(o)
def gift(x,y,sx,sy,sz,rot):
    e=.004; rw=min(sx,sy)*.15; lid=.055
    parts=[(*cube(sx,sy,sz),0),(*cube(sx+.014,sy+.014,lid,(0,0,sz-lid+.006)),0),(*cube(rw,sy+.014+2*e,sz+.006+e),1),(*cube(sx+.014+2*e,rw,sz+.006+e),1)]
    if BRAND and sx>.3: parts.pop(2); logo_decal(x,y,sx,sy,sz,rot)       # keep the front clean for the logo
    g=obj('gift',mesh('gift',*[q_ for q_ in join(parts)[:2]],[silver,ribbon],join(parts)[2],False)); b=g.modifiers.new('b','BEVEL'); b.width=.004; b.segments=3
    g.location=(x,y,0); g.rotation_euler[2]=rot; gifts.append(g)
    P=[(*ribbon_loop(min(sx,sy)*.42,rw*1.1,a+.3,t),0) for a,t in((0,.25),(math.pi,.25),(math.pi/2,.45),(-math.pi/2,.45),(.8,.75),(.8+math.pi,.75))]
    V,F,I=join(P); bw=obj('bow',mesh('bow',V,F,[ribbon],I)); s=bw.modifiers.new('t','SOLIDIFY'); s.thickness=.0018; ss_=bw.modifiers.new('u','SUBSURF'); ss_.render_levels=1
    bw.location=(x,y,sz+.012); bw.rotation_euler[2]=rot; gifts.append(bw)
if VERT:
    gift(.62,-.80,.44,.36,.30,.22); gift(-.62,-.80,.48,.36,.27,-.20); gift(-.88,-.28,.34,.34,.50,.15); gift(.93,-.28,.34,.34,.56,-.12); gift(.05,-1.08,.27,.27,.18,-.4)
else: gift(.80,-.62,.40,.40,.34,.35); gift(-.70,-.66,.46,.36,.25,-.28); gift(-1.05,-.20,.34,.34,.46,.2); gift(.30,-.98,.28,.28,.19,-.5); gift(1.16,-.12,.32,.32,.52,-.15); gift(-.24,-1.03,.24,.24,.15,.6)
# ---------------------------------------------------------------- studio
R0,HT,cr=7.5,7.5,2.6; pr=[(0,0),(1,0),(2,0),(3.2,0),(R0-cr,0)]+[(R0-cr+cr*math.sin(a),cr-cr*math.cos(a)) for a in np.linspace(.08,math.pi/2,22)]+[(R0,HT),(R0,16)]
obj('cyc',mesh('cyc',*revolve(pr,160),[studio]))
WD=bpy.data.worlds.new('w'); sc.world=WD; WD.use_nodes=True; WD.node_tree.nodes['Background'].inputs[0].default_value=(.75,.10,.11,1); WD.node_tree.nodes['Background'].inputs[1].default_value=.22
LG=[]
def area(name,loc,look,sx,sy,power,color=(1,1,1),cam=False):
    l=bpy.data.lights.new(name,'AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=power; l.color=color; o=obj(name,l); o.visible_camera=cam
    o.location=loc; o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); LG.append((l,power)); return o
area('key',(-2.9,-3.6,3.7),(0,0,1.2),1.5,2.4,400,(1,.965,.92))
area('fill',(3.4,-3.4,1.9),(0,0,1.1),.9,2.8,150,(1,.96,.94))
area('rimL',(-3.2,2.3,2.4),(0,0,1.4),.5,3.0,300,(1,.97,.95)); area('rimR',(3.2,2.3,2.4),(0,0,1.4),.5,3.0,300,(1,.97,.95))
area('top',(0,-.4,5.6),(0,0,0),3.0,3.0,260,(1,.95,.93))
for k,a in enumerate((.75,2.35,3.95,5.5)): area('wash%d'%k,(4.6*math.cos(a),4.6*math.sin(a),5.8),(7.3*math.cos(a),7.3*math.sin(a),2.0),3,1.4,85,(1,.8,.8))
fl=bpy.data.lights.new('flash','AREA'); fl.size=.45; flash=obj('flash',fl); flash.visible_camera=False
CAM=os.environ.get('CAM','')                       # extra set-ups: podA / podB product stage, lens = phone mirrored in the sunglasses
if CAM.startswith('pod'):
    pm,_=mat('podium',Base_Color=(.80,.82,.80,1),Roughness=.16,Coat_Weight=.6,Coat_Roughness=.04); pg,_=mat('podium green',Base_Color=(.006,.006,.007,1) if WOW else (.002,.215,.055,1),Roughness=.25)
    for q_,z0,h_,m_ in((.86,0,.12,pm),(.70,.12,.13,pm),(.705,.128,.014,pg)): o=obj('pod',mesh('pod',*revolve([(0,z0),(q_-.008,z0),(q_,z0+.008),(q_,z0+h_-.008),(q_-.008,z0+h_),(0,z0+h_)],128),[m_])); o.location=(0,-2.3,0)
if CAM=='lens-mirror':
    rm=bpy.data.materials.new('mirror'); rm.use_nodes=True; nt=rm.node_tree; nt.nodes.clear(); ti=nt.nodes.new('ShaderNodeTexImage'); ti.image=bpy.data.images.load(HERE+'/products/pro-pair.png'); em=nt.nodes.new('ShaderNodeEmission'); em.inputs[1].default_value=34; tr=nt.nodes.new('ShaderNodeBsdfTransparent'); mx=nt.nodes.new('ShaderNodeMixShader'); ou=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(ti.outputs[0],em.inputs[0]); nt.links.new(ti.outputs[1],mx.inputs[0]); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(em.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],ou.inputs[0]); rm.cycles.emission_sampling='NONE'
    for sx in(-1,1):
        me=mesh('mirror',[(-.5,0,-.6),(.5,0,-.6),(.5,0,.6),(-.5,0,.6)],[(0,1,2,3)],[rm],None,False); uv=me.uv_layers.new(); [setattr(uv.data[i],'uv',c_) for i,c_ in enumerate([(1,0),(0,0),(0,1),(1,1)])]
        o=obj('mirror',me); o.visible_camera=False; o.visible_diffuse=False; o.visible_shadow=False; o.location=(.15+sx*.70,-2.05,1.545); o.scale=(.80,1,.32)
# ---------------------------------------------------------------- camera + giant type behind the tree
cd=bpy.data.cameras.new('cam'); cam=obj('cam',cd); sc.camera=cam; cd.sensor_width=36; cd.dof.use_dof=True; cd.dof.aperture_blades=9; cd.clip_start=.02
font=bpy.data.fonts.load(HERE+'/fonts/'+('Montserrat-900.ttf' if BRAND else 'InterTight-900.ttf'))
def word(txt,track=.93):
    c=bpy.data.curves.new(txt,'FONT'); c.body=txt; c.font=font; c.size=1; c.space_character=track; c.align_x='LEFT'; o=obj(txt,c); o.data.materials.append(textm); bpy.context.view_layer.update()
    xs=[Vector(p).x for p in o.bound_box]; ys=[Vector(p).y for p in o.bound_box]; o['c']=((min(xs)+max(xs))/2,(min(ys)+max(ys))/2); o['w']=max(xs)-min(xs)
    for a in('visible_shadow','visible_diffuse','visible_glossy','visible_transmission'): setattr(o,a,False)
    return o
T_icon,T_glow,T_chr=word('ICON.'),word('GLOW.'),word('GREAT' if BRAND else 'CHRISTMAS')
def place_text(o,camM,lens,D,nx,ny,frac):
    W=36/lens*D*(9/16 if VERT else 1); s=W*frac/o['w']; c=o['c']
    o.matrix_world=camM@Matrix.Translation((nx*W/2-c[0]*s,ny*W*(8/9 if VERT else 9/32)-c[1]*s,-D))@Matrix.Scale(s,4)
def camM(c,t,roll):
    f=Vector(t)-Vector(c); return Matrix.Translation(Vector(c))@f.to_track_quat('-Z','Y').to_matrix().to_4x4()@Matrix.Rotation(roll,4,'Z')
def reel_cam(n,u,c,t,l,r):
    if CAM=='podA': return np.array([.35,-5.5,.95]),np.array([.12,-2.3,.84]),50,0
    if CAM=='podB': return np.array([-.75,-5.4,.62]),np.array([-.06,-2.3,.86]),50,0
    if CAM=='lens': return np.array([.03,-2.1,1.56]),np.array([.03,-.35,1.585]),43,0
    if n=='hero': return np.array([0,-5.1,1.25]),np.array([0,0,1.37]),38,0
    f=dict(icon=1.,adjust=.55,runway=1.22,macro=.62,spin=1.22,glow=1.28,dance=1.28,star=1.,lean=.76,couture=1.36,paparazzi=[1.05,.8,1.12][int(np.clip(u/.2,0,2))])[n]
    return c,t,l*f,r
# ---------------------------------------------------------------- per-(sub)frame update
def setM(o,B,p): o.matrix_world=Matrix(((B[0,0],B[0,1],B[0,2],p[0]),(B[1,0],B[1,1],B[1,2],p[1]),(B[2,0],B[2,1],B[2,2],p[2]),(0,0,0,1)))
def rotv(ax,an):
    c,s=np.cos(an)[:,None,None],np.sin(an)[:,None,None]; K=np.zeros((len(ax),3,3)); K[:,0,1],K[:,0,2],K[:,1,0],K[:,1,2],K[:,2,0],K[:,2,1]=-ax[:,2],ax[:,1],ax[:,2],-ax[:,0],-ax[:,1],ax[:,0]
    return np.eye(3)*c+K*s+(1-c)*ax[:,:,None]*ax[:,None,:]
tanv=np.stack([np.sin(az),-np.cos(az),0*az],-1); zup=np.tile([0,0,1.],(len(az),1))
def setverts(o,v): o.data.vertices.foreach_set('co',np.asarray(v,dtype=np.float32).ravel()); o.data.update()
CUR={'f':0}
def update(t):
    n,a,l=M.shot_of(CUR['f']); u=(t-a)/M.FPS; dur=l/M.FPS; p=M.pose(n,u); p['light']*=0 if os.environ.get('LIGHTS_OFF') else 1; q,pend=phys.at(n,dur,u)
    C,R=M.spine(p,lz/H); Rl=R@rotv(zup,q[1])@rotv(tanv,q[0])
    for o,b,x in zip(O_l,Rl,C): setM(o,b,x)
    an=C[o_l]+np.einsum('nij,nj->ni',Rl[o_l],tip[o_l]*1.17)
    for o,x,s in zip(O_o,an,pend):
        th=math.hypot(*s); ax=np.array([-s[1],s[0],0])/th if th>1e-6 else np.array([1.,0,0]); setM(o,rotv(-ax[None],np.array([th]))[0],x-[0,0,.012])
    bp_=C[bi]+np.einsum('nij,nj->ni',Rl[bi],bp); lv=p['light']
    on=np.clip((lv*1.22-bz)/.10,0,1); fr=np.exp(-((lv*1.22-bz-.05)/.07)**2)*(0<lv<1); tw=.82+.18*np.sin(t*.9+btw); br_=on*tw+fr*1.6
    for o,b,x,g in zip(B_o,Rl[bi],bp_,br_): setM(o,b,x); o.color=(.0001+1.*g,.0001+.70*g,.0001+.40*g,1)
    for o,li,z,aa,r in glow:
        C1,R1=M.spine(p,np.array([z/H])); o.location=C1[0]+R1[0]@np.array([r*math.cos(aa),r*math.sin(aa),0]); li.energy=float(np.clip((lv*1.22-z/H)/.12,0,1))*6.0
    # posable branches
    cur={}
    for sd,o in arm_wood:
        tt=np.linspace(0,.97,24); P,T=M.arm_curve(p,sd,tt); v=[]
        for x,tg,k in zip(P,T,tt): Bb=basis(tg); v+= [x+lerp(.013,.004,k)*(Bb[:,1]*math.cos(w)+Bb[:,2]*math.sin(w)) for w in np.linspace(0,2*math.pi,7,endpoint=False)]
        setverts(o,v); cur[sd]=M.arm_curve(p,sd,A_t)
    for o,(sd,j,la,ve,fo,sz,ro) in zip(A_objs,A_meta):
        P,T=cur[sd]; Bb=basis(T[j]); fy=R[60][:,1]                    # fan opens in the plane facing the camera
        a1=np.cross(T[j],fy); a1/=np.linalg.norm(a1)+1e-6; a2=np.cross(a1,T[j]); a2=a2*np.sign(-a2@fy+1e-9)
        setM(o,basis(T[j]*fo+a1*la+a2*(ve+.12),ro)*sz,P[j])
    for o,s,v2 in((core_o,np.repeat(cs,cn),core_v),(trunk_o,np.repeat(ts,14),trunk_v)):
        C1,R1=M.spine(p,s); setverts(o,C1+np.einsum('nij,nj->ni',R1[:,:,:2],v2))
    stand.location=(p['dx'],p['dy'],max(0,p['dz'])); 
    C1,R1=M.spine(p,np.array([M.S_GLASS])); G=Matrix(R1[0].tolist()).to_4x4(); G.translation=Vector(C1[0]+R1[0]@np.array([0,-.338,p['gz']]))
    glasses.matrix_world=G@Matrix.Rotation(p['gr'],4,'Y')@Matrix.Rotation(p['gp'],4,'X')
    star.hide_render=p['star'] is None
    if p['star'] is not None:
        C1,R1=M.spine(p,np.array([1.])); up=(1-p['star'])*.62; G=Matrix(R1[0].tolist()).to_4x4(); G.translation=Vector(C1[0]+R1[0]@np.array([0,0,.115+up]))
        star.matrix_world=G@Matrix.Rotation((1-p['star'])*5.5,4,'Z')
    for g in gifts: g.hide_render=not p['gifts']
    p['key']*=float(os.environ.get('KEY',1))
    for li,pw in LG: li.energy=pw*(p['key'] if 'wash' not in li.name else .35+.65*p['key'])
    WD.node_tree.nodes['Background'].inputs[1].default_value=.22*p['key']
    c,tg,ln,roll,fs,foc=M.camera(n,u,dur)
    if VERT: c,tg,ln,roll=reel_cam(n,u,c,tg,ln,roll)
    if n=='macro':
        k=HERO_O[0 if u<.3 else 1]; now=np.array(O_o[k].matrix_world.translation)-[0,0,.05]; off=c-tg; tg=tg-M.MACRO[0 if u<.3 else 1]+macro_anchor(k,.15 if u<.3 else .45); c=tg+off
    cM=camM(c,tg,roll); cam.matrix_world=cM; cd.lens=float(ln); cd.dof.aperture_fstop=fs
    fwd=np.array(cM.to_3x3().col[2])*-1; gl=np.array(glasses.matrix_world.translation)
    cd.dof.focus_distance=float(max(.2,((gl-c)@fwd) if foc is None else (now-c)@fwd-.035)); 
    if n=='star': cd.dof.focus_distance=float((np.array(star.matrix_world.translation)-c)@fwd)
    fl.energy=250*p['flash']; flash.matrix_world=cM@Matrix.Translation((.25,.3,.1))
    if CAM.startswith('pod'): cd.dof.focus_distance=3.0; cd.dof.aperture_fstop=.9
    NT=bool(os.environ.get('NOTEXT')); T_icon.hide_render=NT or n!='icon'; T_glow.hide_render=NT or n!='glow'; T_chr.hide_render=NT or n!='couture'
    if n=='icon':
        c2,t2,l2,r2,_,_=M.camera(n,dur,dur); c2,t2,l2,r2=reel_cam(n,dur,c2,t2,l2,r2) if VERT else (c2,t2,l2,r2); place_text(T_icon,camM(c2,t2,r2),l2,4.4,0,.44 if VERT else .30,.92)
    if n=='glow': place_text(T_glow,cM,ln,6.0,0,.50 if VERT else .42,.92)
    if n=='couture': place_text(T_chr,cM,ln,6.0,0,.52 if VERT else .40,.92)
rest=np.array([tip[i]*1.17+[0,0,lz[i]-.10] for i in o_l]); big=np.array([k==0 for k in o_k])
HERO_O=[int(np.argmin(np.linalg.norm(rest-m,axis=1)+(~big)*9)) for m in M.MACRO]
def macro_anchor(k,u):
    i=o_l[k]; C,Q=M.spine(M.pose('macro',u),lz[i:i+1]/H); return C[0]+Q[0]@(tip[i]*1.17)-[0,0,.012+1.45*RAD[o_k[k]]]
def handler(s,*_): update(s.frame_current+s.frame_subframe)
bpy.app.handlers.frame_change_pre.append(handler)
# ---------------------------------------------------------------- render
out,W,SPP=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); os.makedirs(out,exist_ok=True)
r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.samples=SPP; c.use_adaptive_sampling=True; c.adaptive_threshold=float(os.environ.get('AT',.08)); c.adaptive_min_samples=4; c.denoising_prefilter='FAST'; c.light_sampling_threshold=.03; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'
c.max_bounces=int(os.environ.get('MB',3)); c.diffuse_bounces=int(os.environ.get('DB',1)); c.glossy_bounces=4; c.transmission_bounces=0; c.sample_clamp_indirect=4; c.caustics_reflective=False; c.caustics_refractive=False; c.use_light_tree=True
r.resolution_x=W; r.resolution_y=W*16//9 if VERT else W*9//16; r.resolution_percentage=100; r.fps=M.FPS; r.use_persistent_data=True
r.use_motion_blur=os.environ.get('NOBLUR') is None; r.motion_blur_shutter=.5; r.motion_blur_position='CENTER'
r.image_settings.media_type='IMAGE' if hasattr(r.image_settings,'media_type') else None
r.image_settings.file_format='OPEN_EXR'; r.image_settings.color_mode='RGB'; r.image_settings.color_depth='16'; r.image_settings.exr_codec='ZIP'
sc.view_settings.view_transform='Standard'
fr=[]
for a in sys.argv[4:]:
    a,_,st=a.partition(':')
    if '-' in a: x,y=map(int,a.split('-')); fr+=range(x,y+1,int(st or 1))
    else: fr.append(int(a))
for f in fr:
    fp=f'{out}/{f:04d}.exr'
    if os.path.exists(fp): continue
    t0=time.time(); CUR['f']=f; sc.frame_set(f); r.filepath=f'{out}/_tmp.exr'; bpy.ops.render.render(write_still=True); os.replace(f'{out}/_tmp.exr',fp)
    from bpy_extras.object_utils import world_to_camera_view as wv
    import json; q_=[wv(sc,cam,glasses.matrix_world@v.co) for v in glasses.data.vertices if v.co.y<.06]; json.dump([min(a.x for a in q_),1-max(a.y for a in q_),max(a.x for a in q_),1-min(a.y for a in q_)],open(fp[:-3]+'json','w')); print('FRAME',f,round(time.time()-t0,1),flush=True)
