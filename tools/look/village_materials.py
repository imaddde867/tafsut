"""Writes the shared village materials (.tres): python village_materials.py assets/materials/look/village"""
import sys
D=sys.argv[1].rstrip('/')+'/'
T='res://assets/textures/look/'
def mat(name,shader,tex,**kw):
    ext=[('Shader','res://assets/shaders/look/%s.gdshader'%shader)]+[('Texture2D',T+f) for f in tex.values()]
    s='[gd_resource type="ShaderMaterial" format=3]\n\n'
    for i,(t,p) in enumerate(ext): s+='[ext_resource type="%s" path="%s" id="%d"]\n'%(t,p,i+1)
    s+='\n[resource]\nrender_priority = 0\nshader = ExtResource("1")\n'
    for i,k in enumerate(tex): s+='shader_parameter/%s = ExtResource("%d")\n'%(k,i+2)
    for k,v in kw.items(): s+='shader_parameter/%s = %s\n'%(k,v)
    open(D+name+'.tres','w').write(s)
def pair(a,n=None,r=None):
    ext='.png' if a in('straw_cards','thorn_cards','reed_mat') else '.jpg'
    d={'albedo_texture':a+ext,'normal_texture':(n or a)+'_normal.jpg'}
    if r:d['roughness_texture']=r
    return d
C=lambda *c:'Color(%s, 1)'%', '.join(map(str,c))
V=lambda *c:'Color(%s, 1)'%', '.join(map(str,c))
mat('daub','daub',{'albedo_texture':'daub.jpg','normal_texture':'daub_normal.jpg','crack_texture':'daub_cracks.jpg'},color=C(0.93,0.97,1.0))
mat('thatch','made',pair('thatch'),normal_depth=1.3)
mat('straw','straw',pair('straw_cards'),light_through=C(0.55,0.5,0.4))
mat('fringe','straw',pair('straw_cards'),sway=0.02)
mat('thorn','straw',pair('thorn_cards'),light_through=C(0.1,0.08,0.06),sway=0.006,cut=0.35)
mat('reed_mat','straw',pair('reed_mat'),light_through=C(0.22,0.17,0.10),color=C(0.74,0.79,0.86),sway=0.0,cut=0.5)
mat('wood','made',pair('wood_bark'),normal_depth=1.2)
mat('wattle','made',pair('wood_bark'),normal_depth=0.8)
mat('rope','made',pair('cord'),normal_depth=1.0)
mat('mat','made',pair('palm_plait'),light_through=C(0.2,0.13,0.07))
mat('basket','made',pair('coil_basket'),normal_depth=1.2,color=C(0.84,0.77,0.74))
mat('stone','made',pair('scan_stones'),roughness=0.9)
mat('dry_stone','made',pair('dry_stone'))
mat('earth','made',pair('packed_earth'))
mat('ash','made',pair('ash'))
mat('char','made',pair('wood_bark'),normal_depth=1.6,roughness=0.8)
mat('hide','made',pair('hide'),light_through=C(0.35,0.17,0.07))
mat('wool','made',pair('wool_weave'),light_through=C(0.15,0.09,0.05),normal_depth=0.5)
mat('pottery','made',pair('pottery',r='pottery_rough.jpg'),roughness=1.0,specular=0.45,normal_depth=0.45)
mat('grain','made',pair('grain'))
mat('fruit','made',pair('pottery'),roughness=0.6,specular=0.4,normal_depth=0.3)
mat('scan_log','made',pair('scan_log'))
mat('scan_bowl','made',pair('scan_bowl'),roughness=0.8)
mat('sack','made',pair('sack'))
mat('ember','ember',{'albedo_texture':'ash.jpg'},strength=5.0)
