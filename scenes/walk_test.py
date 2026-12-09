# chars v8.0 walk test: VINCE pose 'run' + walk (s09) must swing arms at his sides. f0..f3
import bpy, sys, os, math
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lib'))
from toon import toon_mat, outline
import chars as chm
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
out = argv[0] if argv else '/tmp/walk.png'; k = int((argv[1] if len(argv) > 1 else 'f0')[1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.05, 0.06, 0.1, 1)
bpy.ops.mesh.primitive_plane_add(size=30); bpy.context.object.data.materials.append(toon_mat('fl', (0.55, 0.6, 0.62)))
vin = chm.make_char('stranger', 'run', 'neutral', loc=(-1.0, 0, 0), rot=-90)    # side view (s09 yaml: pose run + walk)
red = chm.make_char('hero', 'stand', 'scared', loc=(1.2, 0, 0), rot=-60)
t = [0.0, 0.2, 0.4, 0.6][k]
chm.animate(vin, t, walk=k / 4.0)
chm.animate(red, t, walk=k / 4.0)
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), 0, math.radians(25))); bpy.context.object.data.energy = 3
bpy.ops.object.light_add(type='AREA', location=(0, -4, 4)); l = bpy.context.object; l.data.energy = 600; l.data.size = 6; l.rotation_euler = (math.radians(45), 0, 0)
bpy.ops.object.camera_add(location=(0, -6.2, 1.4), rotation=(math.radians(85), 0, 0)); sc.camera = bpy.context.object; sc.camera.data.lens = 35
outline(sc, 2.0); sc.render.filepath = out; bpy.ops.render.render(write_still=True); print('WROTE', out)
