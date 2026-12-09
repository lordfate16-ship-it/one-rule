# Characters + props for ONE RULE / AISLE 9 (Blender 4.2, toon).  Owner: King.  v8.0 (walk: posed arms hang + swing; push_talk no arm-through-chest; living arms: talk gestures + stock shelf work, DORIS mouth gain; push_talk lowers the near arm; VINCE back details; animate: push/push_talk, torso shares big head turns, loud VINCE suit)
# animate(root, t, mouth=0, walk=0, look=0, state='idle'): call every frame. breath, auto-blink, mouth 0..1,
#   walk = gait phase 0..1 (0 = neutral), look = head turn in degrees on top of the pose, state: idle|talk|walk|run|scared|still
# make_char(who, pose='stand', face='neutral', loc=(0,0,0), rot=0, dark=False) -> root Empty
#   who : hero | cashier (DORIS) | stranger (VINCE) | kid (PIP)
#   pose: stand | crouch | hide | run | look_back | phone | sit
#   face: neutral | scared | shocked
#   loc : (x,y,z) or the name of an Empty placed by set_supermarket.build(); rot: degrees around Z (0 = facing -Y)
# make_cart(loc, rot=0, dark=False, spin_wheel=False) -> root Empty  (VINCE's shopping cart, the squeaky wheel)
# Style: big head (~40% of height), huge round eyes, simple tube limbs, flat toon colours via toon.toon_mat.
import bpy, math
from toon import toon_mat

R = math.radians

# ---------- palette (lit colours; dark mode multiplies by DK) ----------
SKIN = {'hero': (1.0, 0.76, 0.56), 'cashier': (0.97, 0.72, 0.6), 'stranger': (0.84, 0.6, 0.44), 'kid': (0.66, 0.44, 0.3)}
LOOK = {
    'hero':     dict(top=(1.0, 0.74, 0.06), legs=(0.22, 0.26, 0.4), shoe=(0.12, 0.12, 0.14), hat=(0.86, 0.1, 0.1), hair=None),
    'cashier':  dict(top=(0.15, 0.55, 0.55), legs=(0.3, 0.28, 0.32), shoe=(0.2, 0.15, 0.12), hat=None, hair=(0.78, 0.78, 0.8)),
    'stranger': dict(top=(0.1, 0.2, 0.72), legs=(0.03, 0.04, 0.16), shoe=(0.06, 0.05, 0.05), hat=None, hair=(0.1, 0.07, 0.05)),
    'kid':      dict(top=(0.95, 0.42, 0.08), legs=(0.25, 0.35, 0.65), shoe=(0.85, 0.15, 0.2), hat=None, hair=(0.12, 0.08, 0.05)),
}
SCALE = {'hero': 1.0, 'cashier': 0.88, 'stranger': 1.08, 'kid': 0.62}
DK = 0.45

def _m(name, col, dark, **kw):
    c = tuple(x * DK for x in col) if dark else col
    if dark: kw.setdefault('shadow', 0.05)
    return toon_mat(f'{name}{"_d" if dark else ""}', c, **kw)

def _add(o, parent, mat):
    o.parent = parent
    if mat: o.data.materials.append(mat)
    return o

def _sph(parent, loc, r, mat, sc=(1, 1, 1), name='s'):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=24, ring_count=12)
    o = bpy.context.object; o.name = name; o.scale = sc; bpy.ops.object.shade_smooth(); return _add(o, parent, mat)

def _cyl(parent, loc, r, d, mat, rot=(0, 0, 0), name='c', verts=16):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=d, rotation=rot, vertices=verts)
    o = bpy.context.object; o.name = name; bpy.ops.object.shade_smooth(); return _add(o, parent, mat)

def _box(parent, loc, size, mat, rot=(0, 0, 0), name='b'):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = tuple(s / 2 for s in size); return _add(o, parent, mat)

def _limb(parent, a, b, r, mat, name):
    """tube from point a to point b (local coords)"""
    ax, ay, az = a; bx, by, bz = b
    dx, dy, dz = bx - ax, by - ay, bz - az
    L = math.sqrt(dx * dx + dy * dy + dz * dz) or 1e-4
    rot = (math.acos(max(-1, min(1, dz / L))), 0, math.atan2(dx, -dy) if (dx or dy) else 0)
    # cylinder axis is Z; rotate X by tilt, then Z by heading
    o = _cyl(parent, ((ax + bx) / 2, (ay + by) / 2, (az + bz) / 2), r, L, mat, name=name)
    o.rotation_mode = 'XYZ'; o.rotation_euler = (rot[0], 0, rot[2])
    _sph(parent, b, r * 1.05, mat, name=name + '_end')
    return o

def _resolve(loc):
    if isinstance(loc, str):
        e = bpy.data.objects.get(loc)
        if e is None: raise KeyError(f'no location Empty named {loc}')
        return tuple(e.matrix_world.translation)
    return tuple(loc)

# pose table: hip height, torso lean (deg fwd), head turn (deg), arm targets, leg targets (local, unscaled, facing -Y)
POSES = {
    'stand':     dict(hip=0.62, lean=0,  turn=0,   arms=[(-0.32, -0.02, 0.62), (0.32, -0.02, 0.62)],  legs=[(-0.11, 0, 0.0), (0.11, 0, 0.0)]),
    'crouch':    dict(hip=0.36, lean=25, turn=0,   arms=[(-0.25, -0.3, 0.42), (0.25, -0.3, 0.42)],    legs=[(-0.16, -0.25, 0.0), (0.16, -0.25, 0.0)]),
    'hide':      dict(hip=0.3,  lean=35, turn=-30, arms=[(-0.12, -0.25, 0.78), (0.12, -0.25, 0.78)],  legs=[(-0.18, -0.22, 0.0), (0.18, -0.22, 0.0)]),
    'run':       dict(hip=0.6,  lean=18, turn=0,   arms=[(-0.3, -0.35, 0.85), (0.3, 0.3, 0.55)],      legs=[(-0.11, -0.35, 0.12), (0.11, 0.3, 0.05)]),
    'look_back': dict(hip=0.62, lean=0,  turn=75, arms=[(-0.32, 0.0, 0.62), (0.3, -0.1, 0.66)],      legs=[(-0.11, 0, 0.0), (0.11, 0, 0.0)]),
    'phone':     dict(hip=0.62, lean=8,  turn=0,   arms=[(-0.32, -0.02, 0.62), (0.08, -0.32, 0.98)],  legs=[(-0.11, 0, 0.0), (0.11, 0, 0.0)]),
    'stock':     dict(hip=0.62, lean=6,  turn=-25, arms=[(-0.3, -0.12, 0.66), (0.24, -0.45, 1.12)],  legs=[(-0.12, 0.02, 0.0), (0.12, -0.06, 0.0)]),
    'phone2':    dict(hip=0.62, lean=10, turn=0,   arms=[(-0.07, -0.36, 0.92), (0.07, -0.36, 0.92)],  legs=[(-0.11, 0, 0.0), (0.11, 0, 0.0)]),
    'sit':       dict(hip=0.12, lean=5,  turn=0,   arms=[(-0.3, -0.25, 0.22), (0.3, -0.25, 0.22)],    legs=[(-0.13, -0.55, 0.06), (0.13, -0.55, 0.06)]),
}
FACES = {  # pupil r, eye openness, mouth (w, h), brow (inner lift, outer lift, tilt deg), lid (0 open .. 0.6 half-closed)
    'neutral': (0.062, 1.0,  (0.85, 0.16), (0.0, 0.0, 0),    0.0),
    'scared':  (0.048, 1.15, (0.7, 0.9),  (0.06, -0.01, 18), 0.0),
    'shocked': (0.036, 1.3,  (0.9, 1.5),  (0.09, 0.07, 6),   0.0),
    'calm':    (0.052, 0.95, (1.0, 0.1), (-0.02, -0.02, 0), 0.55),   # DORIS: too calm, half-lidded
    'smug':    (0.062, 1.0,  (1.1, 0.25), (-0.04, 0.03, -18), 0.0),   # VINCE: arrogant (no lids: low lids poked through his hair)
    'happy':   (0.062, 1.0,  (1.1, 0.5),  (0.02, 0.02, 0),   0.0),
}

def make_char(who, pose='stand', face='neutral', loc=(0, 0, 0), rot=0, dark=False, name=None, glasses=True, gaze=(0, 0)):
    # gaze: (x, z) in -1..1, where the pupils look (x>0 = character's left/screen right when facing camera, z>0 = up)
    who = {'doris': 'cashier', 'vince': 'stranger', 'pip': 'kid', 'red': 'hero'}.get(who.lower(), who.lower())
    lk, P = LOOK[who], POSES.get(pose, POSES['stand'])
    pr, open_, mouth, brow, lid = FACES.get(face, FACES['neutral'])
    s = SCALE[who]
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=_resolve(loc))
    root = bpy.context.object; root.name = name or f'char_{who}'
    root.rotation_euler = (0, 0, R(rot)); root.scale = (s, s, s)
    skin = _m(f'{who}_skin', SKIN[who], dark, **({} if dark else {'shadow': 0.78}))  # soft face shading: no hard 'mask' band
    top, legs, shoe = (_m(f'{who}_{k}', c, dark) for k, c in (('top', lk['top']), ('legs', lk['legs']), ('shoe', lk['shoe'])))
    white = toon_mat('eye_white' + ('_d' + ('c' if who == 'cashier' else '') if dark else ''), (1, 1, 1) if not dark else (0.7, 0.75, 0.95), emit=1.1 if not dark else (0.6 if who == 'cashier' else 0.0))  # in the dark only DORIS's eyes catch light (clue)
    shine = toon_mat('eye_shine', (1, 1, 1), emit=2.5)
    black = toon_mat('eye_black', (0.02, 0.02, 0.03))

    hip = P['hip']; lean = R(P['lean'])
    # torso pivot group so lean tilts torso+head+arms together
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, hip)); up = bpy.context.object; up.name = root.name + '_upper'
    up.parent = root; up.location = (0, 0, hip); up.rotation_euler = (-lean, 0, 0)
    # legs (from hips to feet, in root space)
    for i, (fx, fy, fz) in enumerate(P['legs']):
        hx = -0.11 if i == 0 else 0.11
        _before = set(root.children)
        _limb(root, (hx, 0, hip), (fx, fy, fz + 0.07), 0.085, legs, f'{root.name}_leg{i}')
        _sph(root, (fx, fy - 0.07, fz + 0.06), 0.1, shoe, (0.85, 1.45, 0.62), f'{root.name}_shoe{i}')
        _sph(root, (fx, fy - 0.07, fz + 0.025), 0.1, _m('sole', (0.92, 0.92, 0.9), dark), (0.88, 1.5, 0.3), f'{root.name}_sole{i}')
        _pivot(root, (hx, 0, hip), [c for c in root.children if c not in _before], f'{root.name}_hipJ{i}')
    # torso
    if who == 'stranger':
        _sph(up, (0, 0, 0.36), 0.3, top, (0.82, 0.62, 1.38), 'torso')
        _box(up, (0, -0.21, 0.44), (0.12, 0.02, 0.3), _m('shirt', (0.95, 0.95, 0.95), dark), name='shirt')
        _box(up, (0, -0.225, 0.42), (0.075, 0.02, 0.28), _m('tie', (0.9, 0.04, 0.06), dark), name='tie')
        lap = _m('lapel', (0.06, 0.12, 0.45), dark)
        for e in (-1, 1):   # loud electric-blue suit: dark lapels + a red pocket square
            b = _box(up, (e * 0.09, -0.218, 0.47), (0.06, 0.02, 0.26), lap, name='lapel'); b.rotation_euler = (0, R(e * 18), 0)
        _box(up, (0.15, -0.222, 0.47), (0.07, 0.02, 0.04), _m('psquare', (0.9, 0.04, 0.06), dark), name='psquare')
        # v7.6 readable from BEHIND too (s05 is mostly his back): white shirt collar ring, dark back seam + jacket hem
        _cyl(up, (0, 0.02, 0.79), 0.145, 0.06, _m('shirt', (0.95, 0.95, 0.95), dark), name='collar')
        _box(up, (0, 0.2, 0.16), (0.02, 0.03, 0.2), lap, name='backseam')  # back vent
        hem = _cyl(up, (0, 0.0, 0.06), 0.175, 0.05, lap, name='hem'); hem.scale = (1.0, 0.77, 1.0)
    elif who == 'cashier':
        _sph(up, (0, 0, 0.3), 0.3, top, (1.28, 0.95, 1.12), 'torso')
        _box(up, (0.1, -0.235, 0.47), (0.12, 0.02, 0.06), _m('badge', (0.95, 0.95, 0.9), dark), name='badge')
    elif who == 'kid':
        _sph(up, (0, 0, 0.3), 0.3, top, (1.0, 0.85, 1.25), 'torso')  # raincoat
    else:
        _sph(up, (0, 0, 0.33), 0.3, top, (1.0, 0.78, 1.25), 'torso')
        _box(up, (0, -0.22, 0.2), (0.3, 0.03, 0.12), _m('pocket', tuple(c * 0.8 for c in lk['top']), dark), name='pocket')
    # arms (shoulder -> hand), targets are root-space; convert roughly into upper space
    for i, (ax, ay, az) in enumerate(P['arms']):
        sx = -0.27 if i == 0 else 0.27
        _before = set(up.children)
        _limb(up, (sx, 0, 0.52), (ax, ay, az - hip), 0.07, top, f'{root.name}_arm{i}')
        hx_, hy_, hz_ = ax, ay, az - hip
        _sph(up, (hx_, hy_, hz_ - 0.03), 0.075, skin, (0.85, 0.7, 1.25), f'{root.name}_hand{i}')
        _sph(up, (hx_ + (0.06 if i == 0 else -0.06), hy_ - 0.02, hz_ + 0.0), 0.03, skin, (1, 1, 1.5), f'{root.name}_thumb{i}')
        _cyl(up, (hx_, hy_, hz_ + 0.04), 0.078, 0.05, top, name=f'{root.name}_cuff{i}')
        _pivot(up, (sx, 0, 0.52), [c for c in up.children if c not in _before], f'{root.name}_shJ{i}')
    if pose in ('phone', 'phone2'):
        hx, hy, hz = P['arms'][1] if pose == 'phone' else (0.0, P['arms'][1][1] - 0.02, P['arms'][1][2] + 0.04)
        _box(up, (hx, hy - 0.04, hz - hip + 0.05), (0.09, 0.02, 0.17), black, name='phone')
        _box(up, (hx, hy - 0.052, hz - hip + 0.05), (0.075, 0.005, 0.14), toon_mat('screen', (0.55, 0.8, 1.0), emit=3.0), name='screen')
    _cyl(up, (0, 0, 0.72), 0.11, 0.18, skin, name='neck')
    if who == 'hero':  # hoodie hood lying on the shoulders + drawstrings
        bpy.ops.mesh.primitive_torus_add(location=(0, 0.04, 0.68), major_radius=0.2, minor_radius=0.075, major_segments=32, minor_segments=10)
        t = bpy.context.object; t.name = 'hood'; t.rotation_euler = (R(-12), 0, 0); bpy.ops.object.shade_smooth(); _add(t, up, top)
        for e in (-1, 1): _limb(up, (e * 0.06, -0.2, 0.66), (e * 0.07, -0.25, 0.45), 0.012, _m('string', (0.95, 0.95, 0.92), dark), 'string')
    if pose == 'stock':  # RED holding a can up to the shelf
        hx, hy, hz = P['arms'][1]
        _cyl(up, (hx, hy - 0.05, hz - hip + 0.05), 0.055, 0.14, _m('can', (0.85, 0.2, 0.18), dark), name='can')
        _cyl(up, (hx, hy - 0.05, hz - hip + 0.05), 0.057, 0.06, _m('can_label', (0.97, 0.9, 0.6), dark), name='can_label')
        # v7.8b the can rides with the hand (it used to stay frozen in the air when the arm animated)
        sj = bpy.data.objects.get(f'{root.name}_shJ1')
        if sj:
            for c in [c for c in up.children if c.name.split('.')[0] in ('can', 'can_label')]:
                c.parent = sj; c.location = (c.location[0] - sj.location[0], c.location[1] - sj.location[1], c.location[2] - sj.location[2])
    # head group (turnable)
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0)); hd = bpy.context.object; hd.name = root.name + '_head'
    hd.parent = up; hd.location = (0, 0, 0.98); hd.rotation_euler = (0, 0, R(P['turn']))
    _sph(hd, (0, 0, 0), 0.36, skin, name='head')
    for ex in (-1, 1):
        e = _sph(hd, (ex * 0.132, -0.28, -0.025), 0.115, white, (0.92, 0.5, 1.05 * open_), 'eye'); e.rotation_euler = (0, 0, R(ex * 22))  # follow head curve: no 'eyes on stalks' in profile
        gx, gz = gaze[0] * 0.045, gaze[1] * 0.04
        _sph(hd, (ex * 0.12 + gx, -0.342 + abs(gx) * 0.3, -0.045 + gz), pr, black, (1, 0.5, 1), 'pupil')
        _sph(hd, (ex * 0.12 + gx + pr * 0.4, -0.36 + abs(gx) * 0.3, -0.045 + gz + pr * 0.45), pr * 0.32, shine, name='shine')
    mw, mh = mouth
    _sph(hd, (0, -0.33, -0.18), 0.045, black, (mw, 0.4, mh), 'mouth')
    if mh >= 0.8:  # open mouth gets a tongue so it reads as a mouth, not a hole
        _sph(hd, (0, -0.335, -0.18 - 0.03 * mh), 0.03, toon_mat('tongue', (0.85, 0.3, 0.35)), (mw * 0.9, 0.3, 0.5), 'tongue')
    # eyebrows: thick dark capsules; expression = lift + tilt (inner end up = worried)
    bcol = _m(f'{who}_brow', (lk['hair'] or (0.25, 0.15, 0.08)) if who != 'cashier' else (0.55, 0.55, 0.58), dark)
    bi, bo, bt = brow
    for ex in (-1, 1):
        z = 0.025 + 0.12 * 1.1 * open_ + (bi + bo) / 2
        bsc = (1.2, 0.28, 0.24) if who == 'cashier' else (1.3, 0.3, 0.36)  # DORIS: thin grey brows
        b = _sph(hd, (ex * 0.14, -0.33, z), 0.06, bcol, bsc, 'brow')
        b.rotation_mode = 'ZYX'; b.rotation_euler = (0, R(ex * bt), R(ex * 24))
    if lid > 0:  # skin-coloured upper eyelids for half-closed eyes
        for ex in (-1, 1):
            h = 0.12 * 1.1 * open_
            _sph(hd, (ex * 0.135, -0.295, -0.03 + 2 * h * (1 - lid)), 0.122, skin, (1.04, 0.54, 1.1 * open_), 'lid')
    if who == 'hero':  # red beanie with fold + little top nub
        _sph(hd, (0, 0.06, 0.27), 0.365, _m('hat', lk['hat'], dark), (1, 1, 0.66), 'hat')
        bpy.ops.mesh.primitive_torus_add(location=(0, 0.05, 0.25), major_radius=0.31, minor_radius=0.05, major_segments=32, minor_segments=8)
        t = bpy.context.object; t.name = 'hatfold'; t.rotation_euler = (R(-8), 0, 0); bpy.ops.object.shade_smooth(); _add(t, hd, _m('hatfold', tuple(c * 0.8 for c in lk['hat']), dark))
        _sph(hd, (0, 0.06, 0.52), 0.05, _m('hat', lk['hat'], dark), name='nub')
    elif who == 'cashier':  # grey bun + glasses + chain
        hair = _m('hair_c', lk['hair'], dark)
        _sph(hd, (0, 0.12, 0.12), 0.35, hair, (1.04, 0.9, 0.82), 'hair')
        _sph(hd, (0, 0.26, 0.34), 0.14, hair, name='bun')
        glass = toon_mat('glass' + ('_d' if dark else ''), (0.62, 0.78, 0.84) if not dark else (0.2, 0.25, 0.35))
        frame = _m('gframe', (0.35, 0.22, 0.12), dark)
        if glasses is True:  # thin round frames; lens tinted so eyes + lids still read through
            for ex in (-1, 1):
                _cyl(hd, (ex * 0.135, -0.372, -0.03), 0.095, 0.008, glass, (R(90), 0, 0), 'lens', verts=24)
                bpy.context.object.hide_render = True   # Nima/Sina #724: no opaque lens, the staring eyes must read (rims + glint stay)
                bpy.ops.mesh.primitive_torus_add(location=(ex * 0.135, -0.376, -0.03), major_radius=0.095, minor_radius=0.009, major_segments=32, minor_segments=6)
                t = bpy.context.object; t.name = 'rim'; t.rotation_euler = (R(90), 0, 0); _add(t, hd, frame)
            _limb(hd, (-0.04, -0.38, -0.02), (0.04, -0.38, -0.02), 0.008, frame, 'bridge')
        elif glasses == 'hand':  # F2: glasses held low in her right hand, folded
            hx, hy, hz = P['arms'][1]
            for k in (-1, 1):
                _cyl(up, (hx + k * 0.05, hy - 0.06, hz - hip + 0.06), 0.045, 0.006, glass, (R(90), 0, 0), 'lens_h', verts=20)
            _limb(up, (hx - 0.05, hy - 0.065, hz - hip + 0.06), (hx + 0.05, hy - 0.065, hz - hip + 0.06), 0.006, frame, 'bridge_h')
    elif who == 'stranger':  # slicked hair, side part
        _sph(hd, (0, 0.05, 0.06), 0.376, _m('hair_v', lk['hair'], dark), (1.0, 0.98, 0.96), 'hair')
    elif who == 'kid':  # raincoat hood down + bangs; holds a rabbit (hand 0)
        _sph(hd, (0, -0.05, 0.2), 0.3, _m('hair_k', lk['hair'], dark), (1.0, 0.9, 0.55), 'bangs')
        _sph(hd, (0, 0.08, 0.1), 0.4, top, (1.02, 1.0, 0.92), 'hood')
        hx, hy, hz = P['arms'][0]
        rab = _m('rabbit', (0.85, 0.82, 0.78), dark)
        _sph(up, (hx, hy - 0.08, hz - hip - 0.1), 0.09, rab, name='rabbit')
        for e in (-1, 1): _sph(up, (hx + e * 0.03, hy - 0.08, hz - hip + 0.02), 0.025, rab, (1, 1, 3), 'ear')
    # v7: remember what animate() needs (object names + rest values)
    root['k_up'] = up.name; root['k_head'] = hd.name; root['k_upz'] = up.location.z; root['k_uprx'] = up.rotation_euler.x; root['k_uprz'] = up.rotation_euler.z; root['k_turn'] = hd.rotation_euler.z
    root['k_who'] = who; root['k_pose'] = pose
    root['k_mgain'] = 1.6 if who == 'cashier' else 1.0   # DORIS's calm mouth is tiny: open it more per audio unit
    root['k_blink'] = ','.join(c.name for c in hd.children if c.name.split('.')[0] in ('eye', 'pupil', 'shine', 'lid'))
    root['k_mouth'] = ','.join(c.name for c in hd.children if c.name.split('.')[0] in ('mouth', 'tongue'))
    root['k_legs'] = ','.join(c.name for c in root.children if '_hipJ' in c.name)
    root['k_arms'] = ','.join(c.name for c in up.children if '_shJ' in c.name)
    for c in hd.children:
        if c.name.split('.')[0] in ('eye', 'pupil', 'shine', 'lid', 'mouth', 'tongue'):
            c['k_sc'] = tuple(c.scale); c['k_z'] = c.location.z
    return root

def _pivot(parent, p, objs, name):
    """joint Empty at p (parent space); objs keep their place but now swing with the joint"""
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0)); j = bpy.context.object; j.name = name
    j.parent = parent; j.location = p; j.empty_display_size = 0.05
    for o in objs:
        o.parent = j; o.location = (o.location[0] - p[0], o.location[1] - p[1], o.location[2] - p[2])
    return j

def _blink_amt(t, seed):
    """0 = open, 1 = shut. a 0.15 s blink every ~3-5 s, per-character offset"""
    per = 3.0 + (seed % 7) * 0.3; off = (seed % 13) * 0.23
    x = (t + off) % per; d = 0.15
    return max(0.0, 1.0 - abs(x - d / 2) / (d / 2)) if x < d else 0.0

def animate(root, t, mouth=0.0, walk=0.0, look=0.0, state='idle'):
    ob = bpy.data.objects.get
    up, hd = ob(root.get('k_up', '')), ob(root.get('k_head', ''))
    if not up or not hd: return
    if state == 'frozen': state = 'still'   # Nima's yaml name for 'does not even blink'
    seed = sum(map(ord, root.name))
    mouth = max(0.0, min(1.0, float(mouth) * root.get('k_mgain', 1.0)))
    # breathing (scared = fast + shallow, still = almost nothing; DORIS never breaks the rule)
    rate, amp = {'scared': (1.6, 0.012), 'run': (2.2, 0.018), 'still': (0.25, 0.003)}.get(state, (0.3, 0.008))
    gait = walk > 1e-4 or state in ('walk', 'run')
    swing = R(45 if state == 'run' else 26)
    ph = 2 * math.pi * walk
    bob = (0.03 if state == 'run' else 0.02) * abs(math.sin(ph)) if gait else 0.0
    up.location.z = root['k_upz'] + amp * math.sin(2 * math.pi * rate * t + seed) + bob
    # head: turn + a tiny nod while talking + idle drift
    drift = 0.0 if state == 'still' else R(1.5) * math.sin(0.7 * t + seed)
    # v7.5: a head turn past 60 deg is shared with the torso (half of the extra), so look=110 reads as a natural shoulder turn
    look = float(look); tw = math.copysign(max(0.0, abs(look) - 60) * 0.5, look)
    up.rotation_euler.z = root.get('k_uprz', 0.0) + R(tw)
    hd.rotation_euler.z = root['k_turn'] + R(look - tw) + drift
    hd.rotation_euler.x = -R(5) * mouth
    # v7.4 'push': both arms up and forward on the door, torso leaning in, braced legs, a shove every ~0.6 s
    # 'push_talk' = both hands stay on the door while he talks/looks back (soft shoves)
    push = state in ('push', 'push_talk')
    shove = (max(0.0, math.sin(2 * math.pi * t / 0.6)) ** 2) * (0.3 if state == 'push_talk' else 1.0) if push else 0.0
    up.rotation_euler.x = root.get('k_uprx', 0.0) + ((R(10) + R(6) * shove) if push else 0.0)
    if push: up.location.z -= 0.03
    # legs + arms (opposite phase)
    for i, n in enumerate(filter(None, root.get('k_legs', '').split(','))):
        j = ob(n)
        if j: j.rotation_euler.x = (R(18) if i == 0 else -R(10)) if push else (swing * math.sin(ph + i * math.pi) if gait else 0.0)
    for i, n in enumerate(filter(None, root.get('k_arms', '').split(','))):
        j = ob(n)
        if not j: continue
        if push:  # -X = hand forward (-Y); hands meet a little toward the middle
            j.rotation_euler.x = -R(78) - R(14) * shove
            # push_talk: the arm on the side he looks toward (camera side) drops ~10 cm on the bar so the tie reads
            near = state == 'push_talk' and abs(look) > 20 and (i == 1) == (look > 0)
            j.rotation_euler.z = (R(8) if i == 0 else -R(8))
            if near:  # Nima (Sina #732): camera-side hand leaves the bar - open-palm protest gesture out at the side, never across the chest
                j.rotation_euler.x = -R(48) + R(6) * math.sin(2 * math.pi * t / 0.9)
                j.rotation_euler.z = (-R(38) if i == 0 else R(38))
            j.rotation_euler.z -= R(tw)   # cancel the torso twist so both hands stay planted on the door
        else:
            j.rotation_euler.z = 0.0
            if gait:
                # v8.0 walking in a posed body (e.g. pose 'run' + walk): first let the posed arm hang, then swing it at the side
                rest = 0.0
                Pp = POSES.get(root.get('k_pose', 'stand'))
                if Pp and state != 'run':
                    ax, ay, az = Pp['arms'][i]; vy, vz = ay, az - Pp['hip'] - 0.52
                    rest = math.atan2(-vy, -vz)   # >0 = posed forward of straight down
                j.rotation_euler.x = rest - 0.7 * swing * math.sin(ph + i * math.pi); continue
            if state == 'still': j.rotation_euler.x = 0.0; continue
            a = R(2) * math.sin(0.9 * t + i); zz = 0.0
            # v7.8 no mannequin arms: talking = small hand gestures that follow the voice, never two arms in sync
            if state == 'talk':
                a += -R(9) * mouth * (1.0 if i == 1 else 0.45) + R(4) * math.sin(2.3 * t + 1.7 * i + seed)
                zz += R(4) * math.sin(1.3 * t + i)
            # 'stock' pose: the raised hand keeps working the shelf (reach in, set the can, pull back ~every 1.4 s)
            if root.get('k_pose') == 'stock' and i == 1:
                c = math.sin(math.pi * ((t + seed * 0.1) % 1.4) / 1.4) ** 2
                a += -R(12) * c; zz += R(7) * math.sin(2 * math.pi * t / 1.4)
            j.rotation_euler.x = a; j.rotation_euler.z = zz
    # blink (not for state 'still')
    b = 0.0 if state == 'still' else _blink_amt(t, seed)
    for n in filter(None, root.get('k_blink', '').split(',')):
        o = ob(n)
        if o and 'k_sc' in o:
            sx, sy, sz = o['k_sc']; o.scale = (sx, sy, sz * max(0.08, 1 - b))
    # mouth: lerp from the face's rest shape to a wide-open talking shape
    for n in filter(None, root.get('k_mouth', '').split(',')):
        o = ob(n)
        if o and 'k_sc' in o:
            sx, sy, sz = o['k_sc']
            if o.name.startswith('tongue'):
                o.hide_render = mouth < 0.35 and sz < 0.45
            else:
                o.scale = (sx * (1 - 0.2 * mouth), sy, sz * (1 - mouth) + 1.35 * mouth)
                o.location.z = o['k_z'] - 0.02 * mouth

def make_cart(loc=(0, 0, 0), rot=0, dark=False, spin_wheel=False, name='cart'):
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=_resolve(loc)); root = bpy.context.object; root.name = name
    root.rotation_euler = (0, 0, R(rot))
    metal = _m('cart_metal', (0.75, 0.78, 0.82), dark); red = _m('cart_red', (0.8, 0.12, 0.12), dark); blk = toon_mat('eye_black', (0.02, 0.02, 0.03))
    W, L, Z = 0.55, 0.85, 0.55
    for x in (-W / 2, W / 2):  # basket side rails
        for z in (Z, Z + 0.4): _cyl(root, (x, 0, z), 0.012, L, metal, (R(90), 0, 0), 'rail')
    for y in (-L / 2, L / 2):
        for z in (Z, Z + 0.4): _cyl(root, (0, y, z), 0.012, W, metal, (0, R(90), 0), 'rail')
    for x in (-W / 2, 0, W / 2):
        for y in (-L / 2, L / 2): _cyl(root, (x, y, Z + 0.2), 0.01, 0.4, metal, name='post')
    _box(root, (0, 0, Z - 0.01), (W, L, 0.02), metal, name='floor')
    _cyl(root, (0, L / 2 + 0.12, Z + 0.55), 0.025, W + 0.05, red, (0, R(90), 0), 'handle')
    for x in (-W / 2, W / 2): _limb(root, (x, L / 2, Z + 0.4), (x, L / 2 + 0.12, Z + 0.55), 0.012, metal, 'hbar')
    wheels = []
    for x in (-W / 2 + 0.05, W / 2 - 0.05):
        for y in (-L / 2 + 0.05, L / 2 - 0.05):
            _cyl(root, (x, y, Z / 2 + 0.05), 0.012, Z - 0.1, metal, name='leg')
            w = _cyl(root, (x, y, 0.06), 0.06, 0.035, blk, (0, R(90), 0), 'wheel'); wheels.append(w)
    for k, (x, y, c) in enumerate([(-0.1, -0.1, (0.9, 0.3, 0.2)), (0.12, 0.05, (0.2, 0.55, 0.9)), (0.0, 0.25, (0.95, 0.8, 0.2))]):
        _box(root, (x, y, Z + 0.13), (0.2, 0.15, 0.24), _m(f'cartitem{k}', c, dark), (0, 0, R(15 * k)), 'item')
    if spin_wheel:  # front-left wheel keeps turning on its own (squeak cue); 1 turn per 24 frames
        w = wheels[0]; w.rotation_mode = 'XYZ'
        sc = bpy.context.scene
        w.keyframe_insert('rotation_euler', index=0, frame=sc.frame_start)
        w.rotation_euler[0] += math.tau * max(1, (sc.frame_end - sc.frame_start) / 24)
        w.keyframe_insert('rotation_euler', index=0, frame=sc.frame_end)
        for fc in (w.animation_data.action.fcurves if w.animation_data else []):
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    return root


def make_arm(loc=(0, 0, 0), rot=0, reach=1.6, dark=True, name='stocker_arm', thick=1.8, glow=0.5):
    """THE STOCKER: one long pale arm reaching out between shelves, long thin fingers. Never show more than this.
    root at the shoulder (put it inside a shelf gap); arm extends along local -Y by `reach` metres, slightly drooping."""
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=_resolve(loc)); root = bpy.context.object; root.name = name
    root.rotation_euler = (0, 0, R(rot))
    # in the dark the arm is the ONLY half-lit thing in frame: faint cold self-glow so it reads at distance
    pale = toon_mat('stocker' + ('_d' if dark else ''), (0.78, 0.84, 0.92), shadow=0.05 if dark else 0.45, emit=glow if dark else 0.0)
    T = thick
    elbow = (0.03, -reach * 0.55, -0.08); wrist = (0.0, -reach, -0.22)
    _limb(root, (0, 0, 0), elbow, 0.045 * T, pale, 'upper')
    _limb(root, elbow, wrist, 0.035 * T, pale, 'fore')
    _sph(root, (wrist[0], wrist[1] - 0.06, wrist[2]), 0.05 * T, pale, (1.1, 1.4, 0.5), 'palm')
    for k, fx in enumerate((-0.05, -0.017, 0.017, 0.05)):  # four long fingers, curled down at the tips
        base = (fx, wrist[1] - 0.1, wrist[2]); mid = (fx * 1.4, wrist[1] - 0.32, wrist[2] - 0.03); tip = (fx * 1.5, wrist[1] - 0.42, wrist[2] - 0.13)
        _limb(root, base, mid, 0.011 * T, pale, f'f{k}a'); _limb(root, mid, tip, 0.009 * T, pale, f'f{k}b')
    _limb(root, (-0.06, wrist[1] - 0.05, wrist[2]), (-0.14, wrist[1] - 0.2, wrist[2] - 0.05), 0.011 * T, pale, 'thumb')
    return root
