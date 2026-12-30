"""
Procedural 3-Headed Abyssal Hydra Serpent ("HydraSerpent_VFX") Sculptor for Blender 5.1+
Pipeline v4 VFX Pro:
  1. BMesh Organic Serpentine Sculptor:
     - Massive coiled serpent body resting firmly on Z=0 (~4.5m uncoiled length) with barbed rattle tail
     - Rising muscular trunk trifurcating organically into 3 distinct sinuous cobra-viper necks
     - 3 Sculpted Viper/Dragon Heads (Central Alpha + Left & Right Flanking Heads) with flared
       cobra hoods, swept horns, articulated open jaws, ventral belly scutes & dorsal spines
     - High-Poly Voxel Remesh DynaMesh fusion (~280k verts) + NumPy diamond viper scales & hood ribs
  2. 6 Slit-Pupil Amber Reptile Eyes + 3 Sets of Curved Venom Fangs (60+ teeth) + 3 Forked Tongues
     + Elastic Venom/Slime Strands bridging all 3 roaring jaws + dripping venom droplets!
  3. Watertight Low-Poly Cage + Clean Continuous UVs + Cycles Baking (AO + Normal Map 1536x1536)
  4. Iridescent Dark Emerald-Obsidian Viper Scale Shader (Broken Wet Specularity + Ventral Ochre Belly
     + Venom-Green Translucent Slime Shader + Glowing Amber Slit-Pupil Eyes)
  5. Complete Multi-Head Serpentine Armature Rig (Trunk, Coiled Tail, 3 Independent 4-Bone Necks,
     3 Heads & 3 Articulated Jaws with Elastic Venom Skinning!) + Shape Keys ('Hiss_Hood_Flare')
  6. Dramatic Studio Rim Lighting, 4 Hero Cycles Previews, .blend Save & .glb Export

Usage:
  E:\blender.exe --factory-startup --background --python sculpt_hydra_serpent.py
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
    "name": "HydraSerpent_VFX",
    "seed": 303,
    "scale": 1.0,                     # ~2.12m towering coiled 3-headed hydra
    "voxel_size": 0.0058,             # High-Poly DynaMesh (~270k-300k verts)
    "lowpoly_voxel": 0.0110,          # Watertight clean quad cage (~72k quads)
    "scale_relief_strength": 0.0044,  # Diamond viper scale sculpt depth
    "crease_sharpen_strength": 0.0062,
    "bake_resolution": 1536,
    "bake_ao_samples": 24,
    "bake_normal_samples": 12,
    "render_resolution": 960,
    "render_samples": 48,
    "export_glb": True,
    "output_dir": os.path.join(os.path.dirname(os.path.abspath(__file__)), "output"),
}


# ==============================================================================
# 1. SCENE RESET & BLENDER 5.1 SAFE UTILITIES
# ==============================================================================
def log(msg):
    print(f"[HydraSculptor] {msg}", flush=True)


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
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_indirect = 10.0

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
    c_in = [i for i in node.inputs if i.type == 'RGBA']
    c_out = [o for o in node.outputs if o.type == 'RGBA']
    fac_in.default_value = factor
    return node, fac_in, c_in[0], c_in[1], c_out[0]


def set_smooth(obj):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
        obj.data.update()


# ==============================================================================
# 2. HYDRA SERPENTINE JOINT MAP (Coiled Base + Rising Trunk + 3 Independent Heads!)
# ==============================================================================
def build_hydra_joint_map(P):
    """
    Convention: -Y = Forward (facing camera) | +Y = Back | +X = Left | +Z = Up (Ground = 0)
    """
    s = P["scale"]

    def V(x, y, z):
        return Vector((x * s, y * s, z * s))

    # Coiled base spiral on ground (Tail Tip -> Outer Coil -> Inner Coil -> Rising Trunk -> Split)
    tail_pts = [
        V( 0.88,  0.52, 0.42),  # Tail tip raised menacingly at back-left!
        V( 0.82,  0.65, 0.14),
        V( 0.56,  0.76, 0.10),
        V( 0.12,  0.82, 0.13),
        V(-0.42,  0.70, 0.16),
        V(-0.68,  0.30, 0.18),
        V(-0.62, -0.22, 0.20),
        V(-0.24, -0.50, 0.22),
        V( 0.28, -0.44, 0.24),
        V( 0.50, -0.02, 0.27),
        V( 0.30,  0.36, 0.34),
        V( 0.00,  0.38, 0.46),  # Base of rising serpentine trunk!
    ]

    trunk_pts = [
        V( 0.00,  0.38, 0.46),  # Trunk base
        V( 0.00,  0.22, 0.68),  # Lower rising chest
        V( 0.00,  0.04, 0.90),  # Mid muscular trunk
        V( 0.00, -0.04, 1.08),  # Trifurcation shoulder hub!
    ]

    # 3 Distinct Serpentine Necks branching organically from the trifurcation hub!
    # Each head entry has: neck_pts (5 pts), head_scale, yaw_deg, pitch_deg, jaw_open_deg
    heads = {
        # CENTRAL ALPHA HEAD (Tallest, dominant forward strike!)
        "C": {
            "neck_pts": [
                V( 0.00, -0.04, 1.08),
                V( 0.00,  0.08, 1.38),
                V( 0.00,  0.12, 1.68),
                V( 0.00, -0.02, 1.94),
                V( 0.00, -0.20, 2.02),  # Head base C
            ],
            "head_scale": 1.12 * s,
            "yaw_deg": 0.0,
            "pitch_deg": -8.0,
            "jaw_open_deg": 28.0,
        },
        # LEFT FLANKING HEAD (S-curved gracefully outward to +X, stalking lower & angled in!)
        "L": {
            "neck_pts": [
                V( 0.12, -0.02, 1.04),
                V( 0.36,  0.08, 1.24),
                V( 0.56,  0.14, 1.48),
                V( 0.54,  0.02, 1.70),
                V( 0.46, -0.18, 1.72),  # Head base L
            ],
            "head_scale": 0.92 * s,
            "yaw_deg": -24.0,
            "pitch_deg": -6.0,
            "jaw_open_deg": 22.0,
        },
        # RIGHT FLANKING HEAD (Asymmetric higher coil outward to -X, poised ready to strike!)
        "R": {
            "neck_pts": [
                V(-0.12, -0.02, 1.04),
                V(-0.35,  0.10, 1.28),
                V(-0.54,  0.18, 1.56),
                V(-0.52,  0.04, 1.78),
                V(-0.42, -0.16, 1.80),  # Head base R
            ],
            "head_scale": 0.94 * s,
            "yaw_deg": 22.0,
            "pitch_deg": -10.0,
            "jaw_open_deg": 24.0,
        },
    }

    # Precompute head local-to-world transform matrices for eyes, fangs, tongues, slime & rig!
    for tag, h in heads.items():
        base = h["neck_pts"][-1]
        # Head local frame: +X = head left, -Y = forward along snout, +Z = up
        rot = Euler((math.radians(h["pitch_deg"]), 0.0, math.radians(h["yaw_deg"])), 'XYZ').to_matrix().to_4x4()
        h["xform"] = Matrix.Translation(base) @ rot
        hs = h["head_scale"]
        h["snout_tip"] = h["xform"] @ Vector((0.0, -0.36 * hs, -0.02 * hs))
        h["jaw_hinge"] = h["xform"] @ Vector((0.0, -0.04 * hs, -0.055 * hs))
        jaw_rot = Matrix.Rotation(math.radians(h["jaw_open_deg"]), 4, 'X')
        h["jaw_xform"] = Matrix.Translation(h["jaw_hinge"]) @ rot @ jaw_rot
        h["jaw_tip"] = h["jaw_xform"] @ Vector((0.0, -0.29 * hs, -0.015 * hs))
        h["eyes"] = [
            {"pos": h["xform"] @ Vector(( 0.074 * hs, -0.145 * hs, 0.042 * hs)), "radius": 0.024 * hs, "side":  1.0},
            {"pos": h["xform"] @ Vector((-0.074 * hs, -0.145 * hs, 0.042 * hs)), "radius": 0.024 * hs, "side": -1.0},
        ]

    return {"tail_pts": tail_pts, "trunk_pts": trunk_pts, "heads": heads}


# ==============================================================================
# 3. BMESH SERPENTINE SCULPTOR (COILED BODY, 3 COBRA HOODS, VENTRAL SCUTES!)
# ==============================================================================
class BMeshSculptor:
    def __init__(self):
        self.bm = bmesh.new()

    def add_ellipsoid(self, pos, scale_xyz, rot_mat=None, u_seg=16, v_seg=10):
        rm = rot_mat if rot_mat is not None else Matrix.Identity(4)
        mat = Matrix.Translation(pos) @ rm @ Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
        bmesh.ops.create_uvsphere(self.bm, u_segments=u_seg, v_segments=v_seg, radius=1.0, matrix=mat)

    def add_loft(self, points, radii_xy, segs=18, subdiv=3, cap_ends=True, up_hint=Vector((0, 0, 1))):
        n = len(points)
        if n < 2:
            return
        r_pairs = [(float(r[0]), float(r[1])) if isinstance(r, (tuple, list)) else (float(r), float(r)) for r in radii_xy]

        dense_pts, dense_rad = [], []
        for i in range(n - 1):
            p0 = points[max(0, i - 1)]
            p1, p2 = points[i], points[i + 1]
            p3 = points[min(n - 1, i + 2)]
            r1, r2 = r_pairs[i], r_pairs[i + 1]
            steps = subdiv if i < n - 2 else subdiv + 1
            for k in range(steps):
                t = k / float(subdiv)
                t2, t3 = t * t, t * t * t
                p = 0.5 * (
                    (2.0 * p1) +
                    (-p0 + p2) * t +
                    (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                    (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                dense_pts.append(p)
                dense_rad.append((max(0.004, r1[0]*(1-t)+r2[0]*t), max(0.004, r1[1]*(1-t)+r2[1]*t)))

        m = len(dense_pts)
        tangents = []
        for i in range(m):
            tv = (dense_pts[1]-dense_pts[0]) if i == 0 else ((dense_pts[-1]-dense_pts[-2]) if i == m-1 else (dense_pts[i+1]-dense_pts[i-1]))
            tangents.append(tv.normalized() if tv.length > 1e-6 else Vector((0, 0, 1)))

        ref = up_hint if abs(tangents[0].dot(up_hint)) < 0.85 else Vector((0, 1, 0))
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
            ring = [self.bm.verts.new(dense_pts[i] + norm*(math.cos(j*2*math.pi/segs)*rx) + binorm*(math.sin(j*2*math.pi/segs)*ry)) for j in range(segs)]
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

    def to_object(self, name, col):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name + "_RawMesh")
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        link_to_collection(obj, col)
        return obj


def _add_viper_head(sc, h, s):
    """Sculpts one complete armored viper-dragon head with flared cobra hood, horns & open jaw."""
    xf = h["xform"]
    jxf = h["jaw_xform"]
    hs = h["head_scale"]

    def W(x, y, z):
        return xf @ Vector((x * hs, y * hs, z * hs))

    def JW(x, y, z):
        return jxf @ Vector((x * hs, y * hs, z * hs))

    # 1. Angular Viper Cranium -> Tapered Armored Snout (diamond viper head!)
    sc.add_loft(
        [W(0, 0.04, 0.01), W(0, -0.08, 0.03), W(0, -0.22, 0.015), W(0, -0.35, -0.015)],
        [(0.082*hs, 0.112*hs), (0.078*hs, 0.128*hs), (0.056*hs, 0.088*hs), (0.036*hs, 0.048*hs)],
        segs=18, subdiv=3, up_hint=Vector((0, 0, 1))
    )

    # 2. Sharp Nasal Ridge + Swept Brow Armor Visors + Twin Curved Crown Horns!
    sc.add_loft([W(0, -0.34, 0.022), W(0, -0.18, 0.082), W(0, 0.02, 0.095)],
                [(0.022*hs, 0.025*hs), (0.028*hs, 0.036*hs), (0.032*hs, 0.045*hs)], segs=12, subdiv=2)
    for side in (1.0, -1.0):
        # Sharp angry viper brow ridge overhanging each eye
        sc.add_loft(
            [W(0.035*side, -0.24, 0.052), W(0.082*side, -0.15, 0.076), W(0.115*side, -0.03, 0.078)],
            [0.022*hs, 0.028*hs, 0.032*hs], segs=10, subdiv=2
        )
        # Swept-back curved venomous dragon horns!
        sc.add_loft(
            [W(0.068*side, -0.04, 0.072), W(0.145*side, 0.09, 0.135), W(0.185*side, 0.24, 0.165)],
            [0.032*hs, 0.024*hs, 0.009*hs], segs=10, subdiv=2
        )
        # Secondary cheek horn / venom gland flare
        sc.add_loft(
            [W(0.092*side, -0.06, -0.005), W(0.150*side, 0.05, 0.012), W(0.165*side, 0.15, 0.028)],
            [0.034*hs, 0.024*hs, 0.009*hs], segs=10, subdiv=2
        )
        # Upper jaw side lip arches
        sc.add_loft(
            [W(0.016*side, -0.35, -0.02), W(0.060*side, -0.25, -0.015), W(0.092*side, -0.11, -0.01), W(0.098*side, -0.02, -0.01)],
            [0.020*hs, 0.026*hs, 0.030*hs, 0.035*hs], segs=10, subdiv=2
        )

    # 3. Articulated Open Lower Mandible (built in jaw's rotated frame so Jaw bone aligns cleanly!)
    for side in (1.0, -1.0):
        sc.add_loft(
            [JW(0.078*side, 0.00, 0.00), JW(0.064*side, -0.13, -0.008), JW(0.038*side, -0.24, -0.012), JW(0.014*side, -0.29, -0.012)],
            [0.030*hs, 0.025*hs, 0.022*hs, 0.019*hs], segs=10, subdiv=2
        )
    # Chin & throat floor under jaw
    sc.add_loft(
        [JW(0, -0.285, -0.015), JW(0, -0.15, -0.018), JW(0, 0.02, -0.012)],
        [(0.020*hs, 0.032*hs), (0.026*hs, 0.056*hs), (0.042*hs, 0.076*hs)], segs=12, subdiv=2
    )


def sculpt_hydra_bmesh(P, J, col):
    log("Stage 1/7: Building solid 3-Headed Hydra Serpent BMesh (Coiled Body, 3 Cobra Hoods, Ventral Scutes & Spines)...")
    t0 = time.time()
    s = P["scale"]
    sc = BMeshSculptor()

    # ---- A. MASSIVE COILED SERPENT BODY & RAISED BARBED TAIL ----
    tail_pts = J["tail_pts"]
    n_t = len(tail_pts)
    tail_rads = []
    for i in range(n_t):
        u = i / float(n_t - 1)  # 0 = raised tail tip, 1 = trunk base
        # Thick muscular coil tapering cleanly to lethal whip-tail tip
        r_v = (0.016 + 0.165 * (u ** 0.78)) * s
        r_h = (0.016 + 0.195 * (u ** 0.75)) * s  # Slightly flatter wider belly resting on ground!
        tail_rads.append((r_v, r_h))
    sc.add_loft(tail_pts, tail_rads, segs=22, subdiv=3, up_hint=Vector((0, 0, 1)))

    # Barbed tail stinger / rattle crest at tail_pts[0]
    t0_p, t1_p = tail_pts[0], tail_pts[1]
    t_dir = (t0_p - t1_p).normalized()
    sc.add_loft(
        [t1_p.lerp(t0_p, 0.5), t0_p, t0_p + t_dir * 0.16 * s],
        [(0.030*s, 0.032*s), (0.038*s, 0.068*s), (0.009*s, 0.009*s)], segs=10, subdiv=2
    )

    # ---- B. RISING MUSCULAR TRUNK & TRIFURCATION CHEST ----
    trunk_pts = J["trunk_pts"]
    trunk_rads = [
        (0.185*s, 0.215*s),  # Heavy coiled base transition
        (0.175*s, 0.205*s),  # Muscular lower chest
        (0.185*s, 0.235*s),  # Broad swelling trifurcation thorax
        (0.165*s, 0.245*s),  # Wide muscular 3-neck shoulder yoke!
    ]
    sc.add_loft(trunk_pts, trunk_rads, segs=22, subdiv=3, up_hint=Vector((0, 1, 0)))

    # Transverse Ventral Belly Scutes (broad ribbed snake belly plates up the rising chest!)
    for i in range(11):
        u = i / 10.0
        # Interpolate along rising trunk front
        idx = min(2, int(u * 3))
        lu = u * 3 - idx
        cp = trunk_pts[idx].lerp(trunk_pts[idx + 1], lu)
        sc_w = (0.165 + 0.055 * math.sin(u * math.pi)) * s
        sc.add_ellipsoid(cp + Vector((0, -0.155*s, 0)), (sc_w, 0.048*s, 0.026*s), u_seg=14, v_seg=8)

    # Dorsal Spines sweeping along coiled back and rising trunk!
    for i in range(3, n_t):
        p = tail_pts[i]
        u = i / float(n_t - 1)
        sp_h = (0.075 + 0.085 * u) * s
        sc.add_loft([p + Vector((0, 0, 0.11*s*u)), p + Vector((0, 0.03*s, 0.11*s*u + sp_h))],
                    [0.020*s, 0.0085*s], segs=8, subdiv=2)

    # ---- C. 3 SINUOUS NECKS WITH FLARED COBRA HOODS, VENTRAL RIBS & VIPER HEADS! ----
    for tag, h in J["heads"].items():
        npts = h["neck_pts"]
        hs = h["head_scale"]

        # Main muscular neck loft (slightly flattened front-to-back where cobra hood widens!)
        neck_rads = [
            (0.115 * hs, 0.125 * hs),  # Organic root into trifurcation hub
            (0.095 * hs, 0.105 * hs),
            (0.086 * hs, 0.132 * hs),  # Swelling hood muscles!
            (0.080 * hs, 0.145 * hs),  # Broad flared cobra hood!
            (0.072 * hs, 0.092 * hs),  # Transition into skull base
        ]
        sc.add_loft(npts, neck_rads, segs=20, subdiv=3, up_hint=Vector((0, 1, 0)))

        # Flared Sculpted Cobra Hood Ribs (sweeping left & right wings behind each head!)
        rot_h = Euler((0.0, 0.0, math.radians(h["yaw_deg"])), 'XYZ').to_matrix().to_4x4()
        for side in (1.0, -1.0):
            hood_wing_pts = [
                npts[1] + (rot_h @ Vector((0.07 * side * hs, 0.02 * hs, 0.02 * hs))),
                npts[2] + (rot_h @ Vector((0.185 * side * hs, 0.01 * hs, 0.04 * hs))),  # Wide cobra wing peak!
                npts[3] + (rot_h @ Vector((0.175 * side * hs, -0.02 * hs, 0.00 * hs))),
                npts[4] + (rot_h @ Vector((0.095 * side * hs, 0.03 * hs, -0.01 * hs))),
            ]
            sc.add_loft(hood_wing_pts, [0.036*hs, 0.048*hs, 0.044*hs, 0.032*hs], segs=12, subdiv=2)

            # Diagonal cobra hood flange ribs across the hood surface!
            for k in range(4):
                ku = k / 3.0
                p_in = npts[2].lerp(npts[3], ku) + (rot_h @ Vector((0.04 * side * hs, -0.03 * hs, 0.0)))
                p_out = npts[2].lerp(npts[3], ku) + (rot_h @ Vector(((0.17 - 0.03 * abs(ku - 0.4)) * side * hs, 0.01 * hs, 0.02 * hs)))
                sc.add_loft([p_in, p_out], [0.022*hs, 0.016*hs], segs=8, subdiv=2)

        # Dorsal Spines running up the back of each neck!
        for k in range(1, 4):
            p_sp = npts[k] + (rot_h @ Vector((0.0, 0.075 * hs, 0.0)))
            sc.add_loft([p_sp, p_sp + (rot_h @ Vector((0.0, 0.095 * hs, 0.055 * hs)))],
                        [0.018*hs, 0.0085*hs], segs=8, subdiv=2)

        # Sculpt the armored Viper-Dragon Head at the end of this neck!
        _add_viper_head(sc, h, s)

    # ---- Convert -> High-Poly Voxel Remesh ----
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
    log(f"  Solid Hydra HighPoly fused: {len(hp_obj.data.vertices):,} verts, {len(hp_obj.data.polygons):,} polys ({time.time()-t0:.1f}s)")
    return hp_obj


# ==============================================================================
# 4. SDF SOCKET CARVING + NUMPY VIPER DIAMOND SCALE HIGH-POLY SCULPTING
# ==============================================================================
def _hash3(ix, iy, iz):
    n = ix * 15731 + iy * 789221 + iz * 1376312589
    n = (n << 13) ^ n
    return 1.0 - ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7FFFFFFF) / 1073741824.0


def _value_noise_3d(x, y, z):
    ix, iy, iz = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux, uy, uz = fx*fx*(3-2*fx), fy*fy*(3-2*fy), fz*fz*(3-2*fz)
    c000, c100 = _hash3(ix,iy,iz), _hash3(ix+1,iy,iz)
    c010, c110 = _hash3(ix,iy+1,iz), _hash3(ix+1,iy+1,iz)
    c001, c101 = _hash3(ix,iy,iz+1), _hash3(ix+1,iy,iz+1)
    c011, c111 = _hash3(ix,iy+1,iz+1), _hash3(ix+1,iy+1,iz+1)
    c00, c10 = c000*(1-ux)+c100*ux, c010*(1-ux)+c110*ux
    c01, c11 = c001*(1-ux)+c101*ux, c011*(1-ux)+c111*ux
    return (c00*(1-uy)+c10*uy)*(1-uz) + (c01*(1-uy)+c11*uy)*uz


def _voronoi_diamond_scales(coords, scale=32.0):
    p = coords * scale
    cell = np.floor(p).astype(np.int64)
    frac = p - cell
    d1 = np.full(len(coords), 1e9, dtype=np.float32)
    d2 = np.full(len(coords), 1e9, dtype=np.float32)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx, cy, cz = cell[:,0]+ox, cell[:,1]+oy, cell[:,2]+oz
                jx = 0.5 + 0.28 * _hash3(cx, cy, cz)
                jy = 0.5 + 0.28 * _hash3(cx+31, cy+17, cz+7)
                jz = 0.5 + 0.28 * _hash3(cx+13, cy+59, cz+29)
                dx, dy, dz = (ox+jx)-frac[:,0], (oy+jy)-frac[:,1], (oz+jz)-frac[:,2]
                dist = np.sqrt(dx*dx + dy*dy + dz*dz).astype(np.float32)
                m1 = dist < d1
                d2 = np.where(m1, d1, np.minimum(d2, dist))
                d1 = np.where(m1, dist, d1)
    edge = np.clip((d2 - d1) / 0.22, 0.0, 1.0)
    return edge * edge * (3.0 - 2.0 * edge)


def carve_and_sculpt_viper_scales(hp_obj, P, J):
    log("Stage 2/7: Carving 6 reptile orbital sockets & sculpting diamond viper scales in NumPy...")
    t0 = time.time()
    s = P["scale"]
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)

    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))

    protect_mask = np.ones(n_verts, dtype=np.float32)

    # Carve clean recessed eye sockets & open throat cavities for ALL 3 HEADS!
    for tag, h in J["heads"].items():
        xf = h["xform"]
        hs = h["head_scale"]
        for eye in h["eyes"]:
            ep = np.array([eye["pos"].x, eye["pos"].y, eye["pos"].z], dtype=np.float32)
            er = eye["radius"]
            # Outward-forward gaze direction in world space
            g_loc = Vector((eye["side"] * 0.78, -0.58, 0.14)).normalized()
            g_w = (xf.to_3x3() @ g_loc).normalized()
            gaze = np.array([g_w.x, g_w.y, g_w.z], dtype=np.float32)

            diff = coords - ep[None, :]
            t_fwd = np.sum(diff * gaze[None, :], axis=1)
            perp = diff - t_fwd[:, None] * gaze[None, :]
            r_perp = np.linalg.norm(perp, axis=1)

            in_cone = (r_perp < er * 1.15) & (t_fwd > -er * 0.45) & (t_fwd < er * 1.8)
            if np.any(in_cone):
                fall = np.clip(1.0 - (r_perp[in_cone] / (er * 1.15)) ** 2, 0.0, 1.0)
                target_t = -er * (0.45 + 0.35 * fall)
                push = np.maximum(0.0, t_fwd[in_cone] - target_t) * (0.45 + 0.55 * fall)
                coords[in_cone] -= gaze[None, :] * push[:, None]

            dist = np.linalg.norm(diff, axis=1)
            protect_mask *= np.clip((dist - er * 1.05) / (er * 0.45), 0.0, 1.0)

        # Carve nostril pits on snout
        for side in (1.0, -1.0):
            np_w = xf @ Vector((0.025*side*hs, -0.31*hs, 0.015*hs))
            np_arr = np.array([np_w.x, np_w.y, np_w.z], dtype=np.float32)
            dn = np.linalg.norm(coords - np_arr[None, :], axis=1)
            nw = np.exp(-((dn / (0.015*hs)) ** 2))
            coords[:, 2] -= 0.008 * hs * nw

    mesh.vertices.foreach_set('co', coords.ravel())
    mesh.update()

    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    # Laplacian crease sharpening
    n_edges = len(mesh.edges)
    edges = np.empty(n_edges * 2, dtype=np.int32)
    mesh.edges.foreach_get('vertices', edges)
    edges = edges.reshape((n_edges, 2))
    avg_pos = np.zeros_like(coords)
    counts = np.zeros(n_verts, dtype=np.float32)
    np.add.at(avg_pos, edges[:,0], coords[edges[:,1]])
    np.add.at(avg_pos, edges[:,1], coords[edges[:,0]])
    np.add.at(counts, edges[:,0], 1.0)
    np.add.at(counts, edges[:,1], 1.0)
    avg_pos /= np.maximum(counts[:, None], 1.0)
    curvature = np.sum((coords - avg_pos) * normals, axis=1)

    # 1. Crease pass (defines hood ribs, ventral belly scutes & spine ridges!)
    concavity = np.clip(-curvature * 165.0, 0.0, 1.0)
    ridge = np.clip(curvature * 110.0, 0.0, 1.0)
    crease_disp = -concavity * P["crease_sharpen_strength"] + ridge * (P["crease_sharpen_strength"] * 0.30)

    # 2. Elongated Diamond Viper Scales (slightly stretched vertically along rising necks!)
    scale_c = np.stack([coords[:,0] * 1.18, coords[:,1] * 1.18, coords[:,2] * 0.78], axis=1)
    coarse_scales = _voronoi_diamond_scales(scale_c + 0.05, scale=19.0)
    fine_scales   = _voronoi_diamond_scales(scale_c + 0.23, scale=38.0)

    # Subtle noise modulation for ancient reptile battle-worn hide
    wear = _value_noise_3d(coords[:,0]*12, coords[:,1]*12, coords[:,2]*12)
    scale_disp = ((coarse_scales - 0.55) * 0.65 + (fine_scales - 0.55) * 0.45 + wear * 0.14) * P["scale_relief_strength"]

    total_disp = np.clip((crease_disp + scale_disp) * protect_mask, -0.0085*s, 0.0085*s)
    mesh.vertices.foreach_set('co', (coords + normals * total_disp[:, None]).ravel())
    mesh.update()
    log(f"  Hydra viper scale sculpt finished in {time.time()-t0:.1f}s")


# ==============================================================================
# 5. 6 AMBER SLIT EYES, 3 SETS OF VENOM FANGS, 3 FORKED TONGUES & ELASTIC VENOM!
# ==============================================================================
def create_hydra_attachments(P, J, col):
    log("Stage 3/7: Building 6 amber reptile eyes, 3 sets of venom fangs, 3 forked tongues & elastic venom strands...")
    s = P["scale"]

    def add_fang_local(bm, xf, base_loc, length, rad, dir_z, curve_back, side, hs):
        segs, rn = 5, 8
        rings = []
        for k in range(segs + 1):
            u = k / segs
            p_loc = Vector((
                (base_loc.x - side * 0.002 * u * u) * hs,
                (base_loc.y + curve_back * u * u) * hs,
                (base_loc.z + dir_z * length * u) * hs,
            ))
            r = rad * hs * ((1.0 - u) ** 1.18)
            if k == segs:
                rings.append([bm.verts.new(xf @ p_loc)])
            else:
                rings.append([
                    bm.verts.new(xf @ (p_loc + Vector((math.cos(j*2*math.pi/rn)*r*0.85, math.sin(j*2*math.pi/rn)*r, 0))))
                    for j in range(rn)
                ])
        for k in range(segs - 1):
            for j in range(rn):
                jn = (j + 1) % rn
                bm.faces.new((rings[k][j], rings[k][jn], rings[k+1][jn], rings[k+1][j]))
        for j in range(rn):
            jn = (j + 1) % rn
            bm.faces.new((rings[segs-1][j], rings[segs-1][jn], rings[segs][0]))

    def build_venom_strand(bm, p0, p1, r_end, r_mid, droplet=False, segs=10, radial=6, w_list=None, tag=None):
        rings = []
        for k in range(segs + 1):
            u = k / float(segs)
            pos = p0.lerp(p1, u)
            pinch = (1.0 - math.sin(u * math.pi)) ** 1.35
            rad = r_mid + (r_end - r_mid) * pinch
            if droplet and u > 0.85:
                rad = r_end * (1.9 * math.sin(((u - 0.83) / 0.17) * math.pi * 0.78))
            tv = (p1 - p0).normalized() if (p1 - p0).length > 1e-5 else Vector((0, 0, -1))
            ref = Vector((1, 0, 0)) if abs(tv.dot(Vector((1, 0, 0)))) < 0.85 else Vector((0, 1, 0))
            n1 = (ref - tv * ref.dot(tv)).normalized()
            n2 = tv.cross(n1).normalized()
            ring = []
            for j in range(radial):
                ang = j * (2.0 * math.pi / radial)
                ring.append(bm.verts.new(pos + n1*(math.cos(ang)*rad) + n2*(math.sin(ang)*rad)))
                if w_list is not None:
                    w_list.append((tag, u, droplet))
            rings.append(ring)
        for k in range(segs):
            for j in range(radial):
                jn = (j + 1) % radial
                bm.faces.new((rings[k][j], rings[k][jn], rings[k+1][jn], rings[k+1][j]))

    # Track per-vertex bone assignments across all 3 heads!
    bm_eyes, eye_bones = bmesh.new(), []
    bm_teeth, teeth_bones = bmesh.new(), []
    bm_tongues, tongue_bones = bmesh.new(), []
    bm_venom, venom_weights = bmesh.new(), []

    for tag, h in J["heads"].items():
        xf, jxf, hs = h["xform"], h["jaw_xform"], h["head_scale"]

        # 1. 2 Glowing Amber Eyes per head
        for eye in h["eyes"]:
            n0 = len(bm_eyes.verts)
            bmesh.ops.create_uvsphere(bm_eyes, u_segments=22, v_segments=14, radius=1.0,
                                      matrix=Matrix.Translation(eye["pos"]) @ Matrix.Scale(eye["radius"]*0.96, 4))
            eye_bones.extend([f"Head_{tag}"] * (len(bm_eyes.verts) - n0))

        # 2. Upper Venom Fangs (2 HUGE curved venomous fangs + 2 front + 10 rear teeth per head!)
        u_anc, l_anc = [], []
        for side in (1.0, -1.0):
            n0 = len(bm_teeth.verts)
            # Giant curved hollow viper venom fang!
            p_fang = Vector((0.042*side, -0.295, -0.022))
            add_fang_local(bm_teeth, xf, p_fang, 0.072, 0.0095, -1.0, 0.020, side, hs)
            u_anc.append(xf @ (p_fang * hs))
            # Secondary smaller venom fang right behind!
            add_fang_local(bm_teeth, xf, Vector((0.056*side, -0.255, -0.018)), 0.042, 0.0062, -1.0, 0.012, side, hs)
            # 5 needle recurved viper teeth along upper lip
            for i in range(5):
                t = i / 4.0
                pt = Vector(((0.064 + t*0.026)*side, -0.220 + t*0.125, -0.014))
                add_fang_local(bm_teeth, xf, pt, 0.024 - t*0.006, 0.0044, -1.0, 0.008, side, hs)
                if i in (1, 3):
                    u_anc.append(xf @ (pt * hs))
            teeth_bones.extend([f"Head_{tag}"] * (len(bm_teeth.verts) - n0))

            # Lower jaw fangs (bound to Jaw_{tag}!)
            n0 = len(bm_teeth.verts)
            p_lf = Vector((0.036*side, -0.265, 0.005))
            add_fang_local(bm_teeth, jxf, p_lf, 0.042, 0.0068, 1.0, 0.012, side, hs)
            l_anc.append(jxf @ (p_lf * hs))
            for i in range(5):
                t = i / 4.0
                pt = Vector(((0.048 + t*0.024)*side, -0.225 + t*0.135, 0.005))
                add_fang_local(bm_teeth, jxf, pt, 0.020 - t*0.005, 0.0040, 1.0, 0.006, side, hs)
                if i in (1, 3):
                    l_anc.append(jxf @ (pt * hs))
            teeth_bones.extend([f"Jaw_{tag}"] * (len(bm_teeth.verts) - n0))

            # Dripping venom droplet right off each giant upper venom fang!
            p_ftip = xf @ Vector((0.042*side*hs, -0.275*hs, -0.090*hs))
            build_venom_strand(bm_venom, p_ftip, p_ftip + Vector((0, 0, -0.10*hs)), 0.0032*hs, 0.0008*hs,
                               droplet=True, w_list=venom_weights, tag=tag)

        # Elastic venom/saliva strands bridging Upper <-> Lower jaws on ALL 3 HEADS!
        for pa, pb in zip(u_anc, l_anc):
            build_venom_strand(bm_venom, pa, pb, 0.0028*hs, 0.0007*hs, droplet=False, w_list=venom_weights, tag=tag)

        # 3. Long Flicking Red Forked Serpent Tongue (bound to Jaw_{tag}!)
        n0 = len(bm_tongues.verts)
        tsc = BMeshSculptor()
        tsc.add_loft(
            [jxf@Vector((0,-0.06*hs,0.018*hs)), jxf@Vector((0,-0.20*hs,0.015*hs)), jxf@Vector((0,-0.33*hs,0.008*hs))],
            [(0.010*hs, 0.022*hs), (0.008*hs, 0.016*hs), (0.006*hs, 0.011*hs)], segs=10, subdiv=2
        )
        for side in (1.0, -1.0):
            tsc.add_loft(
                [jxf@Vector((0.005*side*hs,-0.32*hs,0.008*hs)), jxf@Vector((0.028*side*hs,-0.41*hs,-0.004*hs))],
                [0.006*hs, 0.0025*hs], segs=8, subdiv=2
            )
        # Merge tongue verts/faces into bm_tongues
        tmp_m = bpy.data.meshes.new("_tmp_t")
        tsc.bm.to_mesh(tmp_m); tsc.bm.free()
        bm_tongues.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)
        tongue_bones.extend([f"Jaw_{tag}"] * (len(bm_tongues.verts) - n0))

    def finalize_bm(bm, name):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new(name, m)
        link_to_collection(o, col); set_smooth(o)
        return o

    eyes_obj   = finalize_bm(bm_eyes,    f"{P['name']}_Eyes")
    teeth_obj  = finalize_bm(bm_teeth,   f"{P['name']}_Teeth")
    tongue_obj = finalize_bm(bm_tongues, f"{P['name']}_Tongues")
    venom_obj  = finalize_bm(bm_venom,   f"{P['name']}_VenomSlime")
    return eyes_obj, eye_bones, teeth_obj, teeth_bones, tongue_obj, tongue_bones, venom_obj, venom_weights


# ==============================================================================
# 6. WATERTIGHT LOW-POLY CAGE, CONTINUOUS UVs & CYCLES BAKING (AO + NORMAL)
# ==============================================================================
def keep_largest_shell(obj):
    select_only(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited, comps = set(), []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack, comp = [v], []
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
    log(f"  Watertight Hydra LowPoly cage: {len(lp_obj.data.polygons):,} clean quads")

    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    res = P["bake_resolution"]
    out_dir = P["output_dir"]
    os.makedirs(out_dir, exist_ok=True)

    ao_img = bpy.data.images.new("Hydra_AO", width=res, height=res, alpha=False)
    ao_img.colorspace_settings.name = 'Non-Color'
    norm_img = bpy.data.images.new("Hydra_Normal", width=res, height=res, alpha=False)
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
    ao_img.filepath_raw = os.path.join(out_dir, "Hydra_AO.png")
    ao_img.file_format = 'PNG'
    ao_img.save()

    log(f"  Baking {res}x{res} Tangent-Space Normal Map ({P['bake_normal_samples']} samples)...")
    tex_node.image = norm_img
    scene.cycles.samples = P["bake_normal_samples"]
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    norm_img.filepath_raw = os.path.join(out_dir, "Hydra_Normal.png")
    norm_img.file_format = 'PNG'
    norm_img.save()

    scene.cycles.use_denoising = True

    select_only(lp_obj)
    sub_r = lp_obj.modifiers.new("RenderSubsurf", 'SUBSURF')
    sub_r.levels = 0
    sub_r.render_levels = 1

    hp_obj.hide_viewport = True
    hp_obj.hide_render = True
    log(f"  Retopo, UVs & Baking finished in {time.time()-t0:.1f}s")
    return lp_obj, ao_img, norm_img


# ==============================================================================
# 7. IRIDESCENT EMERALD-OBSIDIAN VIPER SCALE SHADER + AMBER EYES + VENOM SLIME!
# ==============================================================================
def build_hydra_materials(lp_obj, eyes_obj, teeth_obj, tongue_obj, venom_obj, ao_img, norm_img):
    log("Stage 5/7: Building Iridescent Dark Emerald-Obsidian Viper Shaders, Amber Slit Eyes & Venom Slime...")

    # ---- 1. DARK EMERALD-OBSIDIAN VIPER SCALES + OCHRE VENTRAL BELLY ----
    scale_mat = bpy.data.materials.new("HydraViper_Mat")
    nt, bsdf = get_bsdf(scale_mat)
    out = get_output_node(nt)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-1500, 0)
    geom = nt.nodes.new('ShaderNodeNewGeometry')
    geom.location = (-1500, 560)

    ao_node = nt.nodes.new('ShaderNodeTexImage')
    ao_node.image = ao_img
    ao_node.location = (-1160, 260)
    nt.links.new(tc.outputs['UV'], ao_node.inputs['Vector'])

    # Dorsal Iridescent Deep Emerald-Black Scales driven by AO
    dorsal_ramp = nt.nodes.new('ShaderNodeValToRGB')
    dorsal_ramp.location = (-780, 320)
    cr = dorsal_ramp.color_ramp
    cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22
    cr.elements[0].color = (0.004, 0.012, 0.008, 1.0)    # Deep forest-black scale seams
    cr.elements[1].position = 0.90
    cr.elements[1].color = (0.048, 0.135, 0.072, 1.0)    # Rich metallic emerald-jade viper scales!
    e1 = cr.elements.new(0.54)
    e1.color = (0.015, 0.052, 0.032, 1.0)                # Dark pine-obsidian hide
    nt.links.new(ao_node.outputs['Color'], dorsal_ramp.inputs['Fac'])

    # Warm Ochre-Bronze Ventral Belly Plates (uses Normal -Y facing front of rising trunk & hoods!)
    sep_n = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep_n.location = (-1240, 560)
    nt.links.new(geom.outputs['Normal'], sep_n.inputs['Vector'])

    belly_mask = nt.nodes.new('ShaderNodeMapRange')
    belly_mask.inputs['From Min'].default_value = -0.92
    belly_mask.inputs['From Max'].default_value = -0.35
    belly_mask.inputs['To Min'].default_value = 0.85
    belly_mask.inputs['To Max'].default_value = 0.0
    belly_mask.clamp = True
    belly_mask.location = (-960, 580)
    nt.links.new(sep_n.outputs['Y'], belly_mask.inputs['Value'])

    belly_ramp = nt.nodes.new('ShaderNodeValToRGB')
    belly_ramp.location = (-780, 540)
    belly_ramp.color_ramp.elements[0].position = 0.22
    belly_ramp.color_ramp.elements[0].color = (0.030, 0.022, 0.008, 1.0)
    belly_ramp.color_ramp.elements[1].position = 0.88
    belly_ramp.color_ramp.elements[1].color = (0.28, 0.22, 0.10, 1.0)    # Golden-ochre cobra belly!
    nt.links.new(ao_node.outputs['Color'], belly_ramp.inputs['Fac'])

    # Blend Dorsal Emerald Scales with Ventral Golden-Ochre Belly!
    _, mfac, c1a, c1b, c1out = new_mix_rgb(nt, 'MIX', factor=0.5, loc=(-460, 440))
    nt.links.new(belly_mask.outputs['Result'], mfac)
    nt.links.new(dorsal_ramp.outputs['Color'], c1a)
    nt.links.new(belly_ramp.outputs['Color'], c1b)

    # Organic Viper Banding / Pattern Noise
    band_n = nt.nodes.new('ShaderNodeTexNoise')
    band_n.inputs['Scale'].default_value = 6.5
    band_n.inputs['Detail'].default_value = 8.0
    band_n.location = (-1160, 800)
    nt.links.new(tc.outputs['Object'], band_n.inputs['Vector'])

    band_ramp = nt.nodes.new('ShaderNodeValToRGB')
    band_ramp.location = (-780, 800)
    band_ramp.color_ramp.elements[0].position = 0.34
    band_ramp.color_ramp.elements[0].color = (0.28, 0.32, 0.22, 1.0)   # Dark diamond bands
    band_ramp.color_ramp.elements[1].position = 0.68
    band_ramp.color_ramp.elements[1].color = (1.0, 1.0, 0.90, 1.0)
    nt.links.new(band_n.outputs['Fac'], band_ramp.inputs['Fac'])

    _, _, c2a, c2b, c2out = new_mix_rgb(nt, 'MULTIPLY', factor=0.58, loc=(-220, 440))
    nt.links.new(c1out, c2a)
    nt.links.new(band_ramp.outputs['Color'], c2b)
    nt.links.new(c2out, bsdf.inputs['Base Color'])

    # Broken Wet Reptile Specularity (glossy wet scale seams + iridescent beetle-scale sheen!)
    wet_n = nt.nodes.new('ShaderNodeTexNoise')
    wet_n.inputs['Scale'].default_value = 14.0
    wet_n.inputs['Detail'].default_value = 6.0
    wet_n.location = (-1160, 20)
    nt.links.new(tc.outputs['Object'], wet_n.inputs['Vector'])

    _, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.65, loc=(-820, 100))
    nt.links.new(ao_node.outputs['Color'], r1)
    nt.links.new(wet_n.outputs['Fac'], r2)

    rough_ramp = nt.nodes.new('ShaderNodeValToRGB')
    rough_ramp.location = (-480, 120)
    rough_ramp.color_ramp.elements[0].position = 0.18
    rough_ramp.color_ramp.elements[0].color = (0.08, 0.08, 0.08, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.68
    rough_ramp.color_ramp.elements[1].color = (0.38, 0.38, 0.38, 1.0)
    nt.links.new(rout, rough_ramp.inputs['Fac'])
    nt.links.new(rough_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Metallic'].default_value = 0.22
    bsdf.inputs['Specular IOR Level'].default_value = 0.72
    bsdf.inputs['Coat Weight'].default_value = 0.85
    bsdf.inputs['Coat Roughness'].default_value = 0.07
    bsdf.inputs['Coat Tint'].default_value = (0.68, 1.0, 0.78, 1.0)
    bsdf.inputs['Subsurface Weight'].default_value = 0.16
    bsdf.inputs['Subsurface Scale'].default_value = 0.015
    bsdf.inputs['Subsurface Radius'].default_value = (0.35, 0.85, 0.25)

    # Baked Normal Map + Crisp Diamond Viper Micro-Scales
    norm_tex = nt.nodes.new('ShaderNodeTexImage')
    norm_tex.image = norm_img
    norm_tex.location = (-1160, -340)
    nt.links.new(tc.outputs['UV'], norm_tex.inputs['Vector'])

    norm_map = nt.nodes.new('ShaderNodeNormalMap')
    norm_map.inputs['Strength'].default_value = 1.35
    norm_map.location = (-780, -340)
    nt.links.new(norm_tex.outputs['Color'], norm_map.inputs['Color'])

    micro_vor = nt.nodes.new('ShaderNodeTexVoronoi')
    micro_vor.feature = 'DISTANCE_TO_EDGE'
    micro_vor.inputs['Scale'].default_value = 72.0
    micro_vor.location = (-780, -560)
    nt.links.new(tc.outputs['Object'], micro_vor.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.36
    bump.inputs['Distance'].default_value = 0.004
    bump.location = (-360, -400)
    nt.links.new(micro_vor.outputs['Distance'], bump.inputs['Height'])
    nt.links.new(norm_map.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(scale_mat)

    # ---- 2. BLAZING AMBER-GOLD VIPER EYES WITH DARK PREDATOR CORE ----
    eye_mat = bpy.data.materials.new("HydraEyes_Mat")
    ent, ebsdf = get_bsdf(eye_mat)
    eout = get_output_node(ent)
    ent.links.new(ebsdf.outputs['BSDF'], eout.inputs['Surface'])

    lw = ent.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.36
    eramp = ent.nodes.new('ShaderNodeValToRGB')
    ecr = eramp.color_ramp
    ecr.elements[0].position = 0.00
    ecr.elements[0].color = (0.015, 0.005, 0.002, 1.0)   # Dark reptile pupil center!
    ecr.elements[1].position = 0.80
    ecr.elements[1].color = (0.14, 0.04, 0.002, 1.0)     # Deep fiery edge
    emid = ecr.elements.new(0.28)
    emid.color = (1.0, 0.72, 0.04, 1.0)                  # Blazing venomous amber-gold iris!
    ent.links.new(lw.outputs['Facing'], eramp.inputs['Fac'])
    ent.links.new(eramp.outputs['Color'], ebsdf.inputs['Emission Color'])

    ebsdf.inputs['Base Color'].default_value = (0.02, 0.01, 0.002, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.012
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Coat Roughness'].default_value = 0.008
    ebsdf.inputs['Emission Strength'].default_value = 6.5
    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(eye_mat)

    # ---- 3. RAZOR WHITE CURVED VENOM FANGS ----
    teeth_mat = bpy.data.materials.new("HydraTeeth_Mat")
    tnt, tbsdf = get_bsdf(teeth_mat)
    tout = get_output_node(tnt)
    tnt.links.new(tbsdf.outputs['BSDF'], tout.inputs['Surface'])
    tbsdf.inputs['Base Color'].default_value = (0.86, 0.83, 0.72, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.12
    tbsdf.inputs['Coat Weight'].default_value = 0.75
    tbsdf.inputs['Coat Roughness'].default_value = 0.04
    tbsdf.inputs['Subsurface Weight'].default_value = 0.25
    teeth_obj.data.materials.clear()
    teeth_obj.data.materials.append(teeth_mat)

    # ---- 4. WET CRIMSON FORKED SERPENT TONGUES ----
    tongue_mat = bpy.data.materials.new("HydraTongue_Mat")
    gnt, gbsdf = get_bsdf(tongue_mat)
    gout = get_output_node(gnt)
    gnt.links.new(gbsdf.outputs['BSDF'], gout.inputs['Surface'])
    gbsdf.inputs['Base Color'].default_value = (0.28, 0.020, 0.032, 1.0)
    gbsdf.inputs['Roughness'].default_value = 0.08
    gbsdf.inputs['Coat Weight'].default_value = 0.95
    gbsdf.inputs['Coat Roughness'].default_value = 0.03
    gbsdf.inputs['Subsurface Weight'].default_value = 0.45
    tongue_obj.data.materials.clear()
    tongue_obj.data.materials.append(tongue_mat)

    # ---- 5. TRANSLUCENT TOXIC GREEN-GOLD VENOM SLIME ----
    venom_mat = bpy.data.materials.new("HydraVenom_Mat")
    vnt, vbsdf = get_bsdf(venom_mat)
    vout = get_output_node(vnt)
    vnt.links.new(vbsdf.outputs['BSDF'], vout.inputs['Surface'])
    vbsdf.inputs['Base Color'].default_value = (0.68, 0.98, 0.35, 1.0)
    vbsdf.inputs['Roughness'].default_value = 0.02
    vbsdf.inputs['IOR'].default_value = 1.38
    vbsdf.inputs['Transmission Weight'].default_value = 0.92
    vbsdf.inputs['Coat Weight'].default_value = 1.0
    vbsdf.inputs['Coat Roughness'].default_value = 0.01
    vbsdf.inputs['Emission Color'].default_value = (0.35, 0.95, 0.12, 1.0)
    vbsdf.inputs['Emission Strength'].default_value = 0.55
    venom_obj.data.materials.clear()
    venom_obj.data.materials.append(venom_mat)


# ==============================================================================
# 8. COMPLETE 3-HEADED SERPENTINE ARMATURE RIG & ELASTIC VENOM SKINNING
# ==============================================================================
def build_hydra_rig(lp_obj, eyes_obj, eye_bones, teeth_obj, teeth_bones, tongue_obj, tongue_bones, venom_obj, venom_weights, P, J, col):
    log("Stage 6/7: Building 3-Headed Serpentine Rig (Coiled Tail, Trunk, 3x 4-Bone Necks, 3 Heads & 3 Jaws)...")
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
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, 0, 0.08*s))
        if parent is not None:
            b.parent = parent
            b.use_connect = connect
        return b

    tpts = J["trunk_pts"]
    b_root   = add_bone("Trunk_01", tpts[0], tpts[1])
    b_trunk2 = add_bone("Trunk_02", tpts[1], tpts[2], b_root,   True)
    b_hub    = add_bone("Trunk_03", tpts[2], tpts[3], b_trunk2, True)

    # Coiled Tail chain (going backward from Trunk_01 around the coil to the raised tail tip!)
    cpts = J["tail_pts"]
    # Sample 6 bones along the 12 coil control points from trunk base (index 11) -> tip (index 0)
    tail_idx = [11, 9, 7, 5, 3, 1, 0]
    prev_b = b_root
    for i in range(len(tail_idx) - 1):
        p0, p1 = cpts[tail_idx[i]], cpts[tail_idx[i + 1]]
        prev_b = add_bone(f"Tail_{i+1:02d}", p0, p1, prev_b, connect=(i > 0))

    # 3 Independent 4-Bone Necks + Heads + Articulated Jaws!
    for tag, h in J["heads"].items():
        npts = h["neck_pts"]
        b_n1 = add_bone(f"Neck_{tag}_01", npts[0], npts[1], b_hub, False)
        b_n2 = add_bone(f"Neck_{tag}_02", npts[1], npts[2], b_n1,  True)
        b_n3 = add_bone(f"Neck_{tag}_03", npts[2], npts[3], b_n2,  True)
        b_n4 = add_bone(f"Neck_{tag}_04", npts[3], npts[4], b_n3,  True)
        b_hd = add_bone(f"Head_{tag}",    npts[4], h["snout_tip"], b_n4, True)
        add_bone(f"Jaw_{tag}", h["jaw_hinge"], h["jaw_tip"], b_hd, False)

    bpy.ops.object.mode_set(mode='OBJECT')

    # Parent Hydra body with Automatic Weights
    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    arm_mod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod:
        bpy.ops.object.modifier_move_to_index(modifier=arm_mod.name, index=0)

    # Bind Eyes, Teeth, Tongues per-vertex to their exact Head_{tag} or Jaw_{tag} bone!
    def bind_per_vert(obj, bone_list):
        select_only(obj)
        vg_map = {}
        for idx, bname in enumerate(bone_list):
            if idx < len(obj.data.vertices):
                if bname not in vg_map:
                    vg_map[bname] = obj.vertex_groups.new(name=bname)
                vg_map[bname].add([idx], 1.0, 'REPLACE')
        am = obj.modifiers.new("Armature", 'ARMATURE')
        am.object = arm_obj
        obj.parent = arm_obj

    bind_per_vert(eyes_obj,   eye_bones)
    bind_per_vert(teeth_obj,  teeth_bones)
    bind_per_vert(tongue_obj, tongue_bones)

    # Elastic Venom Skinning (Mouth strands blend Head_{tag} <-> Jaw_{tag}; hanging drops bind to Head_{tag}!)
    select_only(venom_obj)
    vgs = {}
    for tag in ("C", "L", "R"):
        vgs[f"Head_{tag}"] = venom_obj.vertex_groups.new(name=f"Head_{tag}")
        vgs[f"Jaw_{tag}"]  = venom_obj.vertex_groups.new(name=f"Jaw_{tag}")
    for idx, (tag, u, is_drop) in enumerate(venom_weights):
        if idx < len(venom_obj.data.vertices):
            if is_drop:
                vgs[f"Head_{tag}"].add([idx], 1.0, 'REPLACE')
            else:
                vgs[f"Head_{tag}"].add([idx], max(0.0, 1.0 - u), 'REPLACE')
                vgs[f"Jaw_{tag}"].add([idx],  min(1.0, u),       'REPLACE')
    am_v = venom_obj.modifiers.new("Armature", 'ARMATURE')
    am_v.object = arm_obj
    venom_obj.parent = arm_obj

    # Shape Key: Hiss_Hood_Flare (flares all 3 cobra hoods wider & swells breathing trunk!)
    select_only(lp_obj)
    lp_obj.shape_key_add(name='Basis', from_mix=False)
    sk_flare = lp_obj.shape_key_add(name='Hiss_Hood_Flare', from_mix=False)

    hood_centers = [(h["neck_pts"][2].lerp(h["neck_pts"][3], 0.5), h["head_scale"]) for h in J["heads"].values()]
    trunk_c = J["trunk_pts"][2]
    for i, v in enumerate(lp_obj.data.vertices):
        co = v.co.copy()
        # Swell trunk
        dt = co - trunk_c
        wt = math.exp(-((dt.x/(0.28*s))**2 + (dt.y/(0.24*s))**2 + (dt.z/(0.26*s))**2))
        co.x += math.copysign(0.022*s, co.x) * wt * min(1.0, abs(co.x)/(0.05*s))
        co.y -= 0.022*s * wt
        # Flare all 3 cobra hoods wider laterally!
        for hc, hs in hood_centers:
            dh = co - hc
            wh = math.exp(-((dh.x/(0.22*hs))**2 + (dh.y/(0.16*hs))**2 + (dh.z/(0.22*hs))**2))
            co.x += math.copysign(0.036*hs, dh.x) * wh * min(1.0, abs(dh.x)/(0.04*hs))
        sk_flare.data[i].co = co
    sk_flare.value = 0.0
    return arm_obj


# ==============================================================================
# 9. DRAMATIC STUDIO LIGHTING, 4 HERO RENDERS & EXPORT
# ==============================================================================
def setup_studio_lighting(col, P):
    s = P["scale"]
    world = bpy.data.worlds.new("HydraVFX_World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (0.008, 0.012, 0.010, 1.0)
        bg.inputs['Strength'].default_value = 0.50

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) * s
        lo.rotation_euler = (Vector(target)*s - lo.location).to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(lo, col)

    # Hard Key + Emerald-Cyan Rim + Warm Gold Rim (makes emerald scales, amber eyes & venom pop!)
    add_area("KeyLight",       ( 1.2, -2.8, 2.8), (0.0, -0.15, 1.45), energy=360, size=0.85, color=(1.0, 0.96, 0.88))
    add_area("RimLight_Gold",  (-2.2,  1.2, 2.5), (0.0,  0.05, 1.35), energy=580, size=0.90, color=(1.0, 0.72, 0.30))
    add_area("RimLight_Jade",  ( 2.3,  1.0, 2.3), (0.0,  0.05, 1.40), energy=520, size=0.95, color=(0.35, 1.0, 0.65))
    add_area("FillLight_Low",  (-1.0, -2.6, 0.70),(0.0, -0.10, 0.85), energy=105, size=1.80, color=(0.82, 0.92, 0.88))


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
    log(f"Starting 3-Headed Hydra Serpent VFX Sculptor -> {P['output_dir']}")

    reset_scene()
    col_creature = ensure_collection("Creature")
    col_studio = ensure_collection("Studio")
    J = build_hydra_joint_map(P)

    # 1. Solid BMesh serpentine sculpt + Voxel Remesh fusion
    hp_obj = sculpt_hydra_bmesh(P, J, col_creature)

    # 2. Carving 6 orbital sockets & NumPy diamond viper scales
    carve_and_sculpt_viper_scales(hp_obj, P, J)

    # 3. 6 Amber Eyes, 3 Sets of Venom Fangs, 3 Forked Tongues & Elastic Venom Strands!
    eyes_obj, eye_b, teeth_obj, teeth_b, tongue_obj, tongue_b, venom_obj, venom_w = create_hydra_attachments(P, J, col_creature)

    # 4. Watertight LowPoly Cage, UVs & Cycles Baking (AO + Normal)
    lp_obj, ao_img, norm_img = build_lowpoly_and_bake(hp_obj, P, col_creature)

    # 5. Iridescent Emerald-Obsidian Viper Shaders + Amber Eyes + Venom Slime
    build_hydra_materials(lp_obj, eyes_obj, teeth_obj, tongue_obj, venom_obj, ao_img, norm_img)

    # 6. Complete 3-Headed Serpentine Rig + Elastic Venom Skinning + Hood Flare Shape Key
    arm_obj = build_hydra_rig(lp_obj, eyes_obj, eye_b, teeth_obj, teeth_b, tongue_obj, tongue_b, venom_obj, venom_w, P, J, col_creature)

    # 7. Lighting, Save .blend, Render 4 Hero Views & Export .glb
    log("Stage 7/7: Lighting, saving .blend/.glb & rendering 4 Hydra studio previews...")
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
    log(f"  Saved Hydra Blender project -> {blend_path}")

    s = P["scale"]
    res = P["render_resolution"]
    smp = P["render_samples"]

    # View 1: Hero 3-Head Triad Bust (shows all 3 cobra hoods, 6 amber eyes, venom fangs & forked tongues!)
    render_camera_shot(
        cam_obj,
        loc=(0.22*s, -2.15*s, 1.82*s),
        target=(0.0, -0.15*s, 1.72*s),
        lens=52,
        filepath=os.path.join(P["output_dir"], "preview_01_triad_heads.png"),
        res=res, samples=smp
    )

    # View 2: Full Coiled Hydra Front 3/4 (shows coiled body on ground, raised tail & towering 3 heads!)
    render_camera_shot(
        cam_obj,
        loc=(1.25*s, -3.25*s, 1.48*s),
        target=(0.0,  0.02*s, 1.05*s),
        lens=44,
        filepath=os.path.join(P["output_dir"], "preview_02_full_coiled.png"),
        res=res, samples=smp
    )

    # View 3: Side Profile (shows S-curved serpentine posture, dorsal spines & raised barbed tail!)
    render_camera_shot(
        cam_obj,
        loc=(3.20*s, -0.35*s, 1.25*s),
        target=(0.0,  0.05*s, 1.08*s),
        lens=46,
        filepath=os.path.join(P["output_dir"], "preview_03_side_profile.png"),
        res=res, samples=smp
    )

    # View 4: Macro Close-Up of Central Alpha Head (amber eyes, giant venom fangs, venom droplets & tongue!)
    render_camera_shot(
        cam_obj,
        loc=(-0.32*s, -1.08*s, 2.04*s),
        target=(0.0, -0.35*s, 1.96*s),
        lens=68,
        filepath=os.path.join(P["output_dir"], "preview_04_alpha_closeup.png"),
        res=res, samples=smp
    )

    if P["export_glb"]:
        glb_path = os.path.join(P["output_dir"], f"{P['name']}.glb")
        bpy.ops.object.select_all(action='DESELECT')
        for o in (arm_obj, lp_obj, eyes_obj, teeth_obj, tongue_obj, venom_obj):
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
            log(f"  Exported Hydra GLB -> {glb_path}")
        except Exception as e:
            log(f"  GLB export skipped: {e}")

    log(f"ALL DONE HydraSerpent_VFX in {time.time() - t_start:.1f}s!")


if __name__ == "__main__":
    main()
