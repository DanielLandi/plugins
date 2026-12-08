"""Scene 2: a beam of white sunlight crosses a slab of air; blue light scatters out sideways along its length, and the
beam that leaves the far side is warmer. 300 frames (10 s). Colours from theme.ts."""
import math
import random

import bpy
from common import main

FRAMES = 300
SLAB = 3.0          # the slab spans x from -SLAB to SLAB
LEFT, RIGHT = -10.0, 10.0
ARRIVE = 45         # frame at which the beam's front reaches the slab
EXIT = 75           # frame at which it leaves the far side


def srgb(h):
    """'#rrggbb' -> linear RGBA, so Blender shows the same colour as the page."""
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(int(h[1:3], 16)), lin(int(h[3:5], 16)), lin(int(h[5:7], 16)), 1.0)


BG = srgb('#0d1520')
BLUE = srgb('#4f8fe8')
VIOLET = srgb('#8a5cf0')
RED = srgb('#e5533d')
WHITE = (1.0, 1.0, 1.0, 1.0)
WARM = srgb('#ffd08a')

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.fps = 30
if hasattr(scene, 'eevee'):
    scene.eevee.taa_render_samples = 16
scene.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('w') if not scene.world else scene.world
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = BG


def emission(name, color, strength, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = color
    em.inputs['Strength'].default_value = strength
    if alpha < 1.0:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader')
        mix.inputs['Fac'].default_value = alpha
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs['Surface'])
        if hasattr(m, 'surface_render_method'):
            m.surface_render_method = 'BLENDED'
        elif hasattr(m, 'blend_method'):
            m.blend_method = 'BLEND'
    else:
        nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


def cylinder(name, radius, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=2.0, rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


# The slab of air: a faint blue volume with brighter edges.
bpy.ops.mesh.primitive_cube_add(size=1)
slab = bpy.context.object
slab.scale = (2 * SLAB, 3.2, 3.2)
slab.data.materials.append(emission('air', BLUE, 0.5, alpha=0.08))
bpy.ops.mesh.primitive_cube_add(size=1)
edges = bpy.context.object
edges.scale = slab.scale
edges.data.materials.append(emission('edge', BLUE, 0.9))
mod = edges.modifiers.new('wire', 'WIREFRAME')
mod.thickness = 0.014

beam_in = cylinder('beam-in', 0.14, emission('white', WHITE, 6.0))
beam_mid = cylinder('beam-mid', 0.13, emission('mid', srgb('#ffe9c8'), 1.0))
beam_out = cylinder('beam-out', 0.12, emission('warm', WARM, 1.0))

# Scattered light: mostly blue and violet, now and then red, leaving the beam inside the slab in every direction.
rng = random.Random(7)
mats = {'b': emission('pb', BLUE, 1.3), 'v': emission('pv', VIOLET, 1.3), 'r': emission('pr', RED, 1.2)}
photons = []
for i in range(240):
    kind = 'r' if i % 12 == 0 else ('v' if i % 3 == 0 else 'b')
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.07)
    o = bpy.context.object
    o.data.materials.append(mats[kind])
    x0 = rng.uniform(-SLAB + 0.2, SLAB - 0.2)
    born = ARRIVE + (x0 + SLAB) / (2 * SLAB) * (EXIT - ARRIVE) + rng.uniform(0, FRAMES - EXIT)
    theta = rng.uniform(0, 2 * math.pi)
    phi = math.acos(rng.uniform(-1, 1))
    d = (math.sin(phi) * math.cos(theta), math.sin(phi) * math.sin(theta), math.cos(phi))
    photons.append((o, x0, born, d, rng.uniform(0.07, 0.11)))

bpy.ops.object.camera_add()
cam = bpy.context.object
scene.camera = cam
cam.data.lens = 40
target = bpy.data.objects.new('target', None)
scene.collection.objects.link(target)
track = cam.constraints.new('TRACK_TO')
track.target = target
track.track_axis, track.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'


def segment(o, a, b):
    """Stretch a cylinder (made along x) between x=a and x=b; hide it when empty."""
    if b - a < 1e-3:
        o.scale = (0, 0, 0)
        return
    o.location = ((a + b) / 2, 0, 0)
    o.scale = (1, 1, (b - a) / 2)


def front(f):
    """How far the beam's front has travelled: LEFT at frame 0, the slab at ARRIVE, the far side at EXIT."""
    if f <= ARRIVE:
        return LEFT + (-SLAB - LEFT) * f / ARRIVE
    return -SLAB + 2 * SLAB * (f - ARRIVE) / (EXIT - ARRIVE) if f <= EXIT else SLAB + (f - EXIT) * 0.25


def pose(f):
    x = min(front(f), RIGHT)
    segment(beam_in, LEFT, min(x, -SLAB))
    segment(beam_mid, -SLAB, max(-SLAB, min(x, SLAB)))
    segment(beam_out, SLAB, max(SLAB, x))
    for o, x0, born, d, speed in photons:
        t = f - born
        if t < 0:
            o.scale = (0, 0, 0)
            continue
        o.scale = (1, 1, 1)
        o.location = (x0 + d[0] * speed * t, d[1] * speed * t, d[2] * speed * t)
    k = f / FRAMES
    cam.location = (-1.5 + 3.0 * k, -15.5 + 1.0 * k, 3.2 - 0.6 * k)
    target.location = (0.6 * k, 0, 0)


main("slab", FRAMES, pose)
