"""
Procedural Quadrupedal Abyssal Predator ("AbyssalHound") Sculptor for Blender 5.1+
Pipeline:
  1. BMesh Anatomical Loft & Muscle Sculptor:
     - Armored predatory skull with swept temporal horns & articulated open jaw
     - Deep muscular chest, exposed taut ribs, dorsal chitin ridge & 11 curved spines
     - 4 athletic digitigrade predator legs (sculpted shoulders, quads, hocks, Achilles & long claws)
     - Long segmented whip-tail (1.35 m) ending in a wicked barbed stinger blade
     - Watertight High-Poly Voxel Remesh fusion (~260k-300k verts)
  2. Precision SDF Cavity Carving + NumPy Procedural High-Poly Sculpting:
     - 6 recessed orbital eye sockets, nasal/jaw grooves, crease sharpening
     - Directional chitin scales / armored plates + sinewy muscle striations
     - Generates custom ChitinBrush_Alpha.png for Blender Sculpt Mode
  3. 6 Glowing Bioluminescent Eyes + 44 Curved Predator Fangs (with 4 Saber Canines) + Forked Tongue
  4. Watertight Symmetric Low-Poly Cage + Clean Continuous UVs + Cycles Baking (AO + Normal Map)
  5. Dark Wet Chitin & Bioluminescent Veins Shader:
     - Deep obsidian-slate armored hide with AO -> Roughness wet crevices & iridescent sheen
     - Pulsing electric-cyan bioluminescent vein network (ready to animate with breathing!)
     - Ridged Multifractal micro-scales + baked Normal Map
  6. Complete Quadruped Armature Rig (Spine, Neck, Articulated Jaw, 6-Bone Whip Tail, 4 Digitigrade Legs)
     + Shape Keys ('Breathing', 'Snarl_Flare')
  7. Dramatic Studio Rim Lighting, 4 Multi-Angle Renders, .blend Save & .glb Export

Usage:
  E:\blender.exe --factory-startup --background --python sculpt_abyssal_hound.py
"""

import bpy
import bmesh
import math
import os
import time
import numpy as np
from mathutils import Vector, Matrix, Euler

# ==============================================================================
# PARAMETRIC CREATURE CONFIGURATION
# ==============================================================================
CREATURE_PARAMS = {
    "name": "AbyssalHound",
    "seed": 77,
    "scale": 1.0,                     # ~1.30m shoulder height, ~3.4m total length w/ whip tail
    "dorsal_spines": 11,              # Swept chitinous spines from nape to tail base
    "rib_count": 6,                   # Taut muscular ribs
    "voxel_size": 0.0056,             # Ultra-crisp High-Poly DynaMesh (~250k-290k verts)
    "lowpoly_voxel": 0.0108,          # Clean symmetric watertight cage (~65k-75k quads)
    "chitin_scale_strength": 0.0038,
    "muscle_striation_strength": 0.0036,
    "crease_sharpen_strength": 0.0062,
    "bake_resolution": 1536,
    "bake_ao_samples": 24,
    "bake_normal_samples": 12,
    "render_resolution": 960,
    "render_samples": 44,
    "export_glb": True,
    "output_dir": os.path.join(os.path.dirname(os.path.abspath(__file__)), "output"),
}


# ==============================================================================
# 1. SCENE RESET & BLENDER 5.1 SAFE UTILITIES
# ==============================================================================
def log(msg):
    print(f"[AbyssalSculptor] {msg}", flush=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    try:
        engines = [e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items]
        if 'CYCLES' not in engines:
            bpy.ops.preferences.addon_enable(module='cycles')
    except Exception as e:
        log(f"Warning enabling cycles: {e}")

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_indirect = 8.0

    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.exposure = 0.25


def ensure_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def select_only(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def get_bsdf(mat):
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    return nt, bsdf


def get_output_node(nt):
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None:
        out = nt.nodes.new('ShaderNodeOutputMaterial')
    return out


def new_mix_rgb(nt, blend_type='MIX', factor=0.5, loc=(0, 0)):
    node = nt.nodes.new('ShaderNodeMix')
    node.data_type = 'RGBA'
    node.blend_type = blend_type
    node.clamp_result = True
    node.clamp_factor = True
    node.location = loc
    fac_in = node.inputs[0]
    color_inputs = [inp for inp in node.inputs if inp.type == 'RGBA']
    color_outputs = [out for out in node.outputs if out.type == 'RGBA']
    fac_in.default_value = factor
    return node, fac_in, color_inputs[0], color_inputs[1], color_outputs[0]


def set_smooth(obj):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
        obj.data.update()


def mirror_vec(v):
    return Vector((-v.x, v.y, v.z))


# ==============================================================================
# 2. QUADRUPED ANATOMICAL JOINT MAP (Shared by Sculpt + Armature Rig)
# ==============================================================================
def build_joint_map(P):
    """
    Convention:
      -Y = Forward (Head / Snout)  |  +Y = Backward (Rump / Whip Tail)
      +X = Beast's Left            |  -X = Beast's Right
      +Z = Up (Ground = 0.0)
    """
    s = P["scale"]

    def V(x, y, z):
        return Vector((x * s, y * s, z * s))

    J = {
        # Spine from Pelvis forward to Head (Sleek stalking S-curve)
        "pelvis":      V(0.0,  0.58, 0.94),
        "lumbar":      V(0.0,  0.24, 0.98),
        "mid_spine":   V(0.0, -0.10, 1.06),
        "withers":     V(0.0, -0.44, 1.14),   # High muscular shoulders
        "neck_mid":    V(0.0, -0.72, 1.16),
        "head_base":   V(0.0, -0.96, 1.14),
        "snout_tip":   V(0.0, -1.36, 1.05),
        "jaw_hinge":   V(0.0, -0.98, 1.03),
        "jaw_tip":     V(0.0, -1.31, 0.87),   # Slightly open predatory snarl (~18 deg)

        # 6-Segment Whip Tail extending smoothly back and arcing up!
        "tail_0":      V(0.0,  0.66, 0.92),
        "tail_1":      V(0.0,  0.94, 0.88),
        "tail_2":      V(0.0,  1.24, 0.92),
        "tail_3":      V(0.0,  1.54, 1.05),
        "tail_4":      V(0.0,  1.80, 1.24),
        "tail_5":      V(0.0,  1.96, 1.44),
        "tail_tip":    V(0.0,  1.98, 1.66),   # Razor barbed stinger tip!

        # Front Legs (Digitigrade predator forelimbs, +X = Left, mirrored to -X)
        "f_scapula":   V(0.18, -0.42, 1.12),
        "f_shoulder":  V(0.24, -0.52, 0.90),
        "f_elbow":     V(0.24, -0.34, 0.56),
        "f_wrist":     V(0.23, -0.46, 0.19),
        "f_paw":       V(0.23, -0.55, 0.055),
        "f_claws":     V(0.23, -0.68, 0.025),

        # Hind Legs (Powerful digitigrade sprinter/pouncer legs!)
        "h_hip":       V(0.19,  0.54, 0.90),
        "h_knee":      V(0.23,  0.34, 0.58),
        "h_hock":      V(0.22,  0.68, 0.31),  # High angular predator hock (calcaneus)
        "h_paw":       V(0.22,  0.56, 0.055),
        "h_claws":     V(0.22,  0.42, 0.025),
    }

    # 3 Pairs of Glowing Bioluminescent Predator Eyes swept along armored brow ridge!
    J["eyes_L"] = [
        {"pos": V(0.088, -1.115, 1.158), "radius": 0.024 * s},  # Primary forward predator eye
        {"pos": V(0.114, -1.062, 1.176), "radius": 0.019 * s},  # Mid tracking eye
        {"pos": V(0.128, -1.012, 1.186), "radius": 0.015 * s},  # Rear peripheral eye
    ]
    return J


# ==============================================================================
# 3. BMESH ANATOMICAL LOFT SCULPTOR (WATERPROOF CONTINUOUS MUSCLES & CHITIN!)
# ==============================================================================
class BMeshSculptor:
    def __init__(self):
        self.bm = bmesh.new()

    def _add_ellipsoid_single(self, pos, scale_xyz, rot_euler=(0, 0, 0), u_seg=18, v_seg=12):
        mat = (
            Matrix.Translation(pos)
            @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
        )
        bmesh.ops.create_uvsphere(self.bm, u_segments=u_seg, v_segments=v_seg, radius=1.0, matrix=mat)

    def add_ellipsoid(self, pos, scale_xyz, rot_euler=(0, 0, 0), sym=False, u_seg=18, v_seg=12):
        self._add_ellipsoid_single(pos, scale_xyz, rot_euler, u_seg, v_seg)
        if sym and abs(pos.x) > 1e-4:
            self._add_ellipsoid_single(
                mirror_vec(pos), scale_xyz,
                (rot_euler[0], -rot_euler[1], -rot_euler[2]),
                u_seg, v_seg
            )

    def _add_loft_single(self, points, radii_xy, segs=16, subdiv=2, cap_ends=True):
        n = len(points)
        if n < 2:
            return
        r_pairs = []
        for r in radii_xy:
            if isinstance(r, (tuple, list)):
                r_pairs.append((float(r[0]), float(r[1])))
            else:
                r_pairs.append((float(r), float(r)))

        dense_pts, dense_rad = [], []
        for i in range(n - 1):
            p0 = points[max(0, i - 1)]
            p1 = points[i]
            p2 = points[i + 1]
            p3 = points[min(n - 1, i + 2)]
            r1, r2 = r_pairs[i], r_pairs[i + 1]
            steps = subdiv if i < n - 2 else subdiv + 1
            for k in range(steps):
                t = k / float(subdiv)
                t2 = t * t
                t3 = t2 * t
                p = 0.5 * (
                    (2.0 * p1) +
                    (-p0 + p2) * t +
                    (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                    (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                rx = r1[0] * (1.0 - t) + r2[0] * t
                ry = r1[1] * (1.0 - t) + r2[1] * t
                dense_pts.append(p)
                dense_rad.append((max(0.003, rx), max(0.003, ry)))

        m = len(dense_pts)
        tangents = []
        for i in range(m):
            if i == 0:
                t_vec = dense_pts[1] - dense_pts[0]
            elif i == m - 1:
                t_vec = dense_pts[-1] - dense_pts[-2]
            else:
                t_vec = dense_pts[i + 1] - dense_pts[i - 1]
            tangents.append(t_vec.normalized() if t_vec.length > 1e-6 else Vector((0, 0, 1)))

        # Use world Z as primary reference when tangent is horizontal (quadruped spine/tail!)
        ref = Vector((0, 0, 1)) if abs(tangents[0].dot(Vector((0, 0, 1)))) < 0.85 else Vector((0, 1, 0))
        norm = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
        binorm = tangents[0].cross(norm).normalized()

        rings = []
        for i in range(m):
            t_cur = tangents[i]
            if i > 0:
                rot_q = tangents[i - 1].rotation_difference(t_cur)
                norm = (rot_q @ norm).normalized()
                binorm = t_cur.cross(norm).normalized()
            rx, ry = dense_rad[i]
            ring = []
            for j in range(segs):
                ang = j * (2.0 * math.pi / segs)
                co = dense_pts[i] + norm * (math.cos(ang) * rx) + binorm * (math.sin(ang) * ry)
                ring.append(self.bm.verts.new(co))
            rings.append(ring)

        for i in range(m - 1):
            rA, rB = rings[i], rings[i + 1]
            for j in range(segs):
                jn = (j + 1) % segs
                self.bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))

        if cap_ends:
            c0 = self.bm.verts.new(dense_pts[0] - tangents[0] * (min(dense_rad[0]) * 0.65))
            c1 = self.bm.verts.new(dense_pts[-1] + tangents[-1] * (min(dense_rad[-1]) * 0.65))
            for j in range(segs):
                jn = (j + 1) % segs
                self.bm.faces.new((rings[0][jn], rings[0][j], c0))
                self.bm.faces.new((rings[-1][j], rings[-1][jn], c1))

    def add_loft(self, points, radii_xy, segs=16, subdiv=3, sym=False, cap_ends=True):
        self._add_loft_single(points, radii_xy, segs, subdiv, cap_ends)
        if sym:
            mir_pts = [mirror_vec(p) for p in points]
            self._add_loft_single(mir_pts, radii_xy, segs, subdiv, cap_ends)

    def to_object(self, name, col):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name + "_RawMesh")
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        link_to_collection(obj, col)
        return obj


def sculpt_abyssal_hound_bmesh(P, J, col):
    log("Stage 1/7: Building solid Abyssal Hound BMesh sculpture (Armored Skull, 4 Digitigrade Legs, Spines & Whip Tail)...")
    t0 = time.time()
    s = P["scale"]
    sc = BMeshSculptor()

    # ==========================================================================
    # A. TORSO: DEEP PREDATOR RIBCAGE, LEAN FLANK, PELVIS & ARMORED BACK PLATES
    # ==========================================================================
    # Note: for horizontal spine loft along -Y, rx = vertical Z radius, ry = width X radius!
    torso_pts = [
        Vector((0.0,  0.70*s, 0.90*s)),  # Rump end
        Vector((0.0,  0.54*s, 0.93*s)),  # Pelvis
        Vector((0.0,  0.24*s, 0.94*s)),  # Narrow agile waist (sighthound tuck!)
        Vector((0.0, -0.08*s, 0.95*s)),  # Deep mid ribcage
        Vector((0.0, -0.38*s, 0.98*s)),  # Massive predator chest
        Vector((0.0, -0.60*s, 1.05*s)),  # Chest -> Neck transition
        Vector((0.0, -0.82*s, 1.13*s)),  # Muscular neck
        Vector((0.0, -0.96*s, 1.14*s)),  # Skull base
    ]
    torso_rad = [
        (0.115*s, 0.135*s),
        (0.155*s, 0.185*s),
        (0.120*s, 0.125*s),  # Taut narrow predator loin!
        (0.215*s, 0.188*s),  # Deep barrel chest
        (0.245*s, 0.228*s),  # Broad powerful front chest
        (0.185*s, 0.175*s),
        (0.135*s, 0.128*s),  # Thick muscular neck
        (0.112*s, 0.105*s),
    ]
    sc.add_loft(torso_pts, torso_rad, segs=22, subdiv=3)

    # Sternum keel & twin heavy front pectorals
    sc.add_loft(
        [Vector((0.0, -0.05*s, 0.74*s)), Vector((0.0, -0.38*s, 0.74*s)), Vector((0.0, -0.62*s, 0.87*s))],
        [(0.048*s, 0.058*s), (0.056*s, 0.072*s), (0.048*s, 0.062*s)], segs=14, subdiv=2
    )
    sc.add_loft(
        [Vector((0.04*s, -0.58*s, 0.86*s)), Vector((0.15*s, -0.55*s, 0.88*s)), J["f_shoulder"] + Vector((-0.02*s, -0.03*s, -0.02*s))],
        [0.062*s, 0.078*s, 0.068*s], segs=14, subdiv=2, sym=True
    )

    # 6 Pairs of Crisp Curved Ribs visible along the lean flanks!
    rib_n = P["rib_count"]
    for i in range(rib_n):
        t = i / max(1, rib_n - 1)  # 0 = rear rib, 1 = front rib
        y_top = (0.14 - t * 0.44) * s
        y_bot = (0.06 - t * 0.44) * s
        w_rib = (0.148 + 0.072 * math.sin(t * math.pi * 0.82 + 0.35)) * s
        z_bot = (0.82 - 0.06 * math.sin(t * math.pi * 0.8 + 0.2)) * s
        r_rib = (0.017 + 0.005 * t) * s
        sc.add_loft(
            [
                Vector((0.04*s, y_top, 1.12*s + 0.04*t*s)),
                Vector((w_rib * 0.92, (y_top + y_bot) * 0.5, 1.02*s)),
                Vector((w_rib, y_bot, 0.90*s)),
                Vector((w_rib * 0.55, y_bot - 0.03*s, z_bot)),
                Vector((0.03*s, y_bot - 0.04*s, z_bot - 0.02*s)),
            ],
            [r_rib * 0.9, r_rib * 1.1, r_rib * 1.15, r_rib * 0.95, r_rib * 0.75],
            segs=10, subdiv=2, sym=True
        )

    # Sculpted Neck Tendons (Sternocleidomastoid + Thick Nape Crest)
    sc.add_loft(
        [Vector((0.06*s, -0.56*s, 0.88*s)), Vector((0.11*s, -0.76*s, 1.01*s)), Vector((0.095*s, -0.94*s, 1.07*s))],
        [0.038*s, 0.046*s, 0.038*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.0, -0.44*s, 1.22*s)), Vector((0.0, -0.68*s, 1.25*s)), Vector((0.0, -0.92*s, 1.23*s))],
        [(0.062*s, 0.075*s), (0.058*s, 0.068*s), (0.050*s, 0.060*s)], segs=14, subdiv=2
    )

    # Overlapping Dorsal Chitin Carapace Plates & 11 Swept Wicked Spines (Nape -> Pelvis!)
    n_sp = P["dorsal_spines"]
    for i in range(n_sp):
        t = i / max(1, n_sp - 1)  # 0 = nape behind skull, 1 = tail base
        y_base = (-0.86 + t * 1.48) * s
        # Follow arched back contour (highest over withers around t=0.28)
        z_base = (1.16 + 0.075 * math.sin(t * math.pi * 0.85 + 0.4) - 0.22 * (t ** 1.6)) * s
        # Carapace armor saddle plate under each spine
        plate_w = (0.095 + 0.065 * math.sin(t * math.pi * 0.9 + 0.2)) * s
        sc.add_ellipsoid(
            Vector((0.0, y_base, z_base - 0.01*s)),
            (plate_w, 0.088*s, 0.042*s),
            (0.18 - 0.25*t, 0, 0), u_seg=14, v_seg=10
        )
        # Sharp curved chitin dorsal spine sweeping backward (+Y) and up (+Z)
        sp_len = (0.14 + 0.13 * math.sin(t * math.pi * 0.85 + 0.35)) * s
        sp_r   = (0.022 + 0.010 * math.sin(t * math.pi)) * s
        p0 = Vector((0.0, y_base, z_base - 0.015*s))
        p1 = Vector((0.0, y_base + sp_len * 0.42, z_base + sp_len * 0.56))
        p2 = Vector((0.0, y_base + sp_len * 1.05, z_base + sp_len * 0.82))
        sc.add_loft([p0, p1, p2], [(sp_r*1.1, sp_r*0.65), (sp_r*0.72, sp_r*0.45), (0.0085*s, 0.0075*s)], segs=10, subdiv=2)

    # ==========================================================================
    # B. ARMORED PREDATOR SKULL, SWEPT HORNS, 6-EYE CREST & ARTICULATED OPEN JAW
    # ==========================================================================
    # Sleek angular armored cranium
    sc.add_loft(
        [
            Vector((0.0, -0.90*s, 1.15*s)),
            Vector((0.0, -1.04*s, 1.16*s)),
            Vector((0.0, -1.20*s, 1.11*s)),
            Vector((0.0, -1.35*s, 1.055*s)),  # Snout tip
        ],
        [
            (0.105*s, 0.125*s),
            (0.102*s, 0.138*s),  # Wide flared zygomatic skull!
            (0.068*s, 0.092*s),  # Tapered snout bridge
            (0.044*s, 0.058*s),  # Sharp predatory nose
        ],
        segs=18, subdiv=3
    )
    # Sharp Armored Nasal Crest + Twin Swept Temporal Horns curving back over neck!
    sc.add_loft(
        [Vector((0.0, -1.34*s, 1.095*s)), Vector((0.0, -1.16*s, 1.185*s)), Vector((0.0, -0.95*s, 1.245*s)), Vector((0.0, -0.78*s, 1.255*s))],
        [(0.022*s, 0.026*s), (0.032*s, 0.038*s), (0.038*s, 0.048*s), (0.022*s, 0.028*s)], segs=12, subdiv=2
    )
    # Twin Swept Chitinous Horns flaring outward & backward from brow!
    sc.add_loft(
        [
            Vector((0.075*s, -1.06*s, 1.20*s)),
            Vector((0.155*s, -0.92*s, 1.27*s)),
            Vector((0.205*s, -0.76*s, 1.33*s)),
            Vector((0.195*s, -0.60*s, 1.35*s)),
        ],
        [0.038*s, 0.032*s, 0.020*s, 0.0085*s], segs=12, subdiv=2, sym=True
    )
    # Secondary lower cheek spikes swept back
    sc.add_loft(
        [Vector((0.105*s, -1.02*s, 1.06*s)), Vector((0.165*s, -0.91*s, 1.08*s)), Vector((0.185*s, -0.80*s, 1.11*s))],
        [0.026*s, 0.018*s, 0.0085*s], segs=10, subdiv=2, sym=True
    )

    # Upper Jaw Side Lips (arch framing upper fangs cleanly)
    sc.add_loft(
        [
            Vector((0.018*s, -1.355*s, 1.04*s)),
            Vector((0.068*s, -1.25*s,  1.055*s)),
            Vector((0.098*s, -1.10*s,  1.065*s)),
            Vector((0.108*s, -0.97*s,  1.065*s)),
        ],
        [0.024*s, 0.030*s, 0.034*s, 0.042*s], segs=12, subdiv=2, sym=True
    )

    # Raised Fleshy/Chitinous Orbital Rims around ALL 6 Eyes!
    for idx, eye in enumerate(J["eyes_L"]):
        ep = eye["pos"]
        er = eye["radius"]
        ring_pts, ring_rads = [], []
        n_ring = 12
        # Eyes face outward-forward along skull side (yaw ~ 58 deg -> 72 deg)
        yaw = math.radians(54.0 + idx * 10.0)
        ca, sa = math.cos(yaw), math.sin(yaw)
        for k in range(n_ring + 1):
            ang = k * (2.0 * math.pi / n_ring)
            lx = math.cos(ang) * er * 1.30
            lz = math.sin(ang) * er * 1.24
            ly = er * 0.14
            wx = ep.x + lx * ca - ly * sa
            wy = ep.y + lx * sa + ly * ca
            wz = ep.z + lz
            ring_pts.append(Vector((wx, wy, wz)))
            ring_rads.append(er * (0.42 + 0.08 * math.sin(ang)))
        sc.add_loft(ring_pts, ring_rads, segs=10, subdiv=1, sym=True, cap_ends=False)

    # Articulated Lower Mandible (angled open ~18 deg so fangs & interior mouth are clearly visible!)
    sc.add_loft(
        [
            Vector((0.088*s, -0.96*s, 1.02*s)),
            Vector((0.072*s, -1.12*s, 0.94*s)),
            Vector((0.046*s, -1.26*s, 0.885*s)),
            Vector((0.015*s, -1.32*s, 0.870*s)),
        ],
        [0.036*s, 0.030*s, 0.025*s, 0.022*s], segs=12, subdiv=2, sym=True
    )
    # Chin symphysis & muscular throat bridge connecting mandible under-chin back to neck
    sc.add_loft(
        [Vector((0.0, -1.31*s, 0.865*s)), Vector((0.0, -1.16*s, 0.905*s)), Vector((0.0, -0.96*s, 0.975*s))],
        [(0.024*s, 0.036*s), (0.030*s, 0.058*s), (0.048*s, 0.078*s)], segs=14, subdiv=2
    )
    # Masseter jaw muscles connecting cheek to mandible hinge
    sc.add_ellipsoid(Vector((0.095*s, -0.98*s, 1.04*s)), (0.045*s, 0.068*s, 0.058*s), (0.25, 0.0, -0.15), sym=True)

    # ==========================================================================
    # C. FRONT PREDATOR LEGS (High Scapula, Sculpted Deltoid/Tricep/Forearm + 4 Long Claws!)
    # ==========================================================================
    f_sc, f_sh, f_el, f_wr, f_pw = J["f_scapula"], J["f_shoulder"], J["f_elbow"], J["f_wrist"], J["f_paw"]

    # High muscular scapula blade + deltoid cap
    sc.add_ellipsoid(f_sc + Vector((0.01*s, 0.02*s, -0.02*s)), (0.062*s, 0.115*s, 0.155*s), (-0.42, 0.15, 0.0), sym=True)
    sc.add_ellipsoid(f_sh + Vector((0.025*s, -0.01*s, 0.01*s)), (0.074*s, 0.088*s, 0.082*s), (-0.2, 0.15, 0.0), sym=True)

    # Lean continuous forelimb bone core
    mid_fu = f_sh.lerp(f_el, 0.48)
    top_ff = f_el.lerp(f_wr, 0.28)
    low_ff = f_el.lerp(f_wr, 0.72)
    sc.add_loft(
        [f_sc, f_sh, mid_fu, f_el, top_ff, low_ff, f_wr, f_pw],
        [0.068*s, 0.072*s, 0.058*s, 0.052*s, 0.056*s, 0.036*s, 0.034*s, 0.046*s],
        segs=16, subdiv=3, sym=True
    )
    # Powerful Front Triceps (back of upper forelimb!) & Bicep anterior bulge
    sc.add_loft(
        [f_sc + Vector((0.02*s, 0.06*s, -0.06*s)), mid_fu + Vector((0.025*s, 0.062*s, 0.01*s)), f_el + Vector((0.015*s, 0.042*s, 0.02*s))],
        [0.042*s, 0.062*s, 0.030*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [f_sh + Vector((0.01*s, -0.045*s, -0.03*s)), mid_fu + Vector((0.015*s, -0.045*s, 0.0)), f_el + Vector((0.0, -0.025*s, 0.03*s))],
        [0.036*s, 0.048*s, 0.024*s], segs=12, subdiv=2, sym=True
    )
    # Sharp bony elbow spur + muscular forearm extensor/flexor bellies tapering to taut wrist!
    sc.add_ellipsoid(f_el + Vector((0.01*s, 0.048*s, 0.01*s)), (0.030*s, 0.040*s, 0.032*s), sym=True)
    sc.add_loft(
        [f_el + Vector((0.022*s, -0.022*s, -0.02*s)), top_ff + Vector((0.028*s, -0.032*s, 0.0)), f_wr + Vector((0.010*s, -0.014*s, 0.02*s))],
        [0.026*s, 0.042*s, 0.016*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [f_el + Vector((0.01*s, 0.028*s, -0.02*s)), top_ff + Vector((0.018*s, 0.038*s, 0.0)), f_wr + Vector((0.008*s, 0.018*s, 0.02*s))],
        [0.026*s, 0.040*s, 0.016*s], segs=12, subdiv=2, sym=True
    )

    # Front Paw + 4 Long Splayed Razor Claws planted cleanly at Z=0 + Wrist Dewclaw Spur!
    sc.add_ellipsoid(f_pw, (0.056*s, 0.064*s, 0.038*s), sym=True)
    for tx, ty, tr in [
        (-0.058, -0.140, 0.0165),
        (-0.018, -0.178, 0.0185),
        ( 0.022, -0.175, 0.0185),
        ( 0.060, -0.135, 0.0160),
    ]:
        p1 = f_pw + Vector((tx * 0.48, ty * 0.48,  0.008)) * s
        p2 = f_pw + Vector((tx * 0.85, ty * 0.85, -0.012)) * s
        p3 = f_pw + Vector((tx,        ty,        -0.034)) * s
        sc.add_loft([f_pw, p1, p2, p3], [tr*1.2*s, tr*1.0*s, tr*0.78*s, 0.0088*s], segs=10, subdiv=2, sym=True)
    # Rear carpal chitin spur
    sc.add_loft([f_wr, f_wr + Vector((0.0, 0.068*s, -0.025*s))], [0.024*s, 0.009*s], segs=8, subdiv=2, sym=True)

    # ==========================================================================
    # D. HIND PREDATOR LEGS (Massive Glutes, 3-Head Quads, Angular Hock & 4 Claws!)
    # ==========================================================================
    h_hp, h_kn, h_hk, h_pw = J["h_hip"], J["h_knee"], J["h_hock"], J["h_paw"]

    # Muscular Glutes / Haunch mass
    sc.add_ellipsoid(h_hp + Vector((0.02*s, 0.05*s, 0.01*s)), (0.095*s, 0.145*s, 0.135*s), (0.28, 0.0, 0.0), sym=True)

    # Continuous Digitigrade Hind Core (Hip -> Knee -> High Angular Hock -> Paw)
    mid_ht = h_hp.lerp(h_kn, 0.45)
    mid_hs = h_kn.lerp(h_hk, 0.42)
    mid_hm = h_hk.lerp(h_pw, 0.50)
    sc.add_loft(
        [h_hp, mid_ht, h_kn, mid_hs, h_hk, mid_hm, h_pw],
        [0.088*s, 0.072*s, 0.058*s, 0.054*s, 0.040*s, 0.032*s, 0.044*s],
        segs=16, subdiv=3, sym=True
    )
    # Massive Quadriceps sweep (front-outer thigh) + Hamstrings (rear thigh)
    sc.add_loft(
        [h_hp + Vector((0.025*s, -0.06*s, -0.02*s)), mid_ht + Vector((0.045*s, -0.065*s, 0.01*s)), h_kn + Vector((0.02*s, -0.035*s, 0.02*s))],
        [0.048*s, 0.068*s, 0.034*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [h_hp + Vector((0.025*s, 0.095*s, -0.04*s)), mid_ht + Vector((0.035*s, 0.085*s, -0.02*s)), h_kn + Vector((0.02*s, 0.055*s, 0.0))],
        [0.054*s, 0.066*s, 0.036*s], segs=14, subdiv=2, sym=True
    )
    # Sculpted Gastrocnemius (calf) + Taut Dry Achilles Tendon running straight into the Hock point!
    sc.add_loft(
        [h_kn + Vector((0.015*s, 0.045*s, 0.0)), mid_hs + Vector((0.025*s, 0.055*s, 0.02*s)), h_hk + Vector((0.005*s, 0.032*s, 0.02*s))],
        [0.036*s, 0.054*s, 0.022*s], segs=12, subdiv=2, sym=True
    )
    # Angular Calcaneus (Hock bone point) + rear spur
    sc.add_ellipsoid(h_hk + Vector((0.0, 0.032*s, 0.012*s)), (0.026*s, 0.042*s, 0.032*s), sym=True)

    # Hind Paw + 4 Long Splayed Claws planted cleanly at Z=0
    sc.add_ellipsoid(h_pw, (0.052*s, 0.060*s, 0.036*s), sym=True)
    for tx, ty, tr in [
        (-0.052, -0.130, 0.0155),
        (-0.016, -0.165, 0.0175),
        ( 0.020, -0.162, 0.0175),
        ( 0.054, -0.125, 0.0150),
    ]:
        p1 = h_pw + Vector((tx * 0.48, ty * 0.48,  0.008)) * s
        p2 = h_pw + Vector((tx * 0.85, ty * 0.85, -0.012)) * s
        p3 = h_pw + Vector((tx,        ty,        -0.034)) * s
        sc.add_loft([h_pw, p1, p2, p3], [tr*1.2*s, tr*0.98*s, tr*0.78*s, 0.0088*s], segs=10, subdiv=2, sym=True)

    # ==========================================================================
    # E. LONG SEGMENTED WHIP-TAIL WITH DORSAL FIN-SPINES & RAZOR BARBED STINGER!
    # ==========================================================================
    tail_pts = [J["pelvis"], J["tail_0"], J["tail_1"], J["tail_2"], J["tail_3"], J["tail_4"], J["tail_5"], J["tail_tip"]]
    tail_rads = [
        (0.105*s, 0.115*s),
        (0.088*s, 0.092*s),
        (0.064*s, 0.064*s),
        (0.048*s, 0.046*s),
        (0.036*s, 0.034*s),
        (0.028*s, 0.026*s),
        (0.022*s, 0.020*s),
        (0.010*s, 0.009*s),
    ]
    sc.add_loft(tail_pts, tail_rads, segs=16, subdiv=3)

    # Segmented chitin armor rings + wicked dorsal spines along the whip-tail!
    for i in range(1, 6):
        p_cur = tail_pts[i + 1]
        p_prev = tail_pts[i]
        t_dir = (p_cur - p_prev).normalized()
        # Raised armor segment ring
        r_seg = tail_rads[i + 1][0] * 1.28
        sc.add_ellipsoid(p_cur, (r_seg * 0.92, r_seg * 1.15, r_seg * 1.15), u_seg=12, v_seg=8)
        # Small swept caudal barb pointing up-back along tail
        b_len = (0.095 - i * 0.008) * s
        sc.add_loft(
            [p_cur, p_cur + Vector((0.0, t_dir.y * b_len * 0.6, b_len * 0.85))],
            [0.016*s, 0.008*s], segs=8, subdiv=2
        )

    # Wicked Barbed Harpoon / Scythe Blade at the tip of the Whip-Tail!
    t5, ttip = J["tail_5"], J["tail_tip"]
    t_mid = t5.lerp(ttip, 0.45)
    # Flared razor blade wings (left & right + dorsal keel!)
    sc.add_loft(
        [t5, t_mid + Vector((0.0, -0.02*s, 0.0)), ttip + Vector((0.0, -0.02*s, 0.09*s))],
        [(0.024*s, 0.028*s), (0.036*s, 0.072*s), (0.009*s, 0.009*s)], segs=12, subdiv=2
    )
    # Side backward-swept harpoon barbs on the stinger!
    sc.add_loft(
        [t_mid + Vector((0.035*s, 0.0, 0.02*s)), t5 + Vector((0.088*s, -0.03*s, -0.055*s))],
        [0.022*s, 0.0085*s], segs=8, subdiv=2, sym=True
    )

    # ---- Convert BMesh -> High-Poly Voxel Remesh (ZBrush DynaMesh Fusion!) ----
    hp_obj = sc.to_object(f"{P['name']}_HighPoly", col)
    select_only(hp_obj)

    vr = hp_obj.modifiers.new("VoxelRemesh", 'REMESH')
    vr.mode = 'VOXEL'
    vr.voxel_size = P["voxel_size"] * s
    vr.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vr.name)

    sm = hp_obj.modifiers.new("OrganicMelt", 'SMOOTH')
    sm.factor = 0.45
    sm.iterations = 4
    bpy.ops.object.modifier_apply(modifier=sm.name)

    set_smooth(hp_obj)
    log(f"  Solid AbyssalHound HighPoly fused: {len(hp_obj.data.vertices):,} verts, {len(hp_obj.data.polygons):,} polys ({time.time()-t0:.1f}s)")
    return hp_obj


# ==============================================================================
# 4. SDF CAVITY CARVING + NUMPY CHITIN SCALE & MUSCLE HIGH-POLY SCULPTING
# ==============================================================================
def _hash3(ix, iy, iz):
    n = ix * 15731 + iy * 789221 + iz * 1376312589
    n = (n << 13) ^ n
    return 1.0 - ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7FFFFFFF) / 1073741824.0


def _value_noise_3d(x, y, z):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    iz = np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    c000 = _hash3(ix,     iy,     iz)
    c100 = _hash3(ix + 1, iy,     iz)
    c010 = _hash3(ix,     iy + 1, iz)
    c110 = _hash3(ix + 1, iy + 1, iz)
    c001 = _hash3(ix,     iy,     iz + 1)
    c101 = _hash3(ix + 1, iy,     iz + 1)
    c011 = _hash3(ix,     iy + 1, iz + 1)
    c111 = _hash3(ix + 1, iy + 1, iz + 1)

    c00 = c000 * (1 - ux) + c100 * ux
    c10 = c010 * (1 - ux) + c110 * ux
    c01 = c001 * (1 - ux) + c101 * ux
    c11 = c011 * (1 - ux) + c111 * ux
    c0 = c00 * (1 - uy) + c10 * uy
    c1 = c01 * (1 - uy) + c11 * uy
    return c0 * (1 - uz) + c1 * uz


def _voronoi_scales_3d(coords, scale=28.0):
    p = coords * scale
    cell = np.floor(p).astype(np.int64)
    frac = p - cell
    d1 = np.full(len(coords), 1e9, dtype=np.float32)
    d2 = np.full(len(coords), 1e9, dtype=np.float32)

    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx, cy, cz = cell[:, 0] + ox, cell[:, 1] + oy, cell[:, 2] + oz
                jx = 0.5 + 0.36 * _hash3(cx, cy, cz)
                jy = 0.5 + 0.36 * _hash3(cx + 31, cy + 17, cz + 7)
                jz = 0.5 + 0.36 * _hash3(cx + 13, cy + 59, cz + 29)
                dx = (ox + jx) - frac[:, 0]
                dy = (oy + jy) - frac[:, 1]
                dz = (oz + jz) - frac[:, 2]
                dist = np.sqrt(dx * dx + dy * dy + dz * dz).astype(np.float32)
                mask1 = dist < d1
                d2 = np.where(mask1, d1, np.minimum(d2, dist))
                d1 = np.where(mask1, dist, d1)

    edge = np.clip((d2 - d1) / 0.22, 0.0, 1.0)
    # Beveled armored chitin scale plates (sharp narrow dark cracks, flat raised plates!)
    return edge * edge * (3.0 - 2.0 * edge)


def carve_and_sculpt_chitin(hp_obj, P, J):
    log("Stage 2/7: Carving 6 orbital sockets & sculpting armored chitin scales + muscle fibers in NumPy...")
    t0 = time.time()
    s = P["scale"]
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)

    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))

    ax = np.abs(coords[:, 0])
    ay = coords[:, 1]
    az = coords[:, 2]

    # 1. Carve 6 clean open recessed eye sockets along the skull brow
    protect_mask = np.ones(n_verts, dtype=np.float32)
    for idx, eye in enumerate(J["eyes_L"]):
        ep = np.array([abs(eye["pos"].x), eye["pos"].y, eye["pos"].z], dtype=np.float32)
        er = eye["radius"]
        yaw = math.radians(54.0 + idx * 10.0)
        gaze = np.array([math.sin(yaw), -math.cos(yaw), 0.12], dtype=np.float32)
        gaze /= np.linalg.norm(gaze)

        diff = np.stack([ax - ep[0], ay - ep[1], az - ep[2]], axis=1)
        t_fwd = diff[:, 0] * gaze[0] + diff[:, 1] * gaze[1] + diff[:, 2] * gaze[2]
        perp = diff - t_fwd[:, None] * gaze[None, :]
        r_perp = np.linalg.norm(perp, axis=1)

        in_cone = (r_perp < er * 1.15) & (t_fwd > -er * 0.45) & (t_fwd < er * 1.8)
        if np.any(in_cone):
            fall = np.clip(1.0 - (r_perp[in_cone] / (er * 1.15)) ** 2, 0.0, 1.0)
            target_t = -er * (0.45 + 0.35 * fall)
            push = np.maximum(0.0, t_fwd[in_cone] - target_t) * (0.45 + 0.55 * fall)
            coords[in_cone, 0] -= np.sign(coords[in_cone, 0]) * gaze[0] * push
            coords[in_cone, 1] -= gaze[1] * push
            coords[in_cone, 2] -= gaze[2] * push

        dist = np.linalg.norm(diff, axis=1)
        protect_mask *= np.clip((dist - er * 1.05) / (er * 0.45), 0.0, 1.0)

    # 2. Carve deep dark palate/mouth hollow between upper snout & lower jaw!
    mouth_y = np.clip((-ay - 0.96*s) / (0.12*s), 0.0, 1.0) * np.clip((1.34*s + ay) / (0.08*s), 0.0, 1.0)
    mouth_x = np.exp(-((ax) / (0.055*s)) ** 2)
    mouth_z = np.exp(-((az - 0.985*s) / (0.048*s)) ** 2)
    # Gently push upper palate up and lower mouth floor down for spacious fang cavern
    upper_pal = mouth_y * mouth_x * np.exp(-((az - 1.03*s) / (0.032*s)) ** 2)
    coords[:, 2] += 0.022 * s * upper_pal

    # 3. Nostril slits near snout tip
    nostril = np.exp(-(((ax - 0.022*s)/(0.012*s))**2 + ((ay + 1.32*s)/(0.022*s))**2 + ((az - 1.075*s)/(0.014*s))**2))
    coords[:, 2] -= 0.012 * s * nostril

    mesh.vertices.foreach_set('co', coords.ravel())
    mesh.update()

    # Fetch updated normals
    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    # Laplacian curvature for sharp anatomical creases (between ribs, muscle heads, armor plates!)
    n_edges = len(mesh.edges)
    edges = np.empty(n_edges * 2, dtype=np.int32)
    mesh.edges.foreach_get('vertices', edges)
    edges = edges.reshape((n_edges, 2))

    avg_pos = np.zeros_like(coords)
    counts = np.zeros(n_verts, dtype=np.float32)
    np.add.at(avg_pos, edges[:, 0], coords[edges[:, 1]])
    np.add.at(avg_pos, edges[:, 1], coords[edges[:, 0]])
    np.add.at(counts, edges[:, 0], 1.0)
    np.add.at(counts, edges[:, 1], 1.0)
    avg_pos /= np.maximum(counts[:, None], 1.0)
    curvature = np.sum((coords - avg_pos) * normals, axis=1)

    sym_coords = coords.copy()
    sym_coords[:, 0] = np.abs(sym_coords[:, 0])
    sx, sy, sz = sym_coords[:, 0], sym_coords[:, 1], sym_coords[:, 2]

    # Protect razor claw tips, spine tips & tail stinger from noisy distortion
    tip_damp = np.where(sz < 0.055*s, 0.25, 1.0)
    tip_damp *= np.where((sz > 1.24*s) & (sy < 0.70*s), 0.35, 1.0)
    tip_damp *= np.where((sy > 1.82*s) & (sz > 1.38*s), 0.30, 1.0)
    protect_mask *= tip_damp

    # Pass 1: Crease sharpening (deepens rib grooves, thigh quad divisions, chitin plate joints!)
    concavity = np.clip(-curvature * 165.0, 0.0, 1.0)
    ridge = np.clip(curvature * 105.0, 0.0, 1.0)
    crease_disp = -concavity * P["crease_sharpen_strength"] + ridge * (P["crease_sharpen_strength"] * 0.28)

    # Pass 2: Directional Armored Chitin Scales (stretched slightly along Y for sleek aerodynamic scales!)
    scale_coords = np.stack([sx * 1.15, sy * 0.72, sz * 1.15], axis=1)
    # Armored larger plates on back/skull/shoulders, finer scales on flanks & legs
    is_dorsal = np.clip((sz - 0.88*s) / (0.28*s), 0.0, 1.0)
    coarse_plates = _voronoi_scales_3d(scale_coords + 0.03, scale=14.0)
    fine_scales   = _voronoi_scales_3d(scale_coords + 0.21, scale=32.0)

    # Pass 3: Sinewy predator muscle striations along limbs & flanks
    warp = _value_noise_3d(sx * 7.0, sy * 7.0, sz * 7.0) * 0.025
    fibers = 1.0 - np.abs(_value_noise_3d((sx + warp) * 38.0, (sy + warp) * 14.0, (sz + warp) * 38.0))
    striation_disp = (fibers - 0.48) * P["muscle_striation_strength"] * (1.0 - 0.55 * is_dorsal)

    chitin_disp = (
        (coarse_plates - 0.55) * (P["chitin_scale_strength"] * (0.45 + 0.65 * is_dorsal)) +
        (fine_scales   - 0.55) * (P["chitin_scale_strength"] * 0.55)
    )

    total_disp = np.clip((crease_disp + chitin_disp + striation_disp) * protect_mask, -0.008*s, 0.008*s)
    new_coords = coords + normals * total_disp[:, None]
    mesh.vertices.foreach_set('co', new_coords.ravel())
    mesh.update()
    log(f"  Chitin scale & muscle high-poly sculpt finished in {time.time()-t0:.1f}s")


def generate_chitin_brush_alpha(output_dir):
    path = os.path.join(output_dir, "ChitinBrush_Alpha.png")
    res = 512
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / res
    pts = np.stack([xx.ravel() * 1.1, yy.ravel() * 0.75, np.zeros(res * res, dtype=np.float32)], axis=1)
    r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 2.0
    radial = np.clip(1.0 - r, 0.0, 1.0)
    radial = radial * radial * (3.0 - 2.0 * radial)
    val = np.clip(_voronoi_scales_3d(pts, scale=11.0).reshape((res, res)) * radial, 0.0, 1.0)

    img = bpy.data.images.new("ChitinBrush_Alpha", width=res, height=res, alpha=False)
    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[:, :, 0] = val
    rgba[:, :, 1] = val
    rgba[:, :, 2] = val
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return img


# ==============================================================================
# 5. 6 GLOWING BIOLUMINESCENT EYES, 44 PREDATOR FANGS (WITH SABERS) & TONGUE
# ==============================================================================
def create_eyes(P, J, col):
    log("Stage 3/7: Building 6 bioluminescent eyes, 44 curved fangs (4 saber canines) & forked tongue...")
    bm = bmesh.new()
    for side in (1.0, -1.0):
        for eye in J["eyes_L"]:
            pos = Vector((eye["pos"].x * side, eye["pos"].y, eye["pos"].z))
            r = eye["radius"] * 0.96
            bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0, matrix=Matrix.Translation(pos) @ Matrix.Scale(r, 4))
    mesh = bpy.data.meshes.new(f"{P['name']}_Eyes_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"{P['name']}_Eyes", mesh)
    link_to_collection(obj, col)
    set_smooth(obj)
    return obj


def _add_curved_fang(bm, base_pos, length, radius, dir_z, curve_back, curve_in, side):
    segs = 5
    radial_n = 8
    rings = []
    for k in range(segs + 1):
        u = k / segs
        cx = base_pos.x - side * curve_in * (u * u)
        cy = base_pos.y + curve_back * (u * u)
        cz = base_pos.z + dir_z * length * u
        center = Vector((cx, cy, cz))
        rad = radius * ((1.0 - u) ** 1.18)
        if k == segs:
            rings.append([bm.verts.new(center)])
        else:
            ring = []
            for j in range(radial_n):
                ang = j * (2.0 * math.pi / radial_n)
                ring.append(bm.verts.new(center + Vector((math.cos(ang)*rad*0.85, math.sin(ang)*rad, 0.0))))
            rings.append(ring)

    for k in range(segs - 1):
        rA, rB = rings[k], rings[k + 1]
        for j in range(radial_n):
            jn = (j + 1) % radial_n
            bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))
    tip = rings[segs][0]
    for j in range(radial_n):
        jn = (j + 1) % radial_n
        bm.faces.new((rings[segs - 1][j], rings[segs - 1][jn], tip))


def create_teeth_and_tongue(P, J, col):
    s = P["scale"]
    bm_up = bmesh.new()
    bm_lo = bmesh.new()
    rng = np.random.default_rng(P["seed"])

    # ---- UPPER JAW FANGS (attached to Head bone) ----
    # 4 Front incisors + 2 HUGE curved saber canines + 16 razor premolars/molars
    for side in (1.0, -1.0):
        # 2 Front incisors per side
        for ix, iy in ((0.011, -1.348), (0.025, -1.340)):
            _add_curved_fang(bm_up, Vector((ix*side*s, iy*s, 1.032*s)), 0.024*s, 0.0042*s, -1.0, 0.006*s, 0.002*s, side)
        # MASSIVE SABER CANINE!
        _add_curved_fang(bm_up, Vector((0.044*side*s, -1.318*s, 1.035*s)), 0.068*s, 0.0095*s, -1.0, 0.018*s, 0.004*s, side)
        # 8 Serrated upper cheek fangs tapering back along upper lip
        for i in range(8):
            t = i / 7.0
            fx = (0.056 + t * 0.042) * side * s
            fy = (-1.280 + t * 0.220) * s
            fz = (1.038 + t * 0.016) * s
            flen = (0.036 - t * 0.014) * s * float(rng.uniform(0.88, 1.15))
            frad = (0.0062 - t * 0.0018) * s
            _add_curved_fang(bm_up, Vector((fx, fy, fz)), flen, frad, -1.0, 0.010*s, 0.003*s, side)

    # ---- LOWER JAW FANGS (attached to Articulated Jaw bone!) ----
    for side in (1.0, -1.0):
        # 2 Lower incisors per side
        for ix, iy in ((0.010, -1.312), (0.023, -1.304)):
            _add_curved_fang(bm_lo, Vector((ix*side*s, iy*s, 0.878*s)), 0.020*s, 0.0038*s, 1.0, 0.005*s, 0.002*s, side)
        # LARGE LOWER CANINE interlocking just inside upper saber!
        _add_curved_fang(bm_lo, Vector((0.038*side*s, -1.282*s, 0.884*s)), 0.052*s, 0.0080*s, 1.0, 0.014*s, 0.003*s, side)
        # 8 Lower serrated cheek fangs following open mandible slope
        for i in range(8):
            t = i / 7.0
            fx = (0.048 + t * 0.034) * side * s
            fy = (-1.245 + t * 0.215) * s
            fz = (0.896 + t * 0.092) * s
            flen = (0.030 - t * 0.011) * s * float(rng.uniform(0.88, 1.15))
            frad = (0.0052 - t * 0.0014) * s
            _add_curved_fang(bm_lo, Vector((fx, fy, fz)), flen, frad, 1.0, 0.008*s, 0.002*s, side)

    # Convert upper & lower teeth to separate meshes (so lower teeth rotate smoothly with Jaw bone!)
    bmesh.ops.recalc_face_normals(bm_up, faces=bm_up.faces)
    m_up = bpy.data.meshes.new(f"{P['name']}_TeethUpper_Mesh")
    bm_up.to_mesh(m_up)
    bm_up.free()
    obj_up = bpy.data.objects.new(f"{P['name']}_TeethUpper", m_up)
    link_to_collection(obj_up, col)
    set_smooth(obj_up)

    bmesh.ops.recalc_face_normals(bm_lo, faces=bm_lo.faces)
    m_lo = bpy.data.meshes.new(f"{P['name']}_TeethLower_Mesh")
    bm_lo.to_mesh(m_lo)
    bm_lo.free()
    obj_lo = bpy.data.objects.new(f"{P['name']}_TeethLower", m_lo)
    link_to_collection(obj_lo, col)
    set_smooth(obj_lo)

    # Forked wet predator tongue resting inside the lower jaw!
    t_sc = BMeshSculptor()
    t_sc.add_loft(
        [Vector((0.0, -1.04*s, 0.96*s)), Vector((0.0, -1.16*s, 0.935*s)), Vector((0.0, -1.26*s, 0.905*s))],
        [(0.014*s, 0.032*s), (0.012*s, 0.026*s), (0.008*s, 0.016*s)], segs=12, subdiv=2
    )
    # Forked tongue tips
    t_sc.add_loft(
        [Vector((0.006*s, -1.25*s, 0.905*s)), Vector((0.018*s, -1.32*s, 0.892*s))],
        [0.009*s, 0.0035*s], segs=8, subdiv=2, sym=True
    )
    tongue_obj = t_sc.to_object(f"{P['name']}_Tongue", col)
    set_smooth(tongue_obj)
    return obj_up, obj_lo, tongue_obj


# ==============================================================================
# 6. WATERTIGHT SYMMETRIC LOW-POLY CAGE, UVs & CYCLES BAKING (AO + NORMAL)
# ==============================================================================
def keep_largest_shell(obj):
    select_only(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    comps = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        comps.append(comp)
    if len(comps) > 1:
        comps.sort(key=len, reverse=True)
        bmesh.ops.delete(bm, geom=[v for c in comps[1:] for v in c], context='VERTS')
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.data.validate(verbose=False)


def build_lowpoly_and_bake(hp_obj, P, col):
    log("Stage 4/7: Building watertight LowPoly cage, continuous UVs & Baking AO/Normal...")
    t0 = time.time()

    keep_largest_shell(hp_obj)

    lp_data = hp_obj.data.copy()
    lp_data.name = f"{P['name']}_Mesh"
    lp_obj = bpy.data.objects.new(P["name"], lp_data)
    link_to_collection(lp_obj, col)
    select_only(lp_obj)

    vr_lp = lp_obj.modifiers.new("LowVoxel", 'REMESH')
    vr_lp.mode = 'VOXEL'
    vr_lp.voxel_size = P["lowpoly_voxel"] * P["scale"]
    vr_lp.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vr_lp.name)
    keep_largest_shell(lp_obj)
    set_smooth(lp_obj)
    log(f"  Watertight symmetric LowPoly cage: {len(lp_obj.data.polygons):,} clean quads")

    # Continuous Smart UV unwrap (zero UV fragmentation speckles!)
    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- CYCLES BAKING: AO & TANGENT-SPACE NORMAL MAP ----
    res = P["bake_resolution"]
    out_dir = P["output_dir"]
    os.makedirs(out_dir, exist_ok=True)

    ao_img = bpy.data.images.new("Abyssal_AO", width=res, height=res, alpha=False)
    ao_img.colorspace_settings.name = 'Non-Color'
    norm_img = bpy.data.images.new("Abyssal_Normal", width=res, height=res, alpha=False)
    norm_img.colorspace_settings.name = 'Non-Color'

    bake_mat = bpy.data.materials.new("TempBakeMat")
    nt, _ = get_bsdf(bake_mat)
    tex_node = nt.nodes.new('ShaderNodeTexImage')
    tex_node.select = True
    nt.nodes.active = tex_node
    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(bake_mat)

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = False

    hp_obj.hide_viewport = False
    hp_obj.hide_render = False
    lp_obj.hide_viewport = False
    lp_obj.hide_render = False

    bpy.ops.object.select_all(action='DESELECT')
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.032 * P["scale"]
    scene.render.bake.max_ray_distance = 0.070 * P["scale"]
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    log(f"  Baking {res}x{res} Ambient Occlusion ({P['bake_ao_samples']} samples)...")
    tex_node.image = ao_img
    scene.cycles.samples = P["bake_ao_samples"]
    bpy.ops.object.bake(type='AO')
    ao_img.filepath_raw = os.path.join(out_dir, "Abyssal_AO.png")
    ao_img.file_format = 'PNG'
    ao_img.save()

    log(f"  Baking {res}x{res} Tangent-Space Normal Map ({P['bake_normal_samples']} samples)...")
    tex_node.image = norm_img
    scene.cycles.samples = P["bake_normal_samples"]
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    norm_img.filepath_raw = os.path.join(out_dir, "Abyssal_Normal.png")
    norm_img.file_format = 'PNG'
    norm_img.save()

    scene.cycles.use_denoising = True

    # Smooth subdivision for Cycles hero stills (Level 0 fast viewport)
    select_only(lp_obj)
    sub_r = lp_obj.modifiers.new("RenderSubsurf", 'SUBSURF')
    sub_r.levels = 0
    sub_r.render_levels = 1

    hp_obj.hide_viewport = True
    hp_obj.hide_render = True
    log(f"  Retopo, UVs & Baking finished in {time.time()-t0:.1f}s")
    return lp_obj, ao_img, norm_img


# ==============================================================================
# 7. DARK WET CHITIN & BIOLUMINESCENT VEINS SHADER (VFX QUALITY!)
# ==============================================================================
def build_abyssal_materials(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, ao_img, norm_img):
    log("Stage 5/7: Building Dark Wet Chitin + Electric-Cyan Bioluminescent Veins Shaders...")

    # ---- 1. DARK WET CHITIN WITH BIOLUMINESCENT VEINS ----
    chitin_mat = bpy.data.materials.new("AbyssalChitin_Mat")
    nt, bsdf = get_bsdf(chitin_mat)
    out = get_output_node(nt)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-1450, 0)

    ao_node = nt.nodes.new('ShaderNodeTexImage')
    ao_node.image = ao_img
    ao_node.location = (-1120, 320)
    nt.links.new(tc.outputs['UV'], ao_node.inputs['Vector'])

    # Deep Abyssal Obsidian / Petrol-Teal Armored Hide driven by AO
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.location = (-760, 380)
    cr = ao_ramp.color_ramp
    cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22
    cr.elements[0].color = (0.008, 0.012, 0.022, 1.0)    # Deep abyssal ink-black crevices
    cr.elements[1].position = 0.90
    cr.elements[1].color = (0.085, 0.115, 0.145, 1.0)    # Sleek petrol-slate armored ridges
    e1 = cr.elements.new(0.55)
    e1.color = (0.024, 0.036, 0.056, 1.0)                # Dark midnight-navy chitin plates
    nt.links.new(ao_node.outputs['Color'], ao_ramp.inputs['Fac'])

    # Subtle iridescent scale mottling
    mottle = nt.nodes.new('ShaderNodeTexNoise')
    mottle.noise_type = 'FBM'
    mottle.inputs['Scale'].default_value = 8.5
    mottle.inputs['Detail'].default_value = 8.0
    mottle.location = (-1120, 580)
    nt.links.new(tc.outputs['Object'], mottle.inputs['Vector'])

    mottle_ramp = nt.nodes.new('ShaderNodeValToRGB')
    mottle_ramp.location = (-760, 620)
    mottle_ramp.color_ramp.elements[0].position = 0.28
    mottle_ramp.color_ramp.elements[0].color = (0.45, 0.55, 0.72, 1.0)
    mottle_ramp.color_ramp.elements[1].position = 0.72
    mottle_ramp.color_ramp.elements[1].color = (1.0, 0.92, 0.88, 1.0)
    nt.links.new(mottle.outputs['Fac'], mottle_ramp.inputs['Fac'])

    _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.45, loc=(-420, 440))
    nt.links.new(ao_ramp.outputs['Color'], c1a)
    nt.links.new(mottle_ramp.outputs['Color'], c1b)
    nt.links.new(c1out, bsdf.inputs['Base Color'])

    # ---- WET CHITIN ROUGHNESS (AO -> ColorRamp -> Roughness + Sleek Carapace Clearcoat!) ----
    # Deep crevices & rib seams = wet glossy mucus (0.10); Chitin plates = semi-glossy armor (0.28)
    rough_ramp = nt.nodes.new('ShaderNodeValToRGB')
    rough_ramp.location = (-460, 180)
    rough_ramp.color_ramp.elements[0].position = 0.25
    rough_ramp.color_ramp.elements[0].color = (0.09, 0.09, 0.09, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.85
    rough_ramp.color_ramp.elements[1].color = (0.30, 0.30, 0.30, 1.0)
    nt.links.new(ao_node.outputs['Color'], rough_ramp.inputs['Fac'])
    nt.links.new(rough_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    # Metallic-iridescent dark beetle sheen + wet clearcoat + subtle deep-teal subsurface
    bsdf.inputs['Metallic'].default_value = 0.28
    bsdf.inputs['Specular IOR Level'].default_value = 0.75
    bsdf.inputs['Coat Weight'].default_value = 0.85
    bsdf.inputs['Coat Roughness'].default_value = 0.08
    bsdf.inputs['Coat Tint'].default_value = (0.65, 0.88, 1.0, 1.0)
    bsdf.inputs['Subsurface Weight'].default_value = 0.14
    bsdf.inputs['Subsurface Scale'].default_value = 0.015
    bsdf.inputs['Subsurface Radius'].default_value = (0.12, 0.55, 0.85)

    # ---- PULSING BIOLUMINESCENT VEINS (Warped Voronoi Edges + Crevice/Rib Mask!) ----
    # Warp 3D coordinates with organic noise so veins snake biologically across hide & ribs
    warp_n = nt.nodes.new('ShaderNodeTexNoise')
    warp_n.inputs['Scale'].default_value = 7.5
    warp_n.inputs['Detail'].default_value = 5.0
    warp_n.location = (-1380, -180)
    nt.links.new(tc.outputs['Object'], warp_n.inputs['Vector'])

    warp_mix = nt.nodes.new('ShaderNodeMix')
    warp_mix.data_type = 'VECTOR'
    warp_mix.inputs[0].default_value = 0.22
    warp_mix.location = (-1180, -140)
    v_in = [i for i in warp_mix.inputs if i.type == 'VECTOR']
    v_out = [o for o in warp_mix.outputs if o.type == 'VECTOR'][0]
    nt.links.new(tc.outputs['Object'], v_in[0])
    nt.links.new(warp_n.outputs['Color'], v_in[1])

    vein_vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vein_vor.feature = 'DISTANCE_TO_EDGE'
    vein_vor.inputs['Scale'].default_value = 9.5
    vein_vor.location = (-980, -140)
    nt.links.new(v_out, vein_vor.inputs['Vector'])

    # Sharp glowing filament line where Distance -> 0
    vein_mask = nt.nodes.new('ShaderNodeValToRGB')
    vein_mask.location = (-740, -140)
    vein_mask.color_ramp.elements[0].position = 0.000
    vein_mask.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    vein_mask.color_ramp.elements[1].position = 0.036
    vein_mask.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vein_vor.outputs['Distance'], vein_mask.inputs['Fac'])

    # Secondary large organic patch mask so veins cluster naturally in ribcage, neck, legs & tail
    patch_n = nt.nodes.new('ShaderNodeTexNoise')
    patch_n.inputs['Scale'].default_value = 2.6
    patch_n.inputs['Detail'].default_value = 4.0
    patch_n.location = (-980, -340)
    nt.links.new(tc.outputs['Object'], patch_n.inputs['Vector'])

    patch_ramp = nt.nodes.new('ShaderNodeValToRGB')
    patch_ramp.location = (-740, -340)
    patch_ramp.color_ramp.elements[0].position = 0.36
    patch_ramp.color_ramp.elements[0].color = (0.08, 0.08, 0.08, 1.0)
    patch_ramp.color_ramp.elements[1].position = 0.64
    patch_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(patch_n.outputs['Fac'], patch_ramp.inputs['Fac'])

    # Combine vein filament * patch mask + subtle glow in deep ribcage/crevice AO!
    mul_vein = nt.nodes.new('ShaderNodeMath')
    mul_vein.operation = 'MULTIPLY'
    mul_vein.location = (-480, -180)
    nt.links.new(vein_mask.outputs['Color'], mul_vein.inputs[0])
    nt.links.new(patch_ramp.outputs['Color'], mul_vein.inputs[1])

    # Named Pulse Multiplier node so the animation script can pulse the bioluminescence with breathing!
    pulse_node = nt.nodes.new('ShaderNodeValue')
    pulse_node.name = "BioPulseStrength"
    pulse_node.label = "BioPulseStrength"
    pulse_node.outputs[0].default_value = 4.2
    pulse_node.location = (-480, -340)

    emit_mul = nt.nodes.new('ShaderNodeMath')
    emit_mul.operation = 'MULTIPLY'
    emit_mul.location = (-260, -240)
    nt.links.new(mul_vein.outputs['Value'], emit_mul.inputs[0])
    nt.links.new(pulse_node.outputs[0], emit_mul.inputs[1])

    # Electric Cyan-Turquoise Emission Color
    bsdf.inputs['Emission Color'].default_value = (0.04, 0.85, 1.0, 1.0)
    nt.links.new(emit_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    # ---- BAKED NORMAL MAP + RIDGED MULTIFRACTAL MICRO-SCALES ----
    norm_tex = nt.nodes.new('ShaderNodeTexImage')
    norm_tex.image = norm_img
    norm_tex.location = (-1120, -560)
    nt.links.new(tc.outputs['UV'], norm_tex.inputs['Vector'])

    norm_map = nt.nodes.new('ShaderNodeNormalMap')
    norm_map.inputs['Strength'].default_value = 1.25
    norm_map.location = (-760, -560)
    nt.links.new(norm_tex.outputs['Color'], norm_map.inputs['Color'])

    ridged = nt.nodes.new('ShaderNodeTexNoise')
    ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 72.0
    ridged.inputs['Detail'].default_value = 7.0
    ridged.inputs['Roughness'].default_value = 0.60
    ridged.location = (-760, -760)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.34
    bump.inputs['Distance'].default_value = 0.004
    bump.location = (-360, -600)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(norm_map.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(chitin_mat)

    # ---- 2. GLOWING ELECTRIC-CYAN ABYSSAL EYES ----
    eye_mat = bpy.data.materials.new("AbyssalEyes_Mat")
    ent, ebsdf = get_bsdf(eye_mat)
    eout = get_output_node(ent)
    ent.links.new(ebsdf.outputs['BSDF'], eout.inputs['Surface'])

    # Layer Weight Fresnel so edges are dark glossy obsidian while centers burn glowing cyan!
    lw = ent.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.45
    eramp = ent.nodes.new('ShaderNodeValToRGB')
    eramp.color_ramp.elements[0].position = 0.0
    eramp.color_ramp.elements[0].color = (0.18, 0.96, 1.0, 1.0)
    eramp.color_ramp.elements[1].position = 0.72
    eramp.color_ramp.elements[1].color = (0.01, 0.08, 0.16, 1.0)
    ent.links.new(lw.outputs['Facing'], eramp.inputs['Fac'])
    ent.links.new(eramp.outputs['Color'], ebsdf.inputs['Emission Color'])

    ebsdf.inputs['Base Color'].default_value = (0.008, 0.015, 0.025, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.02
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Coat Roughness'].default_value = 0.01
    ebsdf.inputs['Emission Strength'].default_value = 7.5
    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(eye_mat)

    # ---- 3. TRANSLUCENT BONE-IVORY PREDATOR FANGS ----
    teeth_mat = bpy.data.materials.new("AbyssalTeeth_Mat")
    tnt, tbsdf = get_bsdf(teeth_mat)
    tout = get_output_node(tnt)
    tnt.links.new(tbsdf.outputs['BSDF'], tout.inputs['Surface'])
    tbsdf.inputs['Base Color'].default_value = (0.76, 0.74, 0.64, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.14
    tbsdf.inputs['Coat Weight'].default_value = 0.65
    tbsdf.inputs['Coat Roughness'].default_value = 0.05
    tbsdf.inputs['Subsurface Weight'].default_value = 0.30
    tbsdf.inputs['Subsurface Scale'].default_value = 0.012
    tbsdf.inputs['Subsurface Radius'].default_value = (0.75, 0.85, 0.90)
    for t_obj in (teeth_up, teeth_lo):
        t_obj.data.materials.clear()
        t_obj.data.materials.append(teeth_mat)

    # ---- 4. WET DARK CRIMSON-VIOLET TONGUE ----
    tongue_mat = bpy.data.materials.new("AbyssalTongue_Mat")
    gnt, gbsdf = get_bsdf(tongue_mat)
    gout = get_output_node(gnt)
    gnt.links.new(gbsdf.outputs['BSDF'], gout.inputs['Surface'])
    gbsdf.inputs['Base Color'].default_value = (0.14, 0.025, 0.065, 1.0)
    gbsdf.inputs['Roughness'].default_value = 0.10
    gbsdf.inputs['Coat Weight'].default_value = 0.90
    gbsdf.inputs['Coat Roughness'].default_value = 0.04
    gbsdf.inputs['Subsurface Weight'].default_value = 0.40
    gbsdf.inputs['Subsurface Scale'].default_value = 0.015
    tongue_obj.data.materials.clear()
    tongue_obj.data.materials.append(tongue_mat)


# ==============================================================================
# 8. COMPLETE QUADRUPED RIG (SPINE, JAW, 6-BONE WHIP TAIL, 4 DIGITIGRADE LEGS)
# ==============================================================================
def build_quadruped_rig(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, P, J, col):
    log("Stage 6/7: Building Complete Quadruped Rig (Articulated Jaw, 6-Bone Whip Tail, 4 Legs) + Shape Keys...")
    s = P["scale"]

    arm_data = bpy.data.armatures.new(f"{P['name']}_Armature")
    arm_data.display_type = 'OCTAHEDRAL'
    arm_obj = bpy.data.objects.new(f"{P['name']}_Rig", arm_data)
    arm_obj.show_in_front = True
    link_to_collection(arm_obj, col)

    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head = head
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, -0.05*s, 0))
        if parent is not None:
            b.parent = parent
            b.use_connect = connect
        return b

    # Spine -> Neck -> Head -> Articulated Jaw
    b_pelvis  = add_bone("Pelvis",   J["pelvis"],    J["lumbar"])
    b_spine1  = add_bone("Spine_01", J["lumbar"],    J["mid_spine"], b_pelvis, True)
    b_chest   = add_bone("Chest",    J["mid_spine"], J["withers"],   b_spine1, True)
    b_neck1   = add_bone("Neck_01",  J["withers"],   J["neck_mid"],  b_chest,  True)
    b_neck2   = add_bone("Neck_02",  J["neck_mid"],  J["head_base"], b_neck1,  True)
    b_head    = add_bone("Head",     J["head_base"], J["snout_tip"], b_neck2,  True)
    b_jaw     = add_bone("Jaw",      J["jaw_hinge"], J["jaw_tip"],   b_head,   False)

    # 6-Bone Whip Tail chain (Pelvis -> Tail_01..Tail_06)
    b_t1 = add_bone("Tail_01", J["tail_0"], J["tail_1"], b_pelvis, False)
    b_t2 = add_bone("Tail_02", J["tail_1"], J["tail_2"], b_t1,     True)
    b_t3 = add_bone("Tail_03", J["tail_2"], J["tail_3"], b_t2,     True)
    b_t4 = add_bone("Tail_04", J["tail_3"], J["tail_4"], b_t3,     True)
    b_t5 = add_bone("Tail_05", J["tail_4"], J["tail_5"], b_t4,     True)
    add_bone("Tail_06", J["tail_5"], J["tail_tip"], b_t5, True)

    # 4 Symmetric Digitigrade Predator Legs
    for side_tag, sign in (("L", 1.0), ("R", -1.0)):
        def M(v):
            return Vector((v.x * sign, v.y, v.z))

        # Front Leg (parented to Chest)
        bf_sc = add_bone(f"Front_Scapula.{side_tag}", M(J["f_scapula"]),  M(J["f_shoulder"]), b_chest, False)
        bf_up = add_bone(f"Front_Upper.{side_tag}",   M(J["f_shoulder"]), M(J["f_elbow"]),    bf_sc,   True)
        bf_lo = add_bone(f"Front_Lower.{side_tag}",   M(J["f_elbow"]),    M(J["f_wrist"]),    bf_up,   True)
        bf_pw = add_bone(f"Front_Paw.{side_tag}",     M(J["f_wrist"]),    M(J["f_paw"]),      bf_lo,   True)
        add_bone(f"Front_Claws.{side_tag}",           M(J["f_paw"]),      M(J["f_claws"]),    bf_pw,   True)

        # Hind Leg (parented to Pelvis)
        bh_th = add_bone(f"Hind_Thigh.{side_tag}",    M(J["h_hip"]),      M(J["h_knee"]),     b_pelvis, False)
        bh_sh = add_bone(f"Hind_Shin.{side_tag}",     M(J["h_knee"]),     M(J["h_hock"]),     bh_th,    True)
        bh_mt = add_bone(f"Hind_Hock.{side_tag}",     M(J["h_hock"]),     M(J["h_paw"]),      bh_sh,    True)
        add_bone(f"Hind_Claws.{side_tag}",            M(J["h_paw"]),      M(J["h_claws"]),    bh_mt,    True)

    bpy.ops.object.mode_set(mode='OBJECT')

    # Parent main body with Automatic Weights
    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    arm_mod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod:
        bpy.ops.object.modifier_move_to_index(modifier=arm_mod.name, index=0)

    # Rigidly skin Eyes & Upper Teeth to Head; Lower Teeth & Tongue to Jaw!
    def bind_rigid(obj, bone_name):
        select_only(obj)
        vg = obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
        am = obj.modifiers.new("Armature", 'ARMATURE')
        am.object = arm_obj
        obj.parent = arm_obj

    bind_rigid(eyes_obj,   "Head")
    bind_rigid(teeth_up,   "Head")
    bind_rigid(teeth_lo,   "Jaw")
    bind_rigid(tongue_obj, "Jaw")

    # ---- SHAPE KEYS: Visceral Ribcage Breathing + Snarl Lip/Nostril Flare ----
    select_only(lp_obj)
    lp_obj.shape_key_add(name='Basis', from_mix=False)
    sk_breath = lp_obj.shape_key_add(name='Breathing', from_mix=False)
    sk_snarl  = lp_obj.shape_key_add(name='Snarl_Flare', from_mix=False)

    chest_c = Vector((0.0, -0.22 * s, 0.94 * s))
    snout_c = Vector((0.0, -1.20 * s, 1.05 * s))

    for i, v in enumerate(lp_obj.data.vertices):
        co = v.co.copy()
        # Breathing: inflate deep ribcage laterally & drop sternum slightly
        dc = co - chest_c
        wb = math.exp(-((dc.x / (0.28 * s)) ** 2 + (dc.y / (0.36 * s)) ** 2 + (dc.z / (0.24 * s)) ** 2))
        b_co = co.copy()
        b_co.x += math.copysign(0.030 * s, co.x) * wb * min(1.0, abs(co.x) / (0.06 * s))
        b_co.z -= 0.018 * s * wb * (1.0 if co.z < 0.96 * s else -0.6)
        sk_breath.data[i].co = b_co

        # Snarl_Flare: curl upper lip & flare nostrils upward revealing saber canines!
        ds = co - snout_c
        ws = math.exp(-((ds.x / (0.11 * s)) ** 2 + (ds.y / (0.16 * s)) ** 2 + (ds.z / (0.065 * s)) ** 2))
        s_co = co.copy()
        if co.z > 1.00 * s:
            s_co.z += 0.022 * s * ws
            s_co.x += math.copysign(0.012 * s, co.x) * ws
        sk_snarl.data[i].co = s_co

    sk_breath.value = 0.0
    sk_snarl.value = 0.0
    return arm_obj


# ==============================================================================
# 9. DRAMATIC ABYSSAL STUDIO LIGHTING, 4 PREVIEWS & EXPORT
# ==============================================================================
def setup_studio_lighting(col, P):
    s = P["scale"]

    world = bpy.data.worlds.new("AbyssalVFX_World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (0.005, 0.008, 0.014, 1.0)
        bg.inputs['Strength'].default_value = 0.45

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) * s
        lo.rotation_euler = (Vector(target) * s - lo.location).to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(lo, col)
        return lo

    # 1. Crisp Overhead-Front Studio Key (catches dark wet chitin & saber fangs)
    add_area("KeyLight",       ( 1.6, -2.5, 2.6), (0.0, -0.35, 0.85), energy=360, size=1.2, color=(0.92, 0.96, 1.0))
    # 2. Intense Electric-Cyan Back Rim (illuminates dorsal spines, whip-tail & armored silhouette!)
    add_area("RimLight_Cyan",  (-2.2,  1.6, 2.2), (0.0,  0.25, 0.95), energy=650, size=1.1, color=(0.25, 0.85, 1.0))
    # 3. Warm Amber-Violet Counter Rim (sculpts leg muscles & ribs with dramatic depth!)
    add_area("RimLight_Warm",  ( 2.4,  1.0, 1.8), (0.0,  0.10, 0.80), energy=420, size=1.2, color=(1.0, 0.58, 0.35))
    # 4. Subtle Ground-Level Front Fill (keeps dark paws, claws & open jaw interior readable)
    add_area("FillLight_Low",  (-1.4, -2.4, 0.55), (0.0, -0.30, 0.72), energy=115, size=1.8, color=(0.70, 0.82, 1.0))


def render_camera_shot(cam_obj, loc, target, lens, filepath, res, samples):
    cam_obj.location = Vector(loc)
    cam_obj.rotation_euler = (Vector(target) - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
    cam_obj.data.lens = lens

    scene = bpy.context.scene
    scene.camera = cam_obj
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.render.filepath = filepath
    scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    log(f"  Rendered -> {filepath}")


def main():
    t_start = time.time()
    P = CREATURE_PARAMS
    os.makedirs(P["output_dir"], exist_ok=True)
    log(f"Starting Procedural Abyssal Hound Sculptor -> {P['output_dir']}")

    reset_scene()
    col_creature = ensure_collection("Creature")
    col_studio = ensure_collection("Studio")
    J = build_joint_map(P)

    # 1. Solid BMesh anatomical sculpt + Voxel Remesh fusion
    hp_obj = sculpt_abyssal_hound_bmesh(P, J, col_creature)

    # 2. Carving & NumPy armored chitin/muscle sculpt + Brush alpha
    carve_and_sculpt_chitin(hp_obj, P, J)
    generate_chitin_brush_alpha(P["output_dir"])

    # 3. 6 Glowing Eyes, 44 Fangs (4 Sabers) & Forked Tongue
    eyes_obj = create_eyes(P, J, col_creature)
    teeth_up, teeth_lo, tongue_obj = create_teeth_and_tongue(P, J, col_creature)

    # 4. Watertight LowPoly Cage, UVs & Cycles Baking (AO + Normal)
    lp_obj, ao_img, norm_img = build_lowpoly_and_bake(hp_obj, P, col_creature)

    # 5. Dark Wet Chitin + Electric-Cyan Bioluminescent Veins Shaders
    build_abyssal_materials(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, ao_img, norm_img)

    # 6. Complete Quadruped Armature Rig + Shape Keys
    arm_obj = build_quadruped_rig(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, P, J, col_creature)

    # 7. Lighting, Save .blend, Export .glb & Render 4 Hero Previews
    log("Stage 7/7: Lighting, saving .blend/.glb & rendering 4 studio previews...")
    setup_studio_lighting(col_studio, P)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    link_to_collection(cam_obj, col_studio)

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass

    blend_path = os.path.join(P["output_dir"], f"{P['name']}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    log(f"  Saved Blender project -> {blend_path}")

    s = P["scale"]
    res = P["render_resolution"]
    smp = P["render_samples"]

    # View 1: Hero Head & Jaws Close-Up (6 glowing eyes, horns, saber fangs & forked tongue!)
    render_camera_shot(
        cam_obj,
        loc=(0.55*s, -1.95*s, 1.18*s),
        target=(0.0, -1.12*s, 1.04*s),
        lens=62,
        filepath=os.path.join(P["output_dir"], "preview_01_head_closeup.png"),
        res=res, samples=smp
    )

    # View 2: Full Body Front 3/4 (shows armored silhouette, ribs, 4 legs & curling whip-tail!)
    render_camera_shot(
        cam_obj,
        loc=(2.35*s, -2.55*s, 1.18*s),
        target=(0.0, 0.10*s, 0.78*s),
        lens=44,
        filepath=os.path.join(P["output_dir"], "preview_02_front_34.png"),
        res=res, samples=smp
    )

    # View 3: Full Side Profile (shows digitigrade leg anatomy, 11 dorsal spines & 1.35m whip-tail!)
    render_camera_shot(
        cam_obj,
        loc=(3.65*s, 0.25*s, 1.02*s),
        target=(0.0, 0.25*s, 0.80*s),
        lens=46,
        filepath=os.path.join(P["output_dir"], "preview_03_side_profile.png"),
        res=res, samples=smp
    )

    # View 4: Low Aggressive Front-Rear Stalking Angle (dramatic dorsal armor & bioluminescent veins!)
    render_camera_shot(
        cam_obj,
        loc=(-2.05*s, -2.35*s, 0.65*s),
        target=(0.0, -0.15*s, 0.86*s),
        lens=42,
        filepath=os.path.join(P["output_dir"], "preview_04_low_predator.png"),
        res=res, samples=smp
    )

    if P["export_glb"]:
        glb_path = os.path.join(P["output_dir"], f"{P['name']}.glb")
        bpy.ops.object.select_all(action='DESELECT')
        for o in (arm_obj, lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj):
            o.select_set(True)
        bpy.context.view_layer.objects.active = lp_obj
        try:
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format='GLB',
                use_selection=True,
                export_apply=False,
                export_skins=True,
                export_morph=True,
            )
            log(f"  Exported GLB -> {glb_path}")
        except Exception as e:
            log(f"  GLB export skipped: {e}")

    log(f"ALL DONE AbyssalHound in {time.time() - t_start:.1f}s!")


if __name__ == "__main__":
    main()
