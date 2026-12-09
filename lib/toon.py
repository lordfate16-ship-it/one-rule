# Toon helpers for Blender 4.2 (EEVEE): flat 3-step shading + Freestyle outline.
import bpy, math
SHADOW = 0.45   # shot.py sets 0.05 in blackout so only real lights shape the frame

def toon_mat(name, color, shadow=None, emit=0.0):
    if shadow is None: shadow = SHADOW
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    if emit > 0:
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*color, 1); em.inputs['Strength'].default_value = emit
        nt.links.new(em.outputs[0], out.inputs[0]); return m
    dif = nt.nodes.new('ShaderNodeBsdfDiffuse'); dif.inputs['Color'].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new('ShaderNodeShaderToRGB')
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
    e = ramp.color_ramp.elements
    if SHADOW > 0.2:   # lit shots: saturated, hue-keeping shadow band (yellow -> amber, not olive/grey)
        _mx = max(max(color[:3]), 1e-3); _k = [max(0.15, (c / _mx)) ** 0.6 for c in color[:3]]
        _b = shadow * 1.35
        e[0].color = (min(1, _b * _k[0] * 1.05), min(1, _b * _k[1] * 0.97), min(1, _b * _k[2] * 1.0), 1)
    else: e[0].color = (shadow * 0.6, shadow * 0.8, shadow * 2.2, 1)
    e[0].position = 0.0
    e[1].position = 0.18; e[1].color = (0.8, 0.8, 0.82, 1)
    e3 = e.new(0.55); e3.color = (1, 1, 1, 1)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0; mix.inputs[6].default_value = (*color, 1)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(dif.outputs[0], s2r.inputs[0]); nt.links.new(s2r.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], mix.inputs[7]); nt.links.new(mix.outputs[2], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m

def outline(scene, thickness=2.6, color=(0.05, 0.04, 0.08)):
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = 'ABSOLUTE'; scene.render.line_thickness = thickness
    vl = scene.view_layers[0]; vl.use_freestyle = True
    fs = vl.freestyle_settings
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new('L')
    ls.select_by_visibility = True; ls.select_by_edge_types = True
    ls.select_silhouette = True; ls.select_border = True; ls.select_crease = True
    if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new('LS')
    ls.linestyle.color = color; ls.linestyle.thickness = thickness

def hull_outline(objs, thickness=0.018, color=(0.05, 0.04, 0.08)):
    """Cheap EEVEE outline: inverted hull via Solidify (flip normals) + backface-culled dark material."""
    m = bpy.data.materials.get('OUTLINE')
    if m is None:
        m = bpy.data.materials.new('OUTLINE'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1)
        nt.links.new(e.outputs[0], o.inputs[0]); m.use_backface_culling = True
    for ob in objs:
        if ob.type != 'MESH' or ob.get('no_outline'): continue
        if 'OUTLINE' not in [x.name for x in ob.data.materials if x]: ob.data.materials.append(m)
        mod = ob.modifiers.new('outline', 'SOLIDIFY'); mod.thickness = thickness; mod.offset = 1.0
        mod.use_flip_normals = True; mod.material_offset = len(ob.data.materials) - 1; mod.use_rim = False
def join_static(exclude_prefixes=('CHAR', 'CART')):
    """Join all static meshes (not parented to chars/props) into one object to cut per-frame overhead."""
    ms = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None and not o.name.startswith(('rain', 'wet_floor')) and not o.get('no_outline')]
    if len(ms) < 2: return ms[0] if ms else None
    bpy.ops.object.select_all(action='DESELECT')
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]; bpy.ops.object.join(); return bpy.context.object
