# Brightway 24h supermarket set for «One Rule» (owner: Mohsen). Blender 4.2, EEVEE + lib/toon.py.
#   from set_supermarket import build, set_light_state, LOCS
#   info = build(dark=False)            # builds the store, adds one Empty per screenplay location
#   set_light_state('blackout', frame)  # 'normal' | 'dim' | 'blackout' | 'red_alarm'; keyframed if frame is given
# Empties (exact names used in part1.yaml): entrance, door, aisle1..aisle4, checkout, fridge, freezer, speaker,
#   ceiling_lights, backroom_door. Characters face -Y (toward the entrance) by default.
# Geometry is merged per material with bmesh (few objects => fast build + fast EEVEE/Freestyle).
import bpy, os, bmesh, math, random
from mathutils import Vector, Matrix
from toon import toon_mat

STORE_W, STORE_D, CEIL = 22.0, 15.0, 4.0        # x: -11..11, y: 0 (glass front) .. 15 (back wall)
SHELF_X = [-8.0, -4.0, 0.0, 4.0, 8.0]           # shelf rows; aisles run between them along +Y
AISLE_X = {'aisle1': -6.0, 'aisle2': -2.0, 'aisle3': 2.0, 'aisle4': 6.0}
SHELF_Y0, SHELF_Y1 = 5.0, 11.5
LOCS = {
    'entrance': (-6.5, 0.9, 0.0), 'door': (-6.5, 0.05, 1.2), 'checkout': (-1.0, 2.6, 0.0),
    'fridge': (-2.0, 13.6, 0.0), 'freezer': (8.0, 13.8, 0.0), 'backroom_door': (10.0, 14.6, 0.0),
    'speaker': (0.0, 7.5, CEIL - 0.15), 'ceiling_lights': (2.0, 7.0, CEIL - 0.05),
}
for _k, _x in AISLE_X.items(): LOCS[_k] = (_x, 8.0, 0.0)
AISLE_NUMBERS = {'aisle1': 7, 'aisle2': 8, 'aisle3': 9, 'aisle4': 10}   # aisle3 is «Aisle 9», the story's aisle

PALETTE = [(0.9, 0.25, 0.2), (0.95, 0.75, 0.2), (0.2, 0.55, 0.9), (0.3, 0.8, 0.4), (0.95, 0.5, 0.75),
           (0.95, 0.95, 0.9), (0.55, 0.3, 0.8), (0.98, 0.55, 0.15), (0.1, 0.7, 0.75), (0.85, 0.1, 0.45)]

class Geo:
    """Accumulates primitives into one bmesh per material name, then emits one object each."""
    def __init__(self): self.b = {}; self.mats = {}
    def _bm(self, mname, mat):
        if mname not in self.b: self.b[mname] = bmesh.new(); self.mats[mname] = mat
        return self.b[mname]
    def box(self, mname, mat, center, size, rz=0.0, rx=0.0):
        bm = self._bm(mname, mat)
        M = Matrix.Translation(center) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    def cyl(self, mname, mat, center, r, h, segs=12, axis='Z'):
        bm = self._bm(mname, mat)
        rot = Matrix.Identity(4) if axis == 'Z' else Matrix.Rotation(math.pi / 2, 4, 'Y' if axis == 'X' else 'X')
        M = Matrix.Translation(center) @ rot
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h, matrix=M)
    def cone(self, mname, mat, center, r1, r2, h, rx=0.0, segs=16):
        bm = self._bm(mname, mat)
        M = Matrix.Translation(center) @ Matrix.Rotation(rx, 4, 'X')
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=h, matrix=M)
    def emit(self, coll, prefix):
        out = {}
        for mname, bm in self.b.items():
            me = bpy.data.meshes.new(prefix + mname); bm.to_mesh(me); bm.free()
            me.materials.append(self.mats[mname])
            ob = bpy.data.objects.new(prefix + mname, me); coll.objects.link(ob); out[mname] = ob
        self.b = {}
        return out

def _coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    return c

_STATE = {}

def glass_mat(name, tint, alpha=0.3, emit=0.6):
    """See-through glass: mostly transparent with a faint tinted emission (EEVEE dithered / Cycles both OK)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*tint, 1); em.inputs['Strength'].default_value = emit
    mix = nt.nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    if hasattr(m, 'surface_render_method'): m.surface_render_method = 'DITHERED'
    if hasattr(m, 'blend_method'):
        try: m.blend_method = 'HASHED'
        except Exception: pass
    m.use_backface_culling = False
    return m

def build(dark=False, seed=9, products=True):
    rng = random.Random(seed)
    D = 0.35 if dark else 1.0           # dark mode darkens base colours (lights do the rest)
    # palette values are authored as sRGB; toon_mat expects linear -> convert (richer, less washed-out colours)
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    # in the dark the toon ramp floor must be near black, otherwise surfaces stay half-lit with no light at all
    SH = 0.05 if dark else 0.45
    def T(name, col, **kw):
        kw.setdefault('shadow', SH)
        return toon_mat(name, tuple(lin(c) * (0.6 if dark else 1.0) for c in col), **kw)
    E = lambda name, col, s: toon_mat(name, col, emit=s)
    room, props = _coll('set_room'), _coll('set_props')
    g = Geo()
    # --- floor, walls, ceiling ---
    g.box('floor', T('floor', (0.86, 0.84, 0.78)), (0, STORE_D / 2, -0.05), (STORE_W, STORE_D, 0.1))
    tile = T('floor_tile', (0.55, 0.6, 0.66))
    for i in range(-11, 11):
        for j in range(0, 15):
            if (i + j) % 2 == 0: g.box('tile', tile, (i + 0.5, j + 0.5, 0.004), (0.98, 0.98, 0.008))
    wall = T('wall', (0.93, 0.9, 0.83)); trim = T('trim', (0.16, 0.6, 0.55))
    g.box('wall', wall, (0, STORE_D, CEIL / 2), (STORE_W, 0.2, CEIL))
    g.box('wall', wall, (-STORE_W / 2, STORE_D / 2, CEIL / 2), (0.2, STORE_D, CEIL))
    g.box('wall', wall, (STORE_W / 2, STORE_D / 2, CEIL / 2), (0.2, STORE_D, CEIL))
    for c, s in (((0, STORE_D - 0.02, 3.3), (STORE_W, 0.22, 0.5)), ((-STORE_W / 2 + 0.02, STORE_D / 2, 3.3), (0.22, STORE_D, 0.5)), ((STORE_W / 2 - 0.02, STORE_D / 2, 3.3), (0.22, STORE_D, 0.5))):
        g.box('trim', trim, c, s)
    g.box('wall', wall, (0, 0, 0.3), (STORE_W, 0.2, 0.6)); g.box('wall', wall, (0, 0, CEIL - 0.5), (STORE_W, 0.2, 1.0))
    g.box('ceiling', T('ceiling', (0.5, 0.52, 0.56)), (0, STORE_D / 2, CEIL + 0.05), (STORE_W, STORE_D, 0.1))
    night_glass = glass_mat('night_glass', (0.12, 0.2, 0.4), alpha=0.1, emit=0.3)
    shine = E('glass_shine', (0.55, 0.7, 0.95), 1.2 if not dark else 0.5)   # diagonal reflection streaks: reads as GLASS, not a wall
    decal = T('decal_white', (0.95, 0.95, 0.95))
    # front window band, split around the doors (v16: doors get ONE thin pane, not three stacked layers)
    for x0, x1 in ((-STORE_W / 2, -7.8), (-5.2, STORE_W / 2)):
        g.box('glass', night_glass, ((x0 + x1) / 2, 0.02, 0.6 + (CEIL - 1.6) / 2), (x1 - x0, 0.05, CEIL - 1.6))
    g.box('glass', night_glass, (-6.5, 0.02, 3.05), (2.6, 0.05, 0.9))   # transom above the doors
    metal = T('frame_dark', (0.24, 0.25, 0.36))
    for x in range(-10, 11, 3):
        if -8.0 < x < -5.0: continue   # no mullion through the entrance doors
        g.box('frame', metal, (x, 0, CEIL / 2), (0.12, 0.25, CEIL))
    g.box('frame', metal, (-7.8, 0, 1.3), (0.15, 0.3, 2.6)); g.box('frame', metal, (-5.2, 0, 1.3), (0.15, 0.3, 2.6)); g.box('frame', metal, (-6.5, 0, 2.55), (2.75, 0.3, 0.2))
    # reflection streaks on doors and front windows (inside face, y>0 side)
    door_glass = glass_mat('door_glass', (0.35, 0.45, 0.6), alpha=0.06, emit=0.0)   # v16: clear, no self-glow: the lot reads through
    for cx0 in (-7.1, -5.9): g.box('door_glass', door_glass, (cx0, 0.06, 1.2), (1.1, 0.02, 2.2))   # door panes in front of the window band
    for cx0 in (-7.1, -5.9):
        g.box('glass_shine', shine, (cx0 - 0.15, 0.08, 1.35), (0.08, 0.02, 1.9), rx=0.0, rz=0.0)
        g.box('glass_shine', shine, (cx0 + 0.12, 0.08, 1.25), (0.035, 0.02, 1.5))
    for wx0 in range(-10, 11, 3):
        if -8.5 < wx0 < -4.5: continue
        for k, (dx, w, h) in enumerate(((0.6, 0.12, 2.0), (0.95, 0.05, 1.6))):
            g.box('glass_shine', shine, (wx0 + dx, 0.06, 1.9), (w, 0.02, h))
    # door decals: opening hours + PUSH, and a frame band so the doors read as doors
    g.box('decal_white', decal, (-7.1, 0.08, 1.75), (0.42, 0.02, 0.3)); g.box('decal_white', decal, (-5.9, 0.08, 1.75), (0.42, 0.02, 0.3))
    g.box('red', T('red', (0.9, 0.22, 0.27)), (-7.1, 0.08, 1.05), (0.36, 0.02, 0.12)); g.box('red', T('red', (0.9, 0.22, 0.27)), (-5.9, 0.08, 1.05), (0.36, 0.02, 0.12))
    for cx0 in (-7.1, -5.9):
        g.box('frame', metal, (cx0, 0.07, 2.33), (1.2, 0.1, 0.06)); g.box('frame', metal, (cx0, 0.07, 0.08), (1.2, 0.1, 0.12))
        g.box('frame', metal, (cx0 - 0.58, 0.07, 1.2), (0.05, 0.1, 2.3)); g.box('frame', metal, (cx0 + 0.58, 0.07, 1.2), (0.05, 0.1, 2.3))
    steel = T('steel', (0.68, 0.71, 0.74))
    g.box('steel', steel, (-6.5, 0.12, 1.1), (2.2, 0.08, 0.08))
    g.box('neon_open', E('neon_pink', (1.0, 0.1, 0.45), 5.0), (-2.5, 0.12, 2.8), (1.6, 0.05, 0.4))
    # back: staff door, exit sign, freezer
    g.box('door_grey', T('door_grey', (0.42, 0.46, 0.49)), (10.0, STORE_D - 0.12, 1.15), (1.4, 0.12, 2.3))
    g.box('glass', night_glass, (10.0, STORE_D - 0.19, 1.7), (0.4, 0.04, 0.4))
    g.box('exit_sign', E('exit_green', (0.1, 0.95, 0.55), 8.0), (10.0, STORE_D - 0.15, 2.7), (0.7, 0.1, 0.25))
    g.box('red', T('red', (0.9, 0.22, 0.27)), (10.0, STORE_D - 0.13, 2.05), (0.9, 0.08, 0.2))
    g.box('freezer', T('freezer', (0.56, 0.79, 0.9)), (8.0, STORE_D - 0.1, 1.2), (1.5, 0.14, 2.4))
    g.box('steel', steel, (7.5, STORE_D - 0.22, 1.2), (0.1, 0.12, 0.5))
    g.box('red', T('red', (0.9, 0.22, 0.27)), (8.0, STORE_D - 0.18, 2.1), (0.9, 0.04, 0.2))
    # --- shelves + products ---
    frame = T('shelf_frame', (0.24, 0.25, 0.36)); board = T('shelf_board', (0.91, 0.92, 0.94))
    rail = T('price_rail', (1.0, 0.82, 0.4)); endcap = T('endcap', (0.9, 0.22, 0.27))
    pm = [T(f'prod{i}', c) for i, c in enumerate(PALETTE)]; label = T('label', (0.97, 0.97, 0.97))
    length = SHELF_Y1 - SHELF_Y0; cy = (SHELF_Y0 + SHELF_Y1) / 2; levels = [0.15, 0.6, 1.05, 1.5, 1.95]
    for si, sx in enumerate(SHELF_X):
        g.box('shelf_frame', frame, (sx, cy, 1.15), (0.08, length, 2.3)); g.box('shelf_frame', frame, (sx, cy, 0.075), (1.1, length, 0.15))
        for z in levels:
            g.box('shelf_board', board, (sx, cy, z), (1.1, length, 0.04)); g.box('price_rail', rail, (sx, cy, z - 0.045), (1.12, length, 0.05))
        g.box('endcap', endcap, (sx, SHELF_Y0 - 0.15, 1.2), (1.2, 0.3, 2.4)); g.box('endcap', endcap, (sx, SHELF_Y1 + 0.15, 1.2), (1.2, 0.3, 2.4))
        if not products: continue
        for side in (-1, 1):
            if (si == 0 and side == -1) or (si == len(SHELF_X) - 1 and side == 1): continue
            for z in levels[:-1]:
                y = SHELF_Y0 + 0.2
                while y < SHELF_Y1 - 0.2:
                    if rng.random() < 0.07: y += 0.35; continue
                    k = rng.randrange(len(pm)); x = sx + side * rng.uniform(0.25, 0.4); z0 = z + 0.02
                    kind = rng.random()
                    if kind < 0.55:
                        w, d, h = rng.uniform(0.16, 0.3), rng.uniform(0.14, 0.26), rng.uniform(0.18, 0.42)
                        g.box(f'prod{k}', pm[k], (x, y, z0 + h / 2), (d, w, h))
                        if rng.random() < 0.6: g.box('label', label, (x + side * (d / 2 + 0.002), y, z0 + h * 0.55), (0.004, w * 0.96, h * 0.3))
                        y += w + 0.02
                    else:
                        r, h = rng.uniform(0.05, 0.08), rng.uniform(0.14, 0.34)
                        g.cyl(f'prod{k}', pm[k], (x, y, z0 + h / 2), r, h, segs=10)
                        y += 2 * r + 0.03
    # hanging aisle signs
    sign = T('aisle_sign', (0.07, 0.54, 0.7))
    for name, x in AISLE_X.items():
        g.box('aisle_sign', sign, (x, SHELF_Y0 + 0.5, 3.1), (1.0, 0.06, 0.45))
        g.box('shelf_frame', frame, (x - 0.4, SHELF_Y0 + 0.5, 3.6), (0.02, 0.02, 0.6)); g.box('shelf_frame', frame, (x + 0.4, SHELF_Y0 + 0.5, 3.6), (0.02, 0.02, 0.6))
    # --- fridges (back wall) ---
    fbody = T('fridge_body', (0.96, 0.97, 0.98)); finner = E('fridge_inner', (0.7, 0.92, 1.0) if not dark else (0.1, 0.75, 0.85), 2.5 if not dark else 3.0)  # dark: saturated teal, not blown-out white
    fglass = T('fridge_glass', (0.62, 0.84, 0.86))
    for x in (-8, -5, -2, 1, 4):
        g.box('fridge_body', fbody, (x, STORE_D - 0.6, 1.25), (2.9, 1.0, 2.5))
        g.box('fridge_inner', finner, (x, STORE_D - 1.11, 1.25), (2.7, 0.02, 2.2))
        if products:
            for z in (0.5, 1.0, 1.5, 2.0):
                yy = x - 1.25
                while yy < x + 1.25:
                    k = rng.randrange(len(pm)); g.cyl(f'prod{k}', pm[k], (yy, STORE_D - 1.2, z + 0.14), 0.055, 0.28, segs=8); yy += rng.uniform(0.14, 0.2)
        for dd in range(3):
            g.box('frame', metal, (x - 1.38 + dd * 0.92, STORE_D - 1.28, 1.25), (0.05, 0.05, 2.2))  # door frames (glass left open for readability)
            g.box('steel', steel, (x - 0.6 + dd * 0.92, STORE_D - 1.32, 1.25), (0.04, 0.06, 0.6))
    # --- checkout ---
    cx, cy2 = LOCS['checkout'][0], LOCS['checkout'][1]
    g.box('counter', T('counter', (0.27, 0.48, 0.62)), (cx, cy2, 0.5), (2.6, 0.9, 1.0))
    g.box('counter_top', T('counter_top', (0.95, 0.98, 0.93)), (cx, cy2, 1.02), (2.7, 1.0, 0.06))
    g.box('belt', T('belt', (0.13, 0.14, 0.16)), (cx - 0.4, cy2, 1.06), (1.6, 0.5, 0.03))
    g.box('register', T('register', (0.2, 0.23, 0.25)), (cx + 1.05, cy2 + 0.15, 1.2), (0.45, 0.4, 0.3))
    g.box('register_screen', E('screen_green', (0.1, 0.9, 0.6), 3.0), (cx + 1.05, cy2 + 0.03, 1.5), (0.4, 0.04, 0.26))
    g.box('candy', T('candy', (1.0, 0.72, 0.0)), (cx - 1.6, cy2, 0.65), (0.6, 0.4, 1.3))
    g.cyl('steel', steel, (cx + 1.25, cy2, 1.6), 0.04, 1.2, segs=8)
    g.box('lane_light', E('lane_yellow', (1.0, 0.82, 0.4), 4.0), (cx + 1.25, cy2, 2.3), (0.25, 0.25, 0.25))
    # --- ceiling speaker + light panels ---
    # PA horn speaker on a ceiling bracket (reads as «the speaker», not a hole), aimed down toward the checkout
    sx_, sy_, sz_ = LOCS['speaker']; spk = T('speaker', (0.86, 0.87, 0.84)); spk_dark = T('speaker_dark', (0.18, 0.19, 0.22))
    g.box('speaker_dark', spk_dark, (sx_, sy_, sz_ + 0.05), (0.08, 0.08, 0.2))
    g.box('speaker_dark', spk_dark, (sx_, sy_, sz_ - 0.07), (0.3, 0.06, 0.05))
    g.cone('speaker', spk, (sx_, sy_ - 0.12, sz_ - 0.22), 0.26, 0.07, 0.42, rx=math.radians(-30), segs=20)   # wide mouth points down toward the front/checkout
    grill = T('speaker_grill', (0.55, 0.57, 0.6))
    g.cone('speaker_grill', grill, (sx_, sy_ - 0.225, sz_ - 0.40), 0.22, 0.22, 0.015, rx=math.radians(-30), segs=24)
    for k, r in enumerate((0.17, 0.11, 0.05)):   # concentric grille rings + centre cap: a speaker face, not a hole
        g.cone('speaker_dark', spk_dark, (sx_, sy_ - 0.232 - 0.002 * k, sz_ - 0.412 - 0.003 * k), r, r, 0.012, rx=math.radians(-30), segs=24)
        g.cone('speaker_grill', grill, (sx_, sy_ - 0.234 - 0.002 * k, sz_ - 0.415 - 0.003 * k), r - 0.02, r - 0.02, 0.012, rx=math.radians(-30), segs=24)
    g.box('red', T('red', (0.9, 0.22, 0.27)), (sx_ + 0.1, sy_ + 0.02, sz_ - 0.07), (0.05, 0.065, 0.05))
    g.cyl('speaker_dark', spk_dark, (sx_, sy_ + 0.06, sz_ - 0.12), 0.09, 0.14, segs=12)
    panel_on = E('light_panel', (0.9, 1.0, 0.93), 6.0)
    for x in (-6, -2, 2, 6):
        for y in (2.5, 5.5, 8.5, 11.5): g.box('light_panel', panel_on, (x, y, CEIL - 0.03), (0.5, 2.2, 0.05))

    # ceiling details: vents, sprinklers, hanging SALE pennants
    vent = T('vent', (0.66, 0.68, 0.72)); slat = T('vent_slat', (0.3, 0.32, 0.36))
    for x, y in ((-4, 4), (4, 4), (-8, 9), (0, 10), (8, 12), (-2, 13)):
        g.box('vent', vent, (x, y, CEIL - 0.02), (0.9, 0.9, 0.04))
        for k in range(4): g.box('vent_slat', slat, (x, y - 0.3 + k * 0.2, CEIL - 0.05), (0.8, 0.05, 0.02))
    for x in range(-9, 10, 3):
        for y in (3.5, 7.0, 10.0, 13.0): g.cyl('steel', steel, (x + 0.5, y, CEIL - 0.08), 0.03, 0.12, segs=8)
    pennant = [T('pennant_r', (0.9, 0.22, 0.27)), T('pennant_y', (1.0, 0.8, 0.2))]
    for i in range(12):   # string of SALE pennants above the checkout area
        x = -9.5 + i * 1.0
        g.box(f'pennant_{"ry"[i % 2]}', pennant[i % 2], (x, 3.6, CEIL - 0.45), (0.45, 0.02, 0.45), rz=0.0)
    g.box('shelf_frame', frame, (-4.0, 3.6, CEIL - 0.22), (12.0, 0.015, 0.015))
    # clutter: wet-floor sign (aisle 9), stacked boxes, promo can pyramid, entrance mat, stock cart
    wet = T('wet_yellow', (1.0, 0.82, 0.1)); card = T('cardboard', (0.78, 0.6, 0.38)); tape = T('tape', (0.6, 0.45, 0.28))
    for (bx, by, n) in ((-9.9, 4.6, 3), (10.2, 4.5, 4), (10.1, 12.4, 2), (-10.0, 12.0, 3), (AISLE_X['aisle4'] + 0.4, SHELF_Y1 - 0.6, 2)):
        for k in range(n):
            w = 0.6 - 0.05 * (k % 2)
            g.box('cardboard', card, (bx, by, 0.25 + k * 0.5), (w, 0.55, 0.48), rz=0.15 * (k % 3))
            g.box('tape', tape, (bx, by, 0.25 + k * 0.5 + 0.241), (w * 1.01, 0.08, 0.005), rz=0.15 * (k % 3))
    # --- v16: west wall by the entrance (background of the s05 3/4-front talk frame): fire-exit door + green EXIT,
    #     a snack rack, a fire alarm, and a dim backlit «AISLE 9 →» directory box that hooks s05 to s09
    WX = -STORE_W / 2 + 0.1
    g.box('door_grey', T('door_grey', (0.42, 0.46, 0.49)), (WX + 0.04, 1.9, 1.15), (0.1, 1.1, 2.3))
    g.box('steel', steel, (WX + 0.12, 1.9, 1.05), (0.06, 0.9, 0.07))                       # panic bar
    g.box('exit_sign_w', E('exit_green_w', (0.02, 0.45, 0.12), 0.25), (WX + 0.08, 1.9, 2.6), (0.1, 0.7, 0.25))   # v18: dead EXIT (near-off)
    # v18 (Sina #739): the side exit is CHAINED shut: two crossed chains, a padlock and an OUT OF ORDER paper -> nobody escapes
    chain = T('chain', (0.72, 0.74, 0.78)); brass = T('brass', (0.78, 0.6, 0.22))
    for (y0, z0, y1, z1) in ((1.42, 1.55, 2.38, 0.75), (1.42, 0.75, 2.38, 1.55)):
        n = 18; ang = math.atan2(z1 - z0, y1 - y0)
        for k in range(n):
            t_ = (k + 0.5) / n; y_ = y0 + (y1 - y0) * t_; z_ = z0 + (z1 - z0) * t_ - 0.06 * math.sin(math.pi * t_)
            thin = (0.018, 0.09, 0.045) if k % 2 == 0 else (0.045, 0.09, 0.018)
            g.box('chain', chain, (WX + 0.14, y_, z_), thin, rx=ang)
    g.box('brass', brass, (WX + 0.16, 1.9, 1.1), (0.05, 0.1, 0.11))
    g.box('chain', chain, (WX + 0.16, 1.9, 1.2), (0.02, 0.07, 0.07))
    g.box('paper', T('paper', (0.95, 0.94, 0.86)), (WX + 0.11, 2.1, 1.62), (0.01, 0.5, 0.36), rx=0.08)
    g.box('red', T('red', (0.9, 0.22, 0.27)), (WX + 0.06, 0.75, 1.45), (0.06, 0.14, 0.18))   # fire alarm pull
    g.box('alarm_led', E('alarm_red', (1.0, 0.08, 0.05), 6.0), (WX + 0.1, 0.75, 1.62), (0.03, 0.04, 0.04))
    g.box('dir_box', E('dir_box', (0.55, 0.85, 0.95), 0.1), (WX + 0.06, 0.95, 2.55), (0.08, 0.9, 0.32))
    for k in range(4):   # snack rack against the wall
        g.box('shelf_board', board, (WX + 0.3, 3.3, 0.2 + k * 0.45), (0.5, 1.2, 0.04))
    g.box('shelf_frame', frame, (WX + 0.06, 3.3, 0.9), (0.05, 1.2, 1.8))
    rr16 = random.Random(16)
    for k in range(3):
        y = 2.8
        while y < 3.8:
            c = rr16.randrange(len(pm)); h = rr16.uniform(0.18, 0.34); w = rr16.uniform(0.14, 0.24)
            g.box(f'prod{c}', pm[c], (WX + 0.3, y, 0.22 + k * 0.45 + h / 2), (0.22, w, h)); y += w + 0.03
    px, py = -4.0, 2.6    # promo pyramid of cans + sign
    for lvl in range(5):
        for i in range(5 - lvl):
            for j in range(2):
                k = (lvl + i) % len(pm)
                g.cyl(f'prod{k}', pm[k], (px - (4 - lvl) * 0.09 + i * 0.18, py - 0.09 + j * 0.18, 0.12 + lvl * 0.23), 0.08, 0.22, segs=10)
    g.box('red', T('red', (0.9, 0.22, 0.27)), (px, py, 1.45), (0.9, 0.04, 0.4))
    g.box('pennant_y', pennant[1], (px, py - 0.03, 1.45), (0.7, 0.02, 0.25))
    g.box('mat', T('mat', (0.12, 0.25, 0.3)), (-6.5, 1.2, 0.006), (2.4, 1.4, 0.012))

    # --- exterior seen through the glass: wet parking lot at night, sodium street lamps, a parked car, rain ---
    asphalt = T('asphalt', (0.07, 0.08, 0.11)); paint = T('lot_paint', (0.85, 0.82, 0.6)); kerb = T('kerb', (0.35, 0.36, 0.38))
    g.box('asphalt', asphalt, (0, -12.0, -0.06), (60, 24, 0.1))
    g.box('kerb', kerb, (0, -1.0, 0.05), (STORE_W + 2, 1.6, 0.12))
    for i in range(-5, 6):
        g.box('lot_paint', paint, (i * 2.8, -6.0, -0.005), (0.08, 4.8, 0.01))
    g.box('lot_paint', paint, (0, -3.6, -0.005), (30, 0.08, 0.01))
    pole = T('pole', (0.2, 0.21, 0.24)); sodium = E('sodium_head', (1.0, 0.62, 0.25), 6.0)
    lamps_out = []
    for x in (-12.0, -3.0, 7.0):
        g.cyl('pole', pole, (x, -9.0, 3.0), 0.08, 6.0, segs=8)
        g.box('pole', pole, (x + 0.6, -9.0, 5.95), (1.3, 0.12, 0.08))
        g.box('sodium_head', sodium, (x + 1.1, -9.0, 5.85), (0.5, 0.25, 0.1))
        lamps_out.append((x + 1.1, -9.0, 5.7))
    car = T('car_body', (0.12, 0.2, 0.32)); carw = T('car_window', (0.03, 0.04, 0.06)); tail = E('tail_light', (1.0, 0.1, 0.1), 2.0)
    cx_, cy_ = -4.2, -6.2
    g.box('car_body', car, (cx_, cy_, 0.55), (1.8, 4.2, 0.75)); g.box('car_body', car, (cx_, cy_ + 0.2, 1.15), (1.6, 2.2, 0.55))
    g.box('car_window', carw, (cx_, cy_ + 0.2, 1.16), (1.62, 2.0, 0.45))
    g.box('tail_light', tail, (cx_ - 0.6, cy_ + 2.1, 0.7), (0.3, 0.04, 0.12)); g.box('tail_light', tail, (cx_ + 0.6, cy_ + 2.1, 0.7), (0.3, 0.04, 0.12))
    for wx in (-0.85, 0.85):
        for wy in (-1.4, 1.4): g.cyl('tire', T('tire', (0.1, 0.1, 0.12)), (cx_ + wx, cy_ + wy, 0.32), 0.32, 0.22, segs=12, axis='X')
    objs = g.emit(room, 'set_')
    for k in ('glass', 'door_glass'):   # v16: glass must stay its own object with no inverted-hull outline,
        if k in objs: objs[k]['no_outline'] = True   # else the hull's back face is a dark slab right behind the pane
    pg = Geo(); pud = E('puddle_glow', (1.0, 0.55, 0.2), 1.1); rp = random.Random(21)   # v16b: wet asphalt: orange sodium glints
    for _ in range(40):
        pg.box('puddle', pud, (rp.uniform(-11, -1), rp.uniform(-7.5, -1.9), -0.004), (rp.uniform(0.3, 1.6), rp.uniform(0.04, 0.18), 0.004))
    pg.emit(room, 'set_')
    lamps_out.append((-6.8, -4.5, 4.2))   # v16b: a closer sodium pool right outside the doors
    for (lx, ly, lz) in lamps_out:
        ld = bpy.data.lights.new('sodium', 'POINT'); ld.color = (1.0, 0.6, 0.25); ld.energy = 900; ld.shadow_soft_size = 0.4
        lo = bpy.data.objects.new('sodium', ld); lo.location = (lx, ly, lz); room.objects.link(lo)
    # rain: thin streaks in one object so shot.py can slide it down (set_rain(f0, f1))
    rg = Geo(); rmat = E('rain', (0.55, 0.65, 0.85), 0.8); rr = random.Random(5)
    for _ in range(420):
        rg.box('rain', rmat, (rr.uniform(-14, 10), rr.uniform(-10, -0.6), rr.uniform(0.2, 6.5)), (0.012, 0.012, rr.uniform(0.25, 0.5)))
    rain = list(rg.emit(props, 'rain_').values())[0]; rain.name = 'rain'
    _STATE['rain'] = rain
    # --- lights ---
    lamps = []
    for x in (-6, -2, 2, 6):
        for y in (2.5, 5.5, 8.5, 11.5):
            ld = bpy.data.lights.new(f'lamp_{x}_{y}', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 0.5; ld.size_y = 2.2
            ld.use_shadow = True; ld.shadow_soft_size = 0.25   # v17: shelves/characters cast real pools of shadow (was off = flat)
            lo = bpy.data.objects.new(ld.name, ld); lo.location = (x, y, CEIL - 0.15); room.objects.link(lo); lamps.append(lo)
    nights = []
    for i, (x, y) in enumerate(((-2, 13.0), (-6.5, 1.5), (6, 9.0))):
        ld = bpy.data.lights.new(f'night_{i}', 'POINT'); ld.color = (0.35, 0.55, 1.0); ld.shadow_soft_size = 1.5; ld.use_shadow = False
        lo = bpy.data.objects.new(ld.name, ld); lo.location = (x, y, 2.6); room.objects.link(lo); nights.append(lo)
    # practical glows that stay on in the dark: fridges (cold cyan), EXIT (green), street light through the glass front (blue)
    glows = []
    for x in (-8, -5, -2, 1, 4):
        ld = bpy.data.lights.new(f'fridge_glow_{x}', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 2.7; ld.size_y = 2.0; ld.color = (0.25, 0.85, 0.95); ld.use_shadow = False
        lo = bpy.data.objects.new(ld.name, ld); lo.location = (x, STORE_D - 1.3, 1.3); lo.rotation_euler = (math.radians(90), 0, 0); room.objects.link(lo); glows.append(lo)
    ld = bpy.data.lights.new('exit_glow', 'POINT'); ld.color = (0.15, 1.0, 0.45); ld.shadow_soft_size = 0.3
    lo = bpy.data.objects.new('exit_glow', ld); lo.location = (10.0, STORE_D - 0.6, 2.6); room.objects.link(lo); glows.append(lo)
    ld = bpy.data.lights.new('exit_glow_w', 'POINT'); ld.color = (0.15, 1.0, 0.45); ld.shadow_soft_size = 0.3   # v16: west fire exit
    lo = bpy.data.objects.new('exit_glow_w', ld); lo.location = (-STORE_W / 2 + 0.6, 1.9, 2.5); room.objects.link(lo); ld.energy = 3; ld.use_shadow = False   # v18: dead EXIT, not in glows
    ld = bpy.data.lights.new('street_light', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 16; ld.size_y = 2.0; ld.color = (0.45, 0.6, 1.0); ld.shadow_soft_size = 0
    lo = bpy.data.objects.new('street_light', ld); lo.location = (-2, -2.5, 2.0); lo.rotation_euler = (math.radians(-98), 0, 0); room.objects.link(lo); glows.append(lo)  # aimed slightly DOWN through the glass: floor streaks, no ceiling blob
    sd = bpy.data.lights.new('fill_sun', 'SUN'); sd.angle = math.radians(3)
    sun = bpy.data.objects.new('fill_sun', sd); sun.rotation_euler = (math.radians(25), math.radians(12), 0); room.objects.link(sun)
    # --- cart prop (parked; move 'cart' empty; spin 'cart_wheel*' around local X) ---
    cart = bpy.data.objects.new('cart', None); props.objects.link(cart); cart.location = (0, -50, 0)
    cg = Geo()
    wire = T('cart_wire', (0.78, 0.8, 0.84)); t = 0.018
    for i in range(7):   # side walls: vertical bars
        yy = -0.42 + i * 0.14
        for xx in (-0.27, 0.27): cg.box('cart_wire', wire, (xx, yy, 0.75), (t, t, 0.45))
    for i in range(5):
        xx = -0.27 + i * 0.135
        for yy in (-0.42, 0.42): cg.box('cart_wire', wire, (xx, yy, 0.75), (t, t, 0.45))
    for zz in (0.53, 0.75, 0.97):   # horizontal rings
        cg.box('cart_wire', wire, (0, -0.42, zz), (0.56, t, t)); cg.box('cart_wire', wire, (0, 0.42, zz), (0.56, t, t))
        cg.box('cart_wire', wire, (-0.27, 0, zz), (t, 0.86, t)); cg.box('cart_wire', wire, (0.27, 0, zz), (t, 0.86, t))
    for i in range(6): cg.box('cart_wire', wire, (0, -0.42 + i * 0.168, 0.53), (0.56, t, t))   # basket floor
    for xx in (-0.22, 0.22):   # legs + bottom tray
        cg.box('cart_wire', wire, (xx, -0.35, 0.3), (t * 1.5, t * 1.5, 0.46)); cg.box('cart_wire', wire, (xx, 0.35, 0.3), (t * 1.5, t * 1.5, 0.46))
    cg.box('steel', steel, (0, 0, 0.16), (0.48, 0.78, 0.02))
    cg.box('cart_wire', wire, (0, -0.5, 0.98), (t, 0.16, t * 1.5))
    cg.cyl('red', T('red', (0.9, 0.22, 0.27)), (0, -0.48, 1.05), 0.03, 0.6, segs=8, axis='X')
    for o in cg.emit(props, 'cart_').values(): o.parent = cart
    tire = T('tire', (0.1, 0.1, 0.12))
    for i, (dx, dy) in enumerate(((-0.22, -0.35), (0.22, -0.35), (-0.22, 0.35), (0.22, 0.35))):
        wg = Geo(); wg.cyl('tire', tire, (0, 0, 0), 0.07, 0.04, segs=12, axis='X')
        w = list(wg.emit(props, f'cart_wheel{i}_').values())[0]; w.parent = cart; w.location = (dx, dy, 0.07)
    # (exterior lights added after emit)
    # --- wet-floor sign right under the AISLE 9 sign (separate object so it can fall: set_wet_floor) ---
    wf = bpy.data.objects.new('wet_floor', None); props.objects.link(wf)
    wf.location = (AISLE_X['aisle3'] + 0.6, SHELF_Y0 + 0.5, 0.0)   # side of the aisle, still under the AISLE 9 sign
    wg = Geo()
    wg.box('wet_yellow', wet, (0, -0.12, 0.42), (0.42, 0.03, 0.88), rx=-0.28)
    wg.box('wet_yellow', wet, (0, 0.12, 0.42), (0.42, 0.03, 0.88), rx=0.28)
    wg.box('belt', T('belt', (0.13, 0.14, 0.16)), (0, -0.15, 0.5), (0.3, 0.01, 0.12), rx=-0.28)
    wg.box('belt', T('belt', (0.13, 0.14, 0.16)), (0, 0.15, 0.5), (0.3, 0.01, 0.12), rx=0.28)
    for o in wg.emit(props, 'wet_floor_').values(): o.parent = wf
    # --- location empties (screenplay names) ---
    mk = _coll('set_markers')
    for k, v in LOCS.items():
        e = bpy.data.objects.get(k) or bpy.data.objects.new(k, None)
        e.location = v; e.empty_display_size = 0.3
        if e.name not in mk.objects: mk.objects.link(e)
    white = E('sign_white', (1.0, 1.0, 1.0), 1.2)
    for i, (name, x) in enumerate(AISLE_X.items()):
        num = str(AISLE_NUMBERS[name])
        for side, yy, rz in ((-1, SHELF_Y0 + 0.5 - 0.035, 0.0), (1, SHELF_Y0 + 0.5 + 0.035, math.pi)):
            cu = bpy.data.curves.new(f'aisle_num_{name}_{side}', 'FONT'); cu.body = 'AISLE ' + num
            cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.2; cu.extrude = 0.004
            t = bpy.data.objects.new(cu.name, cu); t.location = (x, yy, 3.1); t.rotation_euler = (math.pi / 2, 0, rz)
            cu.materials.append(white); room.objects.link(t)
    cu = bpy.data.curves.new('dir_aisle9', 'FONT'); cu.body = 'AISLE 9  \u2192'   # v16: directory box on the west wall
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.16; cu.extrude = 0.003
    t = bpy.data.objects.new('dir_aisle9', cu); t.location = (-STORE_W / 2 + 0.21, 0.95, 2.55); t.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    cu.materials.append(T('dir_text', (0.05, 0.08, 0.12))); room.objects.link(t)
    cu = bpy.data.curves.new('exit_text_w', 'FONT'); cu.body = 'EXIT'   # v16b
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.17; cu.extrude = 0.003
    t = bpy.data.objects.new('exit_text_w', cu); t.location = (-STORE_W / 2 + 0.24, 1.9, 2.6); t.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    cu.materials.append(E('exit_white', (0.8, 0.9, 0.85), 0.35)); room.objects.link(t)
    for i_, line in enumerate(('OUT OF', 'ORDER')):   # v18: hand-written note on the chained exit
        cu = bpy.data.curves.new(f'ooo_{i_}', 'FONT'); cu.body = line; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.11; cu.extrude = 0.002
        t = bpy.data.objects.new(cu.name, cu); t.location = (-STORE_W / 2 + 0.222, 2.1, 1.68 - i_ * 0.12); t.rotation_euler = (math.pi / 2, 0, math.pi / 2)
        cu.materials.append(T('marker_red', (0.75, 0.08, 0.08))); room.objects.link(t)
    _STATE['wet_floor'] = wf
    _STATE.update(lamps=lamps, nights=nights, glows=glows, sun=sun, panel=bpy.data.materials['light_panel'])
    set_light_state('dim' if dark else 'normal')
    sw = bpy.context.scene.world
    if sw is None: sw = bpy.data.worlds.new('W'); bpy.context.scene.world = sw
    sw.use_nodes = True; sw.node_tree.nodes['Background'].inputs[0].default_value = (0.01, 0.012, 0.03, 1)
    return {'lamps': lamps, 'nights': nights, 'sun': sun, 'objects': objs, 'cart': cart, 'locs': dict(LOCS)}

# 3 AM fluorescent: slightly cold and green. Blackout = dark but readable: fridges, EXIT and the street light keep silhouettes.
LIGHTS = {  # area lamp W, lamp colour, panel emission, night fill W, sun, (fridge glow W, exit W, street W)
    'normal': (130, (0.92, 1.0, 0.94), 6.0, 0, 0.2, (60, 15, 150)),   # v17: brighter pools, sun fill halved -> contrast
    'dim': (45, (0.95, 0.9, 0.7), 1.5, 25, 0.25, (160, 60, 250)),
    'blackout': (0, (1, 1, 1), 0.0, 20, 0.0, (380, 160, 420)),
    'red_alarm': (120, (1.0, 0.12, 0.1), 0.8, 0, 0.0, (60, 30, 150)),
}

def set_light_state(state, frame=None):
    e, col, pe, nw, sw, (fw, xw, stw) = LIGHTS[state]
    for G in _STATE.get('glows', []):
        G.data.energy = fw if G.name.startswith('fridge') else (xw if G.name.startswith('exit_glow') else stw)
        if frame is not None: G.data.keyframe_insert('energy', frame=frame)
    for L in _STATE['lamps']:
        # v17 '3 AM energy saving': in normal/dim every other lamp runs at 30% -> pools of light and dark gaps, not a flat box
        half = state in ('normal', 'dim') and (int(round((L.location.x + 6) / 4)) + int(round((L.location.y - 2.5) / 3))) % 2 == 1
        L.data.energy = e * (0.3 if half else 1.0); L.data.color = col
        if frame is not None: L.data.keyframe_insert('energy', frame=frame); L.data.keyframe_insert('color', frame=frame)
    for N in _STATE['nights']:
        N.data.energy = nw
        if frame is not None: N.data.keyframe_insert('energy', frame=frame)
    _STATE['sun'].data.energy = sw
    if frame is not None: _STATE['sun'].data.keyframe_insert('energy', frame=frame)
    for mname, on in (('lane_yellow', 4.0), ('screen_green', 3.0), ('neon_pink', 5.0)):
        m = bpy.data.materials.get(mname)
        if not m: continue
        for n in m.node_tree.nodes:
            if n.type == 'EMISSION':
                n.inputs['Strength'].default_value = 0.0 if state == 'blackout' else on
                if frame is not None: n.inputs['Strength'].keyframe_insert('default_value', frame=frame)
    em = None
    for n in _STATE['panel'].node_tree.nodes:
        if n.type == 'EMISSION': em = n
    if em:
        em.inputs['Strength'].default_value = pe
        if frame is not None: em.inputs['Strength'].keyframe_insert('default_value', frame=frame)

def flicker(f0, f1, pattern=('normal', 'blackout', 'normal', 'dim', 'blackout', 'normal', 'blackout', 'dim')):
    """Keyframe a buzz-click-click-click flicker between frames f0..f1 (CONSTANT interpolation recommended)."""
    step = max(2, (f1 - f0) // len(pattern))
    for j, s in enumerate(pattern): set_light_state(s, f0 + j * step)

def set_wet_floor(state='standing', frame=None, wobble_frames=36):
    """'standing' under the AISLE 9 sign, or 'fallen' flat on the floor; with a frame, 'fallen' gets a slowly
    dying rock (the sign is still moving after VINCE vanished)."""
    wf = _STATE.get('wet_floor') or bpy.data.objects.get('wet_floor')
    if wf is None: return
    if state == 'standing':
        wf.rotation_euler = (0, 0, 0); wf.location.z = 0.0
        if frame is not None: wf.keyframe_insert('rotation_euler', frame=frame); wf.keyframe_insert('location', frame=frame)
        return
    wf.location.z = 0.04
    base = math.radians(-84)
    if frame is None:
        wf.rotation_euler = (base, 0, 0.35); return
    wf.keyframe_insert('location', frame=frame)
    for k in range(0, wobble_frames + 1, 4):
        amp = math.radians(6) * (1 - k / wobble_frames) ** 1.5
        wf.rotation_euler = (base + amp * math.sin(k * 0.9), 0, 0.35)
        wf.keyframe_insert('rotation_euler', frame=frame + k)


# ---------------------------------------------------------------- cinematic lighting helpers (v12)
# Usage in shot.py (all optional, call after build()):
#   add_rim(target_obj_or_xyz, cam_obj, color=(0.3,0.8,1.0), power=300)  # coloured edge light behind a character
#   aisle9_flicker(f0, f1, seed=9)       # one bad tube above Aisle 9 that keeps stuttering
#   blackout_cascade(f0, f1)             # ceiling lamps die one row at a time, front -> back, instead of all at once
#   add_post(scene, bloom=0.6, vignette=0.35)   # compositor: soft bloom on emissives + vignette (works in EEVEE and Cycles)
#   add_haze(density=0.012)              # light atmospheric depth at the far end of the aisles (cheap world volume)

def add_rim(target, cam, color=(0.3, 0.8, 1.0), power=900.0, height=1.5, dist=1.2, name=None):
    tgt = Vector(target.matrix_world.translation) if hasattr(target, 'matrix_world') else Vector(target)
    cpos = Vector(cam.matrix_world.translation)
    away = (tgt - cpos); away.z = 0
    away = away.normalized() if away.length > 1e-6 else Vector((0, 1, 0))
    pos = tgt + away * dist + Vector((0, 0, height))
    ld = bpy.data.lights.new(name or 'rim', 'SPOT'); ld.energy = power; ld.color = color
    ld.spot_size = math.radians(55); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new(ld.name, ld); bpy.context.scene.collection.objects.link(lo); lo.location = pos
    d = (tgt + Vector((0, 0, 1.2))) - pos
    lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return lo

def aisle9_flicker(f0, f1, seed=9):
    """The lamp row over Aisle 9 (x=2) stutters: short random off/dim blips; other lamps untouched."""
    rng = random.Random(seed)
    lamps = [L for L in _STATE.get('lamps', []) if abs(L.location.x - AISLE_X['aisle3']) < 0.1 and 4.0 < L.location.y < 10.0]
    f = f0
    while f < f1:
        on = rng.random() > 0.35
        for L in lamps:
            L.data.energy = LIGHTS['normal'][0] * (1.0 if on else rng.choice((0.0, 0.15)))
            L.data.keyframe_insert('energy', frame=f)
        f += rng.choice((2, 3, 4, 7, 12))
    for L in lamps:
        L.data.energy = LIGHTS['normal'][0]; L.data.keyframe_insert('energy', frame=f1)
        for fc in (L.data.animation_data.action.fcurves if L.data.animation_data else []):
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'

def blackout_cascade(f0, f1):
    """Ceiling lamps switch off row by row from the entrance to the back wall (click... click... click),
    ending in the full 'blackout' state at f1."""
    lamps = sorted(_STATE.get('lamps', []), key=lambda L: L.location.y)
    rows = sorted({round(L.location.y, 1) for L in lamps})
    step = max(1, (f1 - f0) // max(1, len(rows)))
    for L in lamps:
        L.data.keyframe_insert('energy', frame=f0)
    for i, y in enumerate(rows):
        for L in lamps:
            if round(L.location.y, 1) == y:
                L.data.energy = 0.0; L.data.keyframe_insert('energy', frame=f0 + (i + 1) * step)
                for fc in L.data.animation_data.action.fcurves:
                    for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    set_light_state('blackout', f1)

def add_post(scene, bloom=0.6, vignette=0.35):
    scene.use_nodes = True; nt = scene.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    rl = nt.nodes.new('CompositorNodeRLayers'); comp = nt.nodes.new('CompositorNodeComposite')
    glare = nt.nodes.new('CompositorNodeGlare'); glare.glare_type = 'FOG_GLOW'; glare.quality = 'MEDIUM'
    glare.threshold = 0.9; glare.size = 7; glare.mix = -1.0 + bloom   # -1 = no glare, 0 = 50/50
    mask = nt.nodes.new('CompositorNodeEllipseMask'); mask.width = 0.95; mask.height = 0.95
    blur = nt.nodes.new('CompositorNodeBlur'); blur.size_x = 200; blur.size_y = 200; blur.use_relative = False
    mix = nt.nodes.new('CompositorNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = vignette
    inv = nt.nodes.new('CompositorNodeInvert'); inv.invert_rgb = True
    nt.links.new(rl.outputs['Image'], glare.inputs['Image'])
    nt.links.new(mask.outputs['Mask'], blur.inputs['Image'])
    nt.links.new(glare.outputs['Image'], mix.inputs[1]); nt.links.new(blur.outputs['Image'], mix.inputs[2])
    nt.links.new(mix.outputs['Image'], comp.inputs['Image'])
    return nt

def add_haze(density=0.012, color=(0.75, 0.85, 1.0)):
    w = bpy.context.scene.world; w.use_nodes = True; nt = w.node_tree
    out = [n for n in nt.nodes if n.type == 'OUTPUT_WORLD'][0]
    vol = nt.nodes.new('ShaderNodeVolumePrincipled'); vol.inputs['Density'].default_value = density
    vol.inputs['Color'].default_value = (*color, 1)
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    return vol

def add_key(target, cam, power=700.0, color=(1.0, 0.95, 0.88), side=1, name=None):   # v18c: brighter, more neutral: RED's yellow hoodie stays yellow
    """Warm directional key from camera-left/above (45 deg): gives faces a lit side and a shadow side."""
    tgt = Vector(target.matrix_world.translation) if hasattr(target, 'matrix_world') else Vector(target)
    cpos = Vector(cam.matrix_world.translation)
    to_cam = cpos - tgt; to_cam.z = 0
    to_cam = to_cam.normalized() if to_cam.length > 1e-6 else Vector((0, -1, 0))
    left = Vector((-to_cam.y, to_cam.x, 0)) * side
    pos = tgt + (to_cam + left).normalized() * 2.2 + Vector((0, 0, 2.6))
    ld = bpy.data.lights.new(name or 'key', 'SPOT'); ld.energy = power; ld.color = color
    ld.spot_size = math.radians(60); ld.spot_blend = 0.8; ld.shadow_soft_size = 0.15
    lo = bpy.data.objects.new(ld.name, ld); bpy.context.scene.collection.objects.link(lo); lo.location = pos
    lo.rotation_euler = ((tgt + Vector((0, 0, 1.3))) - pos).to_track_quat('-Z', 'Y').to_euler()
    return lo

RIM_COLORS = {'normal': (0.45, 0.85, 1.0), 'flicker': (0.45, 0.85, 1.0), 'dim': (1.0, 0.7, 0.35),
              'blackout': (0.2, 0.9, 1.0), 'red_alarm': (1.0, 0.15, 0.1)}

def set_mood(shot, cam, chars=None, f0=None, f1=None, post=True):
    """One call per shot from shot.py (after build(), characters and camera are placed).
    shot: the yaml dict of the shot; cam: camera object; chars: {name: root_object} of characters IN this shot.
    Adds: a coloured rim light per character (separates them from the background), Aisle-9 stutter on normal/dim
    shots, cascade switch-off for 'flicker' shots that lead into darkness, haze on wide/blackout shots, bloom+vignette."""
    light = shot.get('light', 'normal'); kind = (shot.get('cam') or {}).get('shot', 'medium')
    col = RIM_COLORS.get(light, RIM_COLORS['normal'])
    power = {'blackout': 1800.0, 'dim': 1500.0}.get(light, 2000.0)
    for name, ob in (chars or {}).items():
        if ob is None: continue
        if light == 'blackout' and name == 'cashier': continue   # DORIS stays a shape in the dark (only her lenses catch light)
        # v17h: set_mood runs BEFORE the walk is animated, so judge 'at the glass' by where the char ends up (yaml anim.walk)
        px, py = ob.location.x, ob.location.y; walking = False
        for c in shot.get('chars') or []:
            w = (c.get('anim') or {}).get('walk')
            if c.get('who') == name and w and len(w) >= 4: px, py = w[-2], w[-1]; walking = True
        # v18e: a char outside the frame gets NO rim/key: its spot otherwise lands on the floor in front of the camera (s09 pool)
        from bpy_extras.object_utils import world_to_camera_view
        v = world_to_camera_view(bpy.context.scene, cam, Vector((px, py, 1.2)))
        if not (-0.15 < v.x < 1.15 and -0.15 < v.y < 1.15 and v.z > 0): continue
        add_rim(ob, cam, color=col, power=power, name=f'rim_{name}')
        if light == 'blackout' and walking:   # v18e: low cold back-light from the fridges -> long shadow reaching toward camera
            ld = bpy.data.lights.new(f'longshadow_{name}', 'SPOT'); ld.energy = 380.0; ld.color = (0.25, 0.85, 0.95)   # v18f: softer, narrower: a shadow, not a pool
            ld.spot_size = math.radians(28); ld.spot_blend = 0.85; ld.shadow_soft_size = 0.05
            lo = bpy.data.objects.new(ld.name, ld); bpy.context.scene.collection.objects.link(lo); lo.location = (px, py + 3.2, 1.1)
            lo.rotation_euler = (Vector((px, py - 1.5, 0.0)) - Vector(lo.location)).to_track_quat('-Z', 'Y').to_euler()
            ld = bpy.data.lights.new(f'facefill_{name}', 'POINT'); ld.energy = 25.0; ld.color = (0.55, 0.75, 1.0); ld.use_shadow = False   # v18f: the face is a dim shape, not a black ball
            fo = bpy.data.objects.new(ld.name, ld); bpy.context.scene.collection.objects.link(fo)
            cp = Vector(cam.matrix_world.translation); dvec = (cp - Vector((px, py, 0))); dvec.z = 0; dvec.normalize()
            fo.location = Vector((px, py, 1.75)) + dvec * 1.3
        near_glass = py < 1.6   # v17c: at the glass front (s05 VINCE): face half-dark, cold light from outside
        if light in ('normal', 'dim', 'flicker'):
            kw = {'power': 320.0, 'color': (1.0, 0.86, 0.68)} if shot.get('mood') == 'uneasy' else ({'power': 160.0} if near_glass else {})
            add_key(ob, cam, name=f'key_{name}', **kw)
        if near_glass and light != 'blackout':
            head = Vector((px, py, 1.6))
            ld = bpy.data.lights.new(f'glass_rim_{name}', 'SPOT'); ld.energy = 1400.0; ld.color = (0.35, 0.6, 1.0)
            ld.spot_size = math.radians(35); ld.spot_blend = 0.5; ld.use_shadow = False   # no shadow: the door glass would block it
            lo = bpy.data.objects.new(ld.name, ld); bpy.context.scene.collection.objects.link(lo)
            lo.location = (px, -1.4, 2.3); lo.rotation_euler = (head - Vector(lo.location)).to_track_quat('-Z', 'Y').to_euler()
            for L in _STATE.get('lamps', []):   # v17i: the ceiling lamp right above the door char burns the face: half it
                if abs(L.location.x - px) < 2.1 and L.location.y < py + 2.6: L.data.energy *= 0.5
    # v17e: lamp shadows cost a lot on the runners -> keep them only on the 4 lamps nearest to what the camera sees
    fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1)); focus = Vector(cam.matrix_world.translation) + fwd * 3.0
    lamps = sorted(_STATE.get('lamps', []), key=lambda L: (Vector(L.location) - focus).length)
    for k, L in enumerate(lamps): L.data.use_shadow = k < int(os.environ.get('LAMP_SHADOWS', 4))
    # v17f: CPU-EEVEE budget: lamp shadows hard (soft size 0 = no shadow ray jitter), no shadows on practical glows /
    # exterior sodium (they never cast a visible shadow in frame), cheaper shadow maps, tighter light culling
    for L in lamps: L.data.shadow_soft_size = 0.0
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.name.startswith(('sodium', 'fridge_glow', 'exit_glow', 'night_', 'street_light')): o.data.use_shadow = False
    ee = bpy.context.scene.eevee
    for a, v in (('shadow_ray_count', 1), ('shadow_step_count', 1), ('shadow_resolution_scale', 0.5), ('light_threshold', 0.05)):
        if hasattr(ee, a): setattr(ee, a, v)
    if shot.get('mood') == 'uneasy': uneasy_grade(chars)
    if light == 'blackout':   # v17d: red endcaps/pennants glow too saturated in the dark and pull the eye off the silhouette
        for m in bpy.data.materials:
            if m.name.startswith(('endcap', 'red', 'pennant')): _grade_mat(m, 0.5, 0.45)
    if f0 is not None and f1 is not None:
        if light in ('normal', 'dim') and f1 - f0 > 20: aisle9_flicker(f0, f1, seed=hash(shot.get('id', '')) % 997)
        if light == 'flicker': blackout_cascade(f0 + (f1 - f0) // 3, f1)
    if kind in ('wide', 'overhead') or light == 'blackout': add_haze(0.012 if light != 'blackout' else 0.006, color=(0.6, 0.75, 0.9) if light != 'blackout' else (0.3, 0.6, 0.8))
    if post: add_post(bpy.context.scene, bloom=0.7 if light == 'blackout' else 0.5, vignette=0.45 if light == 'blackout' else 0.3)


def _grade_mat(m, sat=0.7, val=0.7):
    """Scale saturation/value of every colour socket in a material (keeps hue)."""
    import colorsys
    if not m or not m.use_nodes: return
    for n in m.node_tree.nodes:
        if n.type == 'EMISSION': continue
        for i in n.inputs:
            if i.type == 'RGBA' and not i.is_linked:
                r, g, b, a = i.default_value; h, l, sv = colorsys.rgb_to_hsv(r, g, b)
                i.default_value = (*colorsys.hsv_to_rgb(h, sv * sat, l * val), a)

def uneasy_grade(chars=None):
    """v17 mood 'uneasy' (yaml: mood: uneasy, e.g. s06 DORIS): the store behind the speaker goes ~30% darker and
    less saturated, lamps behind her drop to half, so the face is the brightest, warmest thing in frame."""
    for m in bpy.data.materials:
        if m.name.startswith(('prod', 'endcap', 'red', 'pennant', 'price_rail', 'label', 'shelf_board', 'trim')): _grade_mat(m, 0.65, 0.7)
    ys = [o.location.y for o in (chars or {}).values() if o is not None]
    yc = max(ys) if ys else 3.0
    for L in _STATE.get('lamps', []):
        if L.location.y > yc + 0.5: L.data.energy *= 0.5

def roll_can(start, f0, f1, direction=(-1.0, 0.0), dist=1.2, r=0.083, h=0.18, color=(0.9, 0.22, 0.27)):
    """v18d: a soda can that drops at frame f0 near `start` (x, y) and rolls `dist` m along `direction` until f1
    (ease-out, spins by the distance rolled, one small bounce at the drop). Parked out of view before f0. yaml prop:
    {item: can_roll, from_u: 0.6, dir: [-1, 0], dist: 1.2} -> shot.py calls roll_can(hero xy + 0.3 m forward, ...)."""
    g = Geo(); g.cyl('can', toon_mat('can_red', color), (0, 0, 0), r, h, segs=14, axis='X')
    g.cyl('can_lid', toon_mat('can_lid', (0.75, 0.77, 0.8)), (h / 2 + 0.002, 0, 0), r * 0.9, 0.006, segs=14, axis='X')
    can = bpy.data.objects.new('can_roll', None); bpy.context.scene.collection.objects.link(can)
    for o in g.emit(_coll('set_props'), 'can_').values(): o.parent = can
    d = Vector((direction[0], direction[1], 0)).normalized(); s0 = Vector((start[0], start[1], r))
    can.rotation_euler = (0, 0, math.atan2(d.y, d.x) + math.pi / 2)   # local X (can axis) across the roll direction
    can.location = (s0.x, s0.y, -5.0); can.keyframe_insert('location', frame=max(1, f0 - 1))
    n = max(2, f1 - f0)
    for k in range(n + 1):
        t = k / n; e = 1 - (1 - t) ** 2.2; pos = s0 + d * dist * e
        if k < n * 0.15: pos.z = r + 0.08 * math.sin(math.pi * k / max(1, n * 0.15))   # drop bounce
        can.location = pos; can.keyframe_insert('location', frame=f0 + k)
        can.rotation_euler[0] = -dist * e / r; can.keyframe_insert('rotation_euler', index=0, frame=f0 + k)
    return can

def set_rain(f0, f1, speed=9.0):
    """Rain streaks fall continuously outside (cycled every ~0.7 s); call once per shot with its frame range."""
    rain = _STATE.get('rain') or bpy.data.objects.get('rain')
    if rain is None: return
    fps = bpy.context.scene.render.fps or 30
    period = max(2, int(fps * 0.7))
    f = f0
    while f <= f1:
        rain.location.z = 0.0; rain.keyframe_insert('location', index=2, frame=f)
        rain.location.z = -speed * period / fps; rain.keyframe_insert('location', index=2, frame=f + period - 1)
        f += period
    if rain.animation_data:
        for fc in rain.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
