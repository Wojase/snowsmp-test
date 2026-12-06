import sys; sys.path.insert(0, r"C:\Users\wojas\Desktop\repos\snowsmp\models")
from bblib import *
def cube(name, center, size, parent, rot=None, origin=None, **kw):
    d={"name":name,"center":center,"size":size,"parent":parent}
    if rot: d["rotation"]=rot; d["origin"]=origin or center
    d.update(kw); return d
mats=[
 {"match":"_core$","material":"emissive","color":"#8ff0ff"},
 {"match":"ice_crystal","material":"crystal","color":"#8fdcff"},
 {"match":"^horn","material":"bone","color":"#cbc3b0"},
 {"match":"claw","material":"bone","color":"#2c3346"},
 {"match":"tusk|fang|tooth","material":"bone","color":"#f3efe2"},
 {"match":"mouth_cavity","material":"matte","color":"#4a1522"},
 {"match":"skin","material":"skin","color":"#5a6f97"},
 {"match":"fur","material":"fur","color":"#e4edf9","shadow_hue":222}
]
scale_js = """
Cube.all.filter(c=>/^ice_crystal_\\d+$/.test(c.name)).forEach(c=>{ for(let i=0;i<3;i++){const m=(c.from[i]+c.to[i])/2, h=(c.to[i]-c.from[i])/2*1.4; c.from[i]=m-h; c.to[i]=m+h;} });
const cs=Cube.all.find(c=>c.name==='chest_skin'); if(cs) cs.remove();
Texture.all.slice().forEach(t=>t.remove()); Canvas.updateAll(); return 1;"""
cu=[]
for s,sg in (('right',1),('left',-1)):
    cu.append(cube('pec_skin_'+s,[sg*3.4,34.5,-8.2],[6,5,1.0],'chest'))
    cu.append(cube('abs_skin_'+s,[sg*2.2,30,-8.1],[3.6,3,1.0],'chest'))
    for i,(y,ang) in enumerate([(23.5,55),(20,62),(16.8,50)]):
        cu.append(cube('arm_ice_crystal_%d_%s'%(i+1,s),[sg*18.6,y,-2.8+(i-1)*1.6],[1.6,4.2-0.6*i,1.6],'arm_lower_'+s,[0,45,-sg*ang]))
    cu.append(cube('knuckle_ice_crystal_'+s,[sg*14.6,10.5,-7.6],[1.4,2.4,1.4],'hand_'+s,[-50,45,0]))
run([js(scale_js), C('add_cubes',150,cubes=cu),
C('generate_array',150,mode='linear',count=7,element_size=[0.8,2.2,0.8],start=[-8,18.6,-7.9],end=[8,18.6,-7.9],anchor='top',size_decay=[0,0,0],jitter=[0.2,0.4,0.1],depth_stagger=0.1,seed=31,name_prefix='icicle_skirt',parent='hips'),
C('pack_uv',300),C('create_texture',200,name='yeti',fill='#e4edf9'),
C('detail_cubes',300,materials=mats+[{"match":"icicle","material":"crystal","color":"#bfeaff"}],base='#e4edf9',finish='pixel',noise=0.1,ao=0.6,streaks=True),
C('check_model',1500), C('audit_complexity',400,target='hero'),
shot('y4','front_right',500,600), shot('y4b','back_right',500,600)])