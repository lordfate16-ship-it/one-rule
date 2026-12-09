# Render one chunk of one shot from a YAML script. blender -b -P scenes/shot.py -- <yaml> <shot_id> <f0> <f1> <outdir>
import bpy, sys, os, math, random, importlib, time
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'lib'))
import yaml
from mathutils import Vector, Euler
from toon import outline, hull_outline, join_static
a = sys.argv[sys.argv.index('--') + 1:]
ypath, sid, f0, f1, outdir = a[0], a[1], int(a[2]), int(a[3]), a[4]
RFPS = int(os.environ.get('RFPS', 15))
S = yaml.safe_load(open(ypath)); shot = next(s for s in S['shots'] if s['id'] == sid)
ARMS = []   # stocker arms with reach_keys, animated per frame
light = shot.get('light', 'normal'); dark = light == 'blackout'
import toon; toon.SHADOW = 0.05 if dark else float(os.environ.get("SHADOW", 0.25))   # Mohsen/Sina #691: deeper toon shadow band
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT'; sc.eevee.taa_render_samples = int(os.environ.get('SAMPLES', 16))
sc.render.resolution_x, sc.render.resolution_y = int(os.environ.get('RW', 720)), int(os.environ.get('RH', 1280))
sc.view_settings.view_transform = 'Standard'; sc.render.fps = RFPS
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.01, 0.012, 0.03, 1)
try: setm = importlib.import_module('set_supermarket')
except Exception: setm = importlib.import_module('set_basic')
try: chm = importlib.import_module('chars')
except Exception: chm = importlib.import_module('chars_basic')
fallback_ch = importlib.import_module('chars_basic')
MOHSEN = hasattr(setm, 'set_light_state')
if MOHSEN:
    info = setm.build(dark=dark); lampm = None
    locs = {k: bpy.data.objects[k] for k in setm.LOCS if k in bpy.data.objects}
    SLOT = {
        'checkout': {'cashier': ((-1.0, 3.35, 0), 0.0), 'hero': ((-1.35, 1.7, 0), math.pi), 'stranger': ((0.1, 2.0, 0), math.pi * 0.72)},
        'entrance': {'stranger': ((-6.5, 1.4, 0), math.pi), 'hero': ((-5.6, 1.8, 0), math.pi)},
        'aisle2': {'stranger': ((-2.0, 6.8, 0), math.pi), 'hero': ((-2.0, 4.6, 0), 0.0)},
        'aisle3': {'hero': ((2.0, 6.0, 0), 0.0), 'stranger': ((2.0, 9.0, 0), math.pi)},
    }
    CART = {'checkout': (0.9, 2.3, 0), 'entrance': (-5.2, 2.2, 0)}
    TGT = {'aisle3': ((2.0, 7.0, 1.3), (0, -1, 0)), 'aisle1': ((-6.0, 7.0, 1.3), (0, -1, 0)), 'aisle2': ((-2.0, 7.0, 1.3), (0, -1, 0)),
           'checkout': ((-0.8, 2.5, 1.35), (0.85, -0.75, 0)), 'door': ((-6.5, 0.1, 1.3), (0.15, 1, 0)), 'entrance': ((-6.5, 0.9, 1.3), (0.15, 1, 0)),
           'fridge': ((-2.0, 13.4, 1.2), (0, -1, 0)), 'freezer': ((8.0, 13.6, 1.2), (0, -1, 0)), 'speaker': ((0.0, 7.5, 3.85), (0.0, -1, -1.2)),
           'ceiling_lights': ((2.0, 7.0, 3.95), (0, -1, -1.4))}
    HERO_DEF = (-1.35, 1.7, 0)
else:
    res = setm.build(dark=dark); locs, lampm = (res if isinstance(res, tuple) else (res, None))
    SLOT = {
        'checkout': {'cashier': ((-3.2, -1.85, 0), 0.0), 'hero': ((-2.6, -3.45, 0), math.pi), 'stranger': ((-1.55, -3.0, 0), math.pi * 0.8)},
        'entrance': {'stranger': ((2.25, -4.6, 0), math.pi), 'hero': ((1.4, -4.2, 0), math.pi)},
        'aisle2': {'stranger': ((0.0, 4.5, 0), math.pi), 'hero': ((0.3, 3.0, 0), 0.0)},
        'aisle3': {'hero': ((2.8, 4.0, 0), 0.0), 'stranger': ((2.8, 7.0, 0), math.pi)},
    }
    CART = {'checkout': (-1.6, -2.2, 0), 'entrance': (1.5, -3.8, 0)}
    TGT = {'aisle3': ((2.8, 3.0, 1.3), (0, -1, 0)), 'aisle1': ((-2.8, 3.0, 1.3), (0, -1, 0)), 'aisle2': ((0, 3.0, 1.3), (0, -1, 0)),
           'checkout': ((-3.0, -2.4, 1.35), (0.25, -1, 0)), 'door': ((2.25, -5.3, 1.3), (0, 1, 0)), 'entrance': ((2.25, -4.8, 1.3), (0, 1, 0)),
           'fridge': ((0, 20, 1.2), (0, -1, 0)), 'speaker': ((-0.5, -2.0, 3.85), (0.2, 1, -1.6)), 'ceiling_lights': ((0, 2.5, 3.9), (0, -1, -1.4))}
    HERO_DEF = (-2.6, -3.45, 0)
LP = {k: (Vector(o.location), o.rotation_euler.z) for k, o in locs.items()}
CH = {}
for c in shot.get('chars') or []:
    at = c.get('at', 'checkout'); who = c['who']
    pos, yaw = SLOT.get(at, {}).get(who, ((LP[at][0].x, LP[at][0].y, 0) if at in LP else HERO_DEF, 0.0))
    if c.get('pos'): pos = tuple(c['pos'])            # explicit override from yaml: pos [x, y, 0], yaw degrees
    if c.get('yaw') is not None: yaw = math.radians(c['yaw'])
    try: CH[who] = chm.make_char(who, c.get('pose', 'stand'), c.get('face', 'neutral'), pos, math.degrees(yaw) if chm.__name__ == 'chars' else yaw, dark, **({'gaze': tuple(c['gaze'])} if c.get('gaze') else {}))
    except Exception as e: print('chars fallback', e); CH[who] = fallback_ch.make_char(who, c.get('pose', 'stand'), c.get('face', 'neutral'), pos, yaw, dark)
wheels = []; WOBBLE = None
for p in shot.get('props') or []:
    if p.get('item') == 'cart':
        base = CART.get(p.get('at', 'checkout'), (0, 2, 0))
        if MOHSEN and bpy.data.objects.get('cart'):
            co = bpy.data.objects['cart']; co.location = base; co.rotation_euler.z = 0.6
            wh = [o for o in bpy.data.objects if o.name.startswith('cart_wheel')]
        else: _, wh = fallback_ch.make_cart(base, 0.6, dark)
        if p.get('spin_wheel'): wheels = wh[:1]
    if p.get('item') == 'wet_floor' and hasattr(setm, 'set_wet_floor'):
        setm.set_wet_floor(p.get('state', 'standing'))
        if p.get('offset') and bpy.data.objects.get('wet_floor'): _wf = bpy.data.objects['wet_floor']; _wf.location.x += p['offset'][0]; _wf.location.y += p['offset'][1]
        if p.get('state') == 'fallen' and p.get('animate_from_shot_start'): WOBBLE = bpy.data.objects.get('wet_floor')
    if p.get('item') == 'can_roll' and hasattr(setm, 'roll_can'):   # Mohsen v18d: the dropped can rolls away (s02)
        _NN = max(1, round(shot['dur'] * RFPS)); _h = CH.get(p.get('who', 'hero'))
        _st = (_h.location.x + 0.3 * math.sin(_h.rotation_euler.z), _h.location.y - 0.3 * math.cos(_h.rotation_euler.z)) if _h else tuple(p.get('at', (2.0, 6.0)))
        setm.roll_can(_st, int(p.get('from_u', 0.6) * _NN) + 1, _NN + 1, tuple(p.get('dir', (-1, 0))), p.get('dist', 1.2))
    if p.get('item') == 'stocker_arm' and hasattr(chm, 'make_arm'):
        _arm = chm.make_arm(tuple(p.get('loc', (0, 8, 1.3))), p.get('rot', 0), p.get('reach', 1.4), dark)
        if p.get('reach_keys') and _arm:   # [[u, fraction_out], ...]: arm slides out of the shelf gap along its own axis
            _d = Vector((0, -1, 0)); _d.rotate(_arm.rotation_euler)
            ARMS.append((_arm, _arm.location.copy(), _d, p.get('reach', 1.4) + 0.45, sorted(p['reach_keys'])))
        if dark:   # a cold sliver of light so the pale arm reads in the blackout
            al = Vector(p.get('loc', (0, 8, 1.3))); bpy.ops.object.light_add(type='SPOT', location=(al.x - 0.9 if al.x > 0 else al.x + 0.6, al.y - 1.2, al.z + 1.2)); sl = bpy.context.object
            sl.data.energy = 160; sl.data.spot_size = math.radians(22); sl.data.color = (0.75, 0.85, 1.0)
            sl.rotation_euler = (al + Vector((-0.4 if al.x > 0 else 0.5, 0, -0.1)) - sl.location).to_track_quat('-Z', 'Y').to_euler()
if dark and not MOHSEN:
    bpy.ops.object.light_add(type='POINT', location=(0, 18, 1.5)); l = bpy.context.object; l.data.energy = 900; l.data.color = (0.45, 0.7, 1.0)
    for o in bpy.data.objects:
        if o.name.startswith('lampL'): o.data.energy = 0
        if o.name == 'sun': o.data.energy = 0.05
    if lampm: lampm.node_tree.nodes['Emission'].inputs['Strength'].default_value = 0.08
if dark:
    bpy.ops.object.light_add(type='POINT', location=(HERO_DEF[0] + 0.6, HERO_DEF[1] - 0.8, 2.2)); l = bpy.context.object; l.data.energy = 70; l.data.color = (0.6, 0.65, 1.0)
if MOHSEN: setm.set_light_state('blackout' if dark else 'normal')
# ---- camera
cam_d = shot.get('cam', {}); kind = cam_d.get('shot', 'medium'); tgt = cam_d.get('target', 'aisle3'); ang = cam_d.get('angle', 'eye'); move = cam_d.get('move', 'static')
DIST = {'wide': 6.5, 'medium': 3.0, 'close': 2.6, 'xclose': 1.35, 'pov': 0.55, 'overhead': 5.0}[kind]
def subject():
    if tgt in CH:
        r = CH[tgt]; yaw = r.rotation_euler.z; F = Vector((math.sin(yaw), -math.cos(yaw), 0))
        if any(c.get('who') == tgt and c.get('pose') == 'look_back' for c in shot.get('chars') or []): F = -F
        return Vector((r.location.x, r.location.y, 1.55)), F
    if tgt == 'hero' and 'hero' not in CH: return Vector((HERO_DEF[0], HERO_DEF[1], 1.55)), Vector((0, 1, 0))
    p, f = TGT.get(tgt, TGT['aisle3']); return Vector(p), Vector(f).normalized()
P, F = subject()
if tgt == 'checkout' and kind in ('close', 'xclose') and 'cashier' in CH:
    r = CH['cashier']; P = Vector((r.location.x, r.location.y, 1.5)); F = Vector((0.2, -1, 0)).normalized()
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = {'wide': 20, 'medium': 26, 'close': 45, 'xclose': 40, 'pov': 24, 'overhead': 24}[kind]
if cam_d.get('lens'): cam.data.lens = cam_d['lens']
side = Vector((-F.y, F.x, 0)).normalized() if F.length else Vector((1, 0, 0))
random.seed(hash(sid) % 1000)
N = max(1, round(shot['dur'] * RFPS))
def cam_at(t):
    d = DIST if not (MOHSEN and tgt == 'checkout') else min(DIST, 3.4)
    if move == 'push_in': d = d * (1.3 - 0.4 * t)
    if move == 'pull_out': d = d * (0.9 + 0.4 * t)
    Ff = F.copy()
    if move in ('pan_left', 'pan_right'):
        a = math.radians((-12 if move == 'pan_left' else 12) * (t - 0.5)); Ff = Vector((F.x * math.cos(a) - F.y * math.sin(a), F.x * math.sin(a) + F.y * math.cos(a), F.z))
    c = P + Ff * d + side * (0.12 * d)
    if kind == 'pov' and 'hero' in CH:
        r = CH['hero']; yaw = r.rotation_euler.z; hf = Vector((math.sin(yaw), -math.cos(yaw), 0))
        hd = bpy.data.objects.get(r.name + '_head')
        hp = hd.matrix_world.translation.copy() if hd else Vector((r.location.x, r.location.y, 1.7))
        c = hp + hf * 0.12 + Vector((0, 0, 0.02))
        ph = next((o for o in bpy.data.objects if o.name.startswith('phone') and o.parent and o.parent.name.startswith(r.name)), None)
        look = hp + hf * 3.0 + Vector((0, 0, -0.55))   # level-ish view down the aisle; the phone + hands are a 2D overlay in post
    else:
        look = P.copy()
        if tgt not in ('speaker', 'ceiling_lights'):
            if ang == 'low': c.z = 0.55; look.z += 0.25
            elif ang == 'high': c.z = P.z + 1.3
            else: c.z = P.z + 0.05
    k = 2 * math.pi * t * shot['dur']
    if move == 'shake': c += Vector((random.uniform(-1, 1), 0, random.uniform(-1, 1))) * 0.035 * d
    if move == 'handheld': c += Vector((math.sin(k * 0.7) * 0.02, 0, math.sin(k * 1.1 + 1) * 0.015))
    if MOHSEN: c.x = max(-10.6, min(10.6, c.x)); c.y = max(0.35, min(14.6, c.y)); c.z = max(0.3, min(3.8, c.z))
    if cam_d.get('pos'): c = Vector(cam_d['pos']) + (Vector(cam_d['pos_end']) - Vector(cam_d['pos'])) * t if cam_d.get('pos_end') else Vector(cam_d['pos'])
    if cam_d.get('look'): look = Vector(cam_d['look'])
    pth = cam_d.get('path')   # [[u, [x,y,z], [lx,ly,lz]], ...] camera keys over the shot, smoothstep between keys
    if pth:
        ks = sorted(pth, key=lambda k: k[0])
        if t <= ks[0][0]: c, look = Vector(ks[0][1]), Vector(ks[0][2])
        elif t >= ks[-1][0]: c, look = Vector(ks[-1][1]), Vector(ks[-1][2])
        else:
            for a, b in zip(ks, ks[1:]):
                if a[0] <= t <= b[0]:
                    w = (t - a[0]) / max(1e-6, b[0] - a[0]); w = w * w * (3 - 2 * w)
                    c = Vector(a[1]).lerp(Vector(b[1]), w); look = Vector(a[2]).lerp(Vector(b[2]), w); break
    return c, look
# rain costs ~10x render time: remove it (before static meshes are joined) unless the shot asks for rain: true
if os.environ.get('NORAIN') == '1' or not shot.get('rain', False):
    for _o in [o for o in bpy.data.objects if o.name.startswith('rain')]: bpy.data.objects.remove(_o, do_unlink=True)
roll = math.radians(float(shot['cam'].get('roll', os.environ.get('DUTCH', 13)))) if ang == 'dutch' else 0.0   # per-shot cam.roll (Sina #728), default 13
bpy.context.view_layer.update()
if kind == 'pov' and 'hero' in CH:
    hd = CH['hero']   # hide the whole body: POV = RED's eyes, phone drawn in post
    def _hide(o):
        o.hide_render = True
        for ch in o.children: _hide(ch)
    if hd: _hide(hd)
if dark and 'stranger' in CH:
    c0, _ = cam_at(0.5); sp = CH['stranger'].location; away = (Vector((sp.x, sp.y, 0)) - Vector((c0.x, c0.y, 0))).normalized()
    lp = Vector((sp.x + away.x * 1.4, sp.y + away.y * 1.4, 2.0))
    bpy.ops.object.light_add(type='SPOT', location=lp); rl = bpy.context.object
    rl.data.energy = 140; rl.data.spot_size = math.radians(28); rl.data.spot_blend = 0.6; rl.data.color = (0.25, 0.95, 0.9)
    rl.rotation_euler = (Vector((sp.x, sp.y, 1.3)) - lp).to_track_quat('-Z', 'Y').to_euler()
if os.environ.get('FREESTYLE') == '1': outline(sc, float(os.environ.get("LINE", 1.8)))
else:
    st = join_static(); hull_outline([st] if st else [], 0.02)
    hull_outline([o for o in bpy.data.objects if o.type == 'MESH' and o.parent is not None], 0.012)
# ---- mood: Mohsen's set_mood (rim + key per character, Aisle-9 stutter, cascade, haze). Bloom/vignette come from Mahsa's grade in post.
c0, l0 = cam_at(0.5); cam.location = c0; cam.rotation_euler = (l0 - c0).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()
if hasattr(setm, 'set_mood') and os.environ.get('NOMOOD') != '1': setm.set_mood(shot, cam, CH, 1, N + 1, post=False)
if hasattr(setm, 'set_rain') and os.environ.get('NORAIN') != '1' and shot.get('rain', False):
    try: setm.set_rain(1, N + 1)
    except Exception as e: print('rain skipped', e)
# ---- character animation (chars.animate from King's chars v7; guarded so older chars still render)
import json as _json
try: MOUTH = _json.load(open(os.path.join(os.path.dirname(ypath), 'part1_mouth.json'))).get(sid, {})
except Exception: MOUTH = {}
ANIM = {c['who']: (c.get('anim') or {}) for c in shot.get('chars') or []}
HOME = {w: o.location.copy() for w, o in CH.items()}
def animate_chars(i):
    ts = i / RFPS; u = i / max(1, N - 1)
    for w, o in CH.items():
        an = ANIM.get(w, {}); walk = 0.0; look = 0.0
        wp = an.get('walk')              # [x0, y0, x1, y1] metres, optional 'walk_t': [u0, u1] fraction of shot
        if wp:
            u0, u1 = an.get('walk_t', [0.0, 1.0]); k = min(1.0, max(0.0, (u - u0) / max(1e-3, u1 - u0)))
            o.location.x = wp[0] + (wp[2] - wp[0]) * k; o.location.y = wp[1] + (wp[3] - wp[1]) * k
            dist = math.hypot(wp[2] - wp[0], wp[3] - wp[1]) * k; walk = (dist / float(an.get('stride', 1.1))) % 1.0
            if 0 < k < 1 and an.get('face_path', True): o.rotation_euler.z = math.atan2(-(wp[2] - wp[0]), (wp[3] - wp[1])) + math.pi
        lk = an.get('look')              # [deg0, deg1] head turn over the shot
        if lk: look = lk[0] + (lk[1] - lk[0]) * u
        kl = an.get('looks')            # keyframes [[fraction, deg], ...], linear between
        if kl:
            look = kl[0][1]
            for (ua, da), (ub, db) in zip(kl, kl[1:]):
                if ua <= u <= ub: look = da + (db - da) * (u - ua) / max(1e-3, ub - ua)
            if u > kl[-1][0]: look = kl[-1][1]
        mouth = float(MOUTH.get(w, {}).get(str(i), 0.0))
        if hasattr(chm, 'animate'):
            st = an.get('state', 'idle')
            for uu, ss in an.get('states', []):   # timeline: [[fraction_of_shot, state], ...]
                if u >= uu: st = ss
            try: chm.animate(o, ts, mouth=mouth, walk=walk, look=look, state=st)
            except TypeError: chm.animate(o, ts, mouth=mouth, walk=walk, look=look)
LAMPS = [o for o in bpy.data.objects if o.name.startswith('lampL')]
pattern = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0]
for i in range(f0, min(f1, N)):
    t = i / max(1, N - 1); c, look = cam_at(t)
    cam.location = c; dvec = look - c; q = dvec.to_track_quat('-Z', 'Y'); e = q.to_euler(); cam.rotation_euler = e
    cam.rotation_euler.rotate_axis('Z', roll) if roll else None
    if move == 'shake': cam.rotation_euler.rotate_axis('Z', math.radians(random.uniform(-1.5, 1.5)))
    if light == 'flicker' and MOHSEN:
        setm.set_light_state('normal' if pattern[(i // 2) % len(pattern)] else 'blackout')
    elif light == 'flicker':
        on = pattern[(i // 2) % len(pattern)]
        for l in LAMPS: l.data.energy = 420 if on else 15
        if lampm: lampm.node_tree.nodes['Emission'].inputs['Strength'].default_value = 6.0 if on else 0.1
    animate_chars(i)
    for _a, _b, _d, _L, _k in ARMS:
        _f = _k[0][1] if t <= _k[0][0] else _k[-1][1]
        for _p, _q in zip(_k, _k[1:]):
            if _p[0] <= t <= _q[0]: _w = (t - _p[0]) / max(1e-6, _q[0] - _p[0]); _w = _w * _w * (3 - 2 * _w); _f = _p[1] + (_q[1] - _p[1]) * _w
        _a.location = _b - _d * (1 - _f) * _L
    for wobj in wheels: wobj.rotation_euler.x = i * 0.6
    if WOBBLE:   # Wet Floor sign still rocking after VINCE vanished, dying out over ~2.4 s
        k = i * 30 / RFPS; amp = math.radians(6) * max(0.0, 1 - k / 72) ** 1.5
        WOBBLE.rotation_euler = (math.radians(-84) + amp * math.sin(k * 0.45), 0, 0.35)
    sc.frame_set(i + 1)
    sc.render.filepath = os.path.join(outdir, sid, f'f_{i:04d}.png')
    t0 = time.time(); bpy.ops.render.render(write_still=True); print('FRAME', i, round(time.time() - t0, 1), flush=True)
print('DONE', sid, f0, f1, N)
