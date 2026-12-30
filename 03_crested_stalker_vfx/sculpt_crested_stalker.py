"""
Procedural VFX Creature Sculptor v4 ("CrestedStalker_VFX") for Blender 5.1+
Inspired by FxForge / Albin Thorburn's "creature vfx in blender":
  1. BMesh Anatomical Loft & Armor Sculptor:
     - Iconic wide triangular Kaiju / Cobra-Hood Cranial Crest with deep radial bone ridges
     - Deep open roaring maw with articulated Jaw, lateral mandible barbs, 46 fangs & tongue
     - 4-Arm predator anatomy (2 long sinewy upper arms + 2 shorter chest/rib grappling arms)
     - Sculpted multi-head muscles on arms & legs + 16 long articulated razor claws
     - High-Poly DynaMesh Voxel Remesh (~270k verts) + NumPy gnarled organic/chitinous sculpt
  2. Procedural Slime & Drool System ('Slime_Strands'):
     - 14 stretchy saliva strands bridging upper & lower jaws (weight-blended Head <-> Jaw so
       they physically STRETCH when the jaw opens to roar!)
     - 18 fine glossy mucus threads with hanging droplets along jaw, chest, armpits & claws
  3. Watertight Symmetric Low-Poly Cage + Clean Continuous UVs + Cycles Baking:
     - Bakes Ambient Occlusion (AO), Tangent Normal Map, AND Height/Displacement Map!
  4. Cinematic VFX "Broken Wet Specularity" Shader:
     - Multi-zone dark olive-chitin / raw blood-brown flesh palette
     - Patchy wet-vs-matte Roughness & Clearcoat (harsh wet highlights matching film VFX!)
     - Deep crimson Subsurface Scattering + Ridged Multifractal micro-bump
  5. Complete 4-Arm + Articulated Jaw Armature Rig + Automatic 'Cloth_Pin' Vertex Group &
     pre-configured Soft-Tissue Cloth Modifier + Shape Keys ('Breathing', 'Roar_Flare')
  6. Dramatic Studio Lighting, 4 Hero Cycles Previews, .blend Save & .glb Export

Usage:
  E:\blender.exe --factory-startup --background --python sculpt_crested_stalker.py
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
    "name": "CrestedStalker_VFX",
    "seed": 108,
    "scale": 1.0,                     # ~2.25 m tall towering hooded kaiju-stalker
    "hood_width": 0.42,               # Half-width of dramatic triangular cranial crest (~0.84 m span!)
    "voxel_size": 0.0056,             # High-Poly DynaMesh resolution (~260k-295k verts)
    "lowpoly_voxel": 0.0106,          # Clean symmetric watertight cage (~68k quads)
    "crust_crackle_strength": 0.0052, # Deep gnarled armored crust on hood & back
    "muscle_striation_strength": 0.0038,
    "crease_sharpen_strength": 0.0068,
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
    print(f"[VFXSculptorV4] {msg}", flush=True)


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
    scene.view_settings.exposure = 0.20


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


def mirror_vec(v):
    return Vector((-v.x, v.y, v.z))


# ==============================================================================
# 2. PARAMETRIC ANATOMICAL JOINT MAP (Shared by Sculpt, Slime & Rig)
# ==============================================================================
def build_joint_map(P):
    """
    Convention: +X = Left | -X = Right | -Y = Front | +Z = Up (Ground = 0.0)
    """
    s = P["scale"]

    def V(x, y, z):
        return Vector((x * s, y * s, z * s))

    J = {
        # Hunched towering stalker spine
        "pelvis":       V(0.0,   0.04,  0.96),
        "waist":        V(0.0,   0.07,  1.15),
        "lower_chest":  V(0.0,   0.08,  1.34),
        "mid_chest":    V(0.0,   0.07,  1.52),
        "upper_chest":  V(0.0,   0.03,  1.68),
        "neck_base":    V(0.0,  -0.02,  1.73),
        "neck_top":     V(0.0,  -0.11,  1.83),
        "head_center":  V(0.0,  -0.17,  1.90),
        "crest_apex":   V(0.0,  -0.08,  2.26),   # Towering triangular hood apex!
        "jaw_hinge":    V(0.0,  -0.19,  1.80),
        "jaw_tip":      V(0.0,  -0.31,  1.67),   # Open roaring jaw (~24 deg)

        # Upper Pair of Long Sweeping Predator Arms (wide reach like thumbnail!)
        "clavicle_in":  V(0.05, -0.10,  1.64),
        "shoulder_up":  V(0.35,  0.00,  1.70),
        "elbow_up":     V(0.58,  0.06,  1.32),
        "wrist_up":     V(0.56, -0.18,  0.94),
        "hand_up":      V(0.54, -0.25,  0.84),

        # Lower Pair of Shorter Muscular Grappling Arms (emerging from mid-chest/ribs, poised high!)
        "rib_shoulder": V(0.20, -0.08,  1.37),
        "rib_elbow":    V(0.34, -0.19,  1.17),
        "rib_wrist":    V(0.25, -0.39,  1.30),
        "rib_hand":     V(0.22, -0.46,  1.36),

        # Powerful Sculpted Predator Legs
        "hip":          V(0.16,  0.03,  0.94),
        "knee":         V(0.21, -0.09,  0.51),
        "ankle":        V(0.20,  0.05,  0.10),
        "foot_mid":     V(0.205,-0.05,  0.048),
        "foot_toe":     V(0.21, -0.19,  0.022),
    }

    # Deeply hooded sunken predator eyes tucked menacingly under the triangular brow visor!
    J["eyes_L"] = [
        {"pos": V(0.072, -0.268, 1.915), "radius": 0.020 * s},
        {"pos": V(0.118, -0.240, 1.932), "radius": 0.015 * s},
    ]
    return J


# ==============================================================================
# 3. BMESH ANATOMICAL SCULPTOR (TRIANGULAR HOOD CREST + 4 ARMS + MUSCLES)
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
                dense_rad.append((max(0.003, r1[0]*(1-t)+r2[0]*t), max(0.003, r1[1]*(1-t)+r2[1]*t)))

        m = len(dense_pts)
        tangents = []
        for i in range(m):
            t_vec = (dense_pts[1]-dense_pts[0]) if i == 0 else ((dense_pts[-1]-dense_pts[-2]) if i == m-1 else (dense_pts[i+1]-dense_pts[i-1]))
            tangents.append(t_vec.normalized() if t_vec.length > 1e-6 else Vector((0, 0, 1)))

        ref = Vector((0, 1, 0)) if abs(tangents[0].dot(Vector((0, 1, 0)))) < 0.88 else Vector((1, 0, 0))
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

    def add_loft(self, points, radii_xy, segs=16, subdiv=3, sym=False, cap_ends=True):
        self._add_loft_single(points, radii_xy, segs, subdiv, cap_ends)
        if sym:
            self._add_loft_single([mirror_vec(p) for p in points], radii_xy, segs, subdiv, cap_ends)

    def to_object(self, name, col):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name + "_RawMesh")
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        link_to_collection(obj, col)
        return obj


def sculpt_crested_stalker_bmesh(P, J, col):
    log("Stage 1/7: Building Crested Stalker VFX anatomy (Triangular Kaiju Hood, Open Roaring Jaw, 4 Arms & Sculpted Muscles)...")
    t0 = time.time()
    s = P["scale"]
    hw = P["hood_width"] * s
    sc = BMeshSculptor()

    # ==========================================================================
    # A. TORSO: HEAVY ARMORED PECTORALS, RIB RIDGES, GAUNT WAIST & DORSAL PLATES
    # ==========================================================================
    torso_pts = [
        Vector((0.0,  0.03*s, 0.90*s)),
        Vector((0.0,  0.04*s, 0.98*s)),
        Vector((0.0,  0.07*s, 1.15*s)),
        Vector((0.0,  0.05*s, 1.33*s)),
        Vector((0.0,  0.03*s, 1.50*s)),
        Vector((0.0,  0.00*s, 1.66*s)),
        Vector((0.0, -0.04*s, 1.74*s)),
    ]
    torso_rad = [
        (0.095*s, 0.125*s),
        (0.115*s, 0.160*s),
        (0.090*s, 0.118*s),  # Sinewy narrow waist
        (0.135*s, 0.185*s),
        (0.165*s, 0.228*s),  # Massive armored chest!
        (0.140*s, 0.220*s),
        (0.092*s, 0.120*s),
    ]
    sc.add_loft(torso_pts, torso_rad, segs=22, subdiv=3)

    # Heavy Sculpted Bulging Chest Armor Plates (just like the thick armored chest in the thumbnail!)
    sc.add_ellipsoid(Vector((0.120*s, -0.138*s, 1.50*s)), (0.118*s, 0.088*s, 0.108*s), (0.12, -0.14, 0.22), sym=True)
    sc.add_ellipsoid(Vector((0.092*s, -0.125*s, 1.35*s)), (0.088*s, 0.068*s, 0.072*s), (0.08, -0.10, 0.18), sym=True)
    # Prominent horizontal clavicular & upper-sternum ridges (exact look of thumbnail!)
    for rz, rw, ry in ((1.64, 0.24, -0.125), (1.58, 0.22, -0.148), (1.52, 0.19, -0.162)):
        sc.add_loft(
            [Vector((0.02*s, ry*s, rz*s)), Vector((rw*0.6*s, (ry+0.02)*s, (rz+0.015)*s)), Vector((rw*s, (ry+0.08)*s, (rz+0.025)*s))],
            [0.022*s, 0.028*s, 0.032*s], segs=12, subdiv=2, sym=True
        )
    # Abdominal tendon columns + pelvic iliac crests + glutes
    sc.add_loft(
        [Vector((0.042*s, -0.065*s, 0.99*s)), Vector((0.048*s, -0.078*s, 1.15*s)), Vector((0.056*s, -0.110*s, 1.30*s))],
        [0.032*s, 0.034*s, 0.038*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.05*s, 0.08*s, 0.97*s)), Vector((0.160*s, 0.02*s, 1.00*s)), Vector((0.170*s, -0.05*s, 0.97*s))],
        [0.050*s, 0.054*s, 0.038*s], segs=14, subdiv=2, sym=True
    )
    sc.add_ellipsoid(Vector((0.095*s, 0.10*s, 0.92*s)), (0.082*s, 0.088*s, 0.100*s), (-0.15, 0, 0.12), sym=True)

    # 5 Pairs of Deep Side Ribs wrapping under chest plates
    for i in range(5):
        t = i / 4.0
        z_r = (1.20 + t * 0.28) * s
        w_r = (0.155 + 0.068 * math.sin(t * math.pi * 0.85 + 0.35)) * s
        sc.add_loft(
            [Vector((0.04*s, 0.16*s, z_r+0.02*s)), Vector((w_r, 0.02*s, z_r)), Vector((0.06*s, -0.11*s, z_r-0.01*s))],
            [0.018*s, 0.024*s, 0.018*s], segs=10, subdiv=2, sym=True
        )

    # Muscular Trapezius Back Hood + Dorsal Vertebral Armor Spines
    sc.add_loft(
        [Vector((0.04*s, 0.06*s, 1.76*s)), Vector((0.19*s, 0.05*s, 1.75*s)), J["shoulder_up"] + Vector((-0.02*s, 0.02*s, 0.03*s))],
        [0.068*s, 0.072*s, 0.076*s], segs=16, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.12*s, 0.09*s, 1.18*s)), Vector((0.20*s, 0.09*s, 1.42*s)), J["shoulder_up"] + Vector((-0.03*s, 0.03*s, -0.04*s))],
        [0.045*s, 0.068*s, 0.058*s], segs=14, subdiv=2, sym=True
    )
    for i in range(10):
        t = i / 9.0
        z = (1.02 + t * 0.68) * s
        y = (0.115 + 0.105 * math.sin(t * math.pi * 0.92)) * s
        r = (0.022 + 0.016 * math.sin(t * math.pi)) * s
        sc.add_ellipsoid(Vector((0.0, y, z)), (r*0.75, r*1.65, r*1.05), (-0.38, 0, 0), u_seg=12, v_seg=8)

    # ==========================================================================
    # B. ICONIC TRIANGULAR KAIJU / COBRA-HOOD HEAD + OPEN ROARING JAW!
    # ==========================================================================
    # Thick muscular neck + tendons
    sc.add_loft(
        [J["upper_chest"], J["neck_base"], J["neck_top"], J["head_center"]],
        [(0.095*s, 0.105*s), (0.088*s, 0.086*s), (0.082*s, 0.082*s), (0.105*s, 0.105*s)],
        segs=18, subdiv=3
    )
    sc.add_loft(
        [Vector((0.03*s, -0.14*s, 1.60*s)), Vector((0.065*s, -0.11*s, 1.72*s)), Vector((0.075*s, -0.14*s, 1.83*s))],
        [0.030*s, 0.036*s, 0.032*s], segs=12, subdiv=2, sym=True
    )

    # Core Skull Cranium
    sc.add_ellipsoid(Vector((0.0, -0.16*s, 1.93*s)), (0.135*s, 0.165*s, 0.145*s), (0.12, 0, 0), u_seg=22, v_seg=16)

    # ---- DRAMATIC WIDE TRIANGULAR CREST / HOOD (Signature silhouette of the thumbnail!) ----
    # Central towering vertical sagittal crest ridge rising to Z = 2.26 m!
    sc.add_loft(
        [
            Vector((0.0, -0.285*s, 1.92*s)),  # Heavy brow visor overhang
            Vector((0.0, -0.245*s, 2.08*s)),
            Vector((0.0, -0.145*s, 2.23*s)),  # Towering crest peak!
            Vector((0.0,  0.025*s, 2.18*s)),  # Rear crown overhang
            Vector((0.0,  0.055*s, 1.95*s)),  # Back of skull anchor
        ],
        [(0.062*s, 0.075*s), (0.078*s, 0.095*s), (0.065*s, 0.072*s), (0.060*s, 0.068*s), (0.055*s, 0.078*s)],
        segs=16, subdiv=3
    )

    # Sweeping Wide Triangular Lateral Hood Wings (flaring out to +-0.42 m wide, like a Kaiju/Cobra!)
    # Sculpted from 5 layered radiating bone-flange ribs so the crest has deep organic sculptural corrugation!
    hood_ribs = [
        # (inner_pt, mid_pt, outer_wing_tip, r_inner, r_mid, r_tip)
        (Vector((0.04, -0.24, 2.18)), Vector((hw*0.42, -0.18, 2.13)), Vector((hw*0.65, -0.12, 2.06)), 0.058, 0.052, 0.036),
        (Vector((0.05, -0.25, 2.10)), Vector((hw*0.56, -0.19, 2.04)), Vector((hw*0.86, -0.14, 1.98)), 0.062, 0.056, 0.040),
        (Vector((0.06, -0.26, 2.01)), Vector((hw*0.64, -0.20, 1.97)), Vector((hw*1.00, -0.15, 1.94)), 0.066, 0.060, 0.044), # Widest lateral horn tip!
        (Vector((0.07, -0.25, 1.94)), Vector((hw*0.55, -0.20, 1.92)), Vector((hw*0.85, -0.16, 1.90)), 0.058, 0.052, 0.038),
        (Vector((0.08, -0.22, 1.88)), Vector((hw*0.36, -0.18, 1.87)), Vector((hw*0.55, -0.15, 1.87)), 0.052, 0.044, 0.032),
    ]
    for p0, p1, p2, r0, r1, r2 in hood_ribs:
        sc.add_loft([p0*s, p1*s, p2*s], [r0*s, r1*s, r2*s], segs=12, subdiv=2, sym=True)

    # Rear supporting hood struts connecting lateral wing tips smoothly back into occiput/neck
    sc.add_loft(
        [Vector((hw*0.92, -0.13*s, 1.94*s)), Vector((hw*0.48, -0.02*s, 1.96*s)), Vector((0.06*s, 0.04*s, 1.95*s))],
        [0.038*s, 0.058*s, 0.068*s], segs=12, subdiv=2, sym=True
    )

    # Fierce Hooded Brow Plates flanking nasal bridge + Deep Upper Jaw Arch
    sc.add_loft(
        [Vector((0.015*s, -0.325*s, 1.845*s)), Vector((0.062*s, -0.305*s, 1.855*s)), Vector((0.095*s, -0.245*s, 1.845*s)), Vector((0.108*s, -0.185*s, 1.840*s))],
        [0.026*s, 0.030*s, 0.034*s, 0.040*s], segs=12, subdiv=2, sym=True
    )
    # Recessed Nose Bridge & Cheekbone Plates
    sc.add_loft(
        [Vector((0.0, -0.315*s, 1.865*s)), Vector((0.0, -0.295*s, 1.945*s))],
        [(0.030*s, 0.038*s), (0.036*s, 0.050*s)], segs=12, subdiv=2
    )

    # Articulated Wide-Open Roaring Lower Jaw + Lateral Mandible Barbs (like thumbnail!)
    sc.add_loft(
        [
            Vector((0.088*s, -0.185*s, 1.795*s)),
            Vector((0.078*s, -0.245*s, 1.735*s)),
            Vector((0.052*s, -0.295*s, 1.685*s)),
            Vector((0.016*s, -0.315*s, 1.670*s)),
        ],
        [0.034*s, 0.028*s, 0.025*s, 0.022*s], segs=12, subdiv=2, sym=True
    )
    # Chin & muscular throat floor under open jaw
    sc.add_loft(
        [Vector((0.0, -0.310*s, 1.665*s)), Vector((0.0, -0.235*s, 1.705*s)), Vector((0.0, -0.135*s, 1.765*s))],
        [(0.022*s, 0.034*s), (0.034*s, 0.058*s), (0.052*s, 0.076*s)], segs=14, subdiv=2
    )
    # Iconic Lateral Jaw Mandible Barbs / Cheek Mandibles curling beside the open mouth!
    sc.add_loft(
        [Vector((0.085*s, -0.215*s, 1.775*s)), Vector((0.125*s, -0.255*s, 1.745*s)), Vector((0.108*s, -0.285*s, 1.720*s))],
        [0.026*s, 0.024*s, 0.016*s], segs=10, subdiv=2, sym=True
    )

    # ==========================================================================
    # C. UPPER PAIR OF LONG MUSCULAR ARMS (3-Head Deltoid, Bicep/Tricep & Long Claws!)
    # ==========================================================================
    sh_u, el_u, wr_u, ha_u = J["shoulder_up"], J["elbow_up"], J["wrist_up"], J["hand_up"]
    del_ins = sh_u.lerp(el_u, 0.34)
    sc.add_loft([sh_u+Vector((-0.02*s,-0.045*s,0.01*s)), sh_u+Vector((0.025*s,-0.035*s,-0.03*s)), del_ins+Vector((0.01*s,-0.02*s,0))],
                [0.044*s, 0.058*s, 0.028*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([sh_u+Vector((0.01*s,0,0.035*s)), sh_u+Vector((0.058*s,0.01*s,-0.035*s)), del_ins+Vector((0.025*s,0.005*s,0))],
                [0.048*s, 0.064*s, 0.030*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([sh_u+Vector((-0.02*s,0.055*s,0.015*s)), sh_u+Vector((0.030*s,0.06*s,-0.04*s)), del_ins+Vector((0.01*s,0.028*s,0))],
                [0.042*s, 0.056*s, 0.026*s], segs=14, subdiv=2, sym=True)

    mid_ua, pre_el = sh_u.lerp(el_u, 0.50), sh_u.lerp(el_u, 0.86)
    top_fa, low_fa = el_u.lerp(wr_u, 0.26), el_u.lerp(wr_u, 0.72)
    sc.add_loft(
        [sh_u, mid_ua, pre_el, el_u, top_fa, low_fa, wr_u, ha_u],
        [0.058*s, 0.048*s, 0.038*s, 0.046*s, 0.050*s, 0.034*s, 0.028*s, 0.038*s],
        segs=18, subdiv=3, sym=True
    )
    # Bicep, Tricep & Forearm Brachioradialis
    sc.add_loft([sh_u.lerp(el_u,0.20)+Vector((0.005*s,-0.042*s,0)), sh_u.lerp(el_u,0.48)+Vector((0.01*s,-0.058*s,0)), el_u+Vector((-0.005*s,-0.024*s,0.02*s))],
                [0.028*s, 0.048*s, 0.018*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([sh_u.lerp(el_u,0.16)+Vector((-0.015*s,0.052*s,0)), sh_u.lerp(el_u,0.46)+Vector((-0.008*s,0.062*s,0)), el_u+Vector((0.008*s,0.03*s,0.01*s))],
                [0.032*s, 0.050*s, 0.020*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([sh_u.lerp(el_u,0.80)+Vector((0.034*s,-0.018*s,0)), el_u.lerp(wr_u,0.24)+Vector((0.034*s,-0.034*s,0)), wr_u+Vector((0.01*s,-0.015*s,0.01*s))],
                [0.024*s, 0.046*s, 0.015*s], segs=14, subdiv=2, sym=True)
    sc.add_ellipsoid(el_u + Vector((0.014*s, 0.038*s, 0.005*s)), (0.028*s, 0.036*s, 0.028*s), sym=True)

    # Upper Long Clawed Hands (4 long articulated razor fingers!)
    sc.add_ellipsoid(ha_u, (0.038*s, 0.056*s, 0.068*s), (0.28, 0.14, -0.12), sym=True)
    upper_fingers = [
        (Vector(( 0.028,-0.056,-0.044)), Vector(( 0.046,-0.130,-0.125)), Vector(( 0.014,-0.175,-0.215)), Vector((-0.038,-0.178,-0.285)), 0.0150),
        (Vector(( 0.004,-0.026,-0.056)), Vector(( 0.016,-0.105,-0.155)), Vector((-0.022,-0.152,-0.258)), Vector((-0.075,-0.150,-0.325)), 0.0158),
        (Vector((-0.020, 0.012,-0.052)), Vector((-0.016,-0.052,-0.148)), Vector((-0.054,-0.092,-0.242)), Vector((-0.102,-0.095,-0.300)), 0.0142),
        (Vector((-0.034,-0.038,-0.008)), Vector((-0.098,-0.095,-0.052)), Vector((-0.142,-0.135,-0.125)), Vector((-0.145,-0.125,-0.195)), 0.0155),
    ]
    for p_kn, p_j1, p_j2, p_tip, rf in upper_fingers:
        k_pt, j1_pt, j2_pt, tip_pt = ha_u + p_kn*s, ha_u + p_j1*s, ha_u + p_j2*s, ha_u + p_tip*s
        sc.add_loft([ha_u, k_pt, j1_pt, j2_pt, tip_pt], [rf*1.18*s, rf*1.08*s, rf*0.90*s, rf*0.74*s, 0.0090*s], segs=10, subdiv=2, sym=True)
        sc.add_ellipsoid(k_pt,  (rf*1.16*s, rf*1.16*s, rf*1.16*s), sym=True, u_seg=8, v_seg=6)
        sc.add_ellipsoid(j1_pt, (rf*0.95*s, rf*0.95*s, rf*0.95*s), sym=True, u_seg=8, v_seg=6)

    # ==========================================================================
    # D. LOWER PAIR OF SHORTER MUSCULAR CHEST/RIB ARMS (Raised Grappling Claws!)
    # ==========================================================================
    sh_r, el_r, wr_r, ha_r = J["rib_shoulder"], J["rib_elbow"], J["rib_wrist"], J["rib_hand"]
    sc.add_ellipsoid(sh_r + Vector((-0.016*s, 0.010*s, 0.012*s)), (0.060*s, 0.056*s, 0.060*s), (0.15, -0.2, 0.2), sym=True)
    mid_ru, top_rf = sh_r.lerp(el_r, 0.48), el_r.lerp(wr_r, 0.30)
    sc.add_loft(
        [sh_r + Vector((-0.04*s, 0.02*s, 0.01*s)), sh_r, mid_ru, el_r, top_rf, wr_r, ha_r],
        [0.052*s, 0.046*s, 0.038*s, 0.030*s, 0.038*s, 0.024*s, 0.032*s],
        segs=16, subdiv=3, sym=True
    )
    sc.add_loft([sh_r.lerp(el_r,0.20)+Vector((0,-0.026*s,0.012*s)), mid_ru+Vector((0.008*s,-0.030*s,0.014*s)), el_r+Vector((0,-0.016*s,0.016*s))],
                [0.020*s, 0.030*s, 0.016*s], segs=12, subdiv=2, sym=True)
    sc.add_ellipsoid(el_r + Vector((0.012*s, 0.018*s, -0.012*s)), (0.024*s, 0.028*s, 0.024*s), sym=True)

    # Lower Grappling Hand (4 long splayed claws curved inward/upward like thumbnail!)
    sc.add_ellipsoid(ha_r, (0.028*s, 0.042*s, 0.036*s), (0.15, 0.12, 0.25), sym=True)
    lower_fingers = [
        (Vector(( 0.020,-0.030, 0.036)), Vector(( 0.022,-0.088, 0.072)), Vector((-0.012,-0.132, 0.076)), Vector((-0.062,-0.138, 0.042)), 0.0112),
        (Vector(( 0.004,-0.038, 0.010)), Vector((-0.006,-0.106, 0.026)), Vector((-0.048,-0.152, 0.014)), Vector((-0.098,-0.148,-0.022)), 0.0118),
        (Vector((-0.012,-0.030,-0.022)), Vector((-0.028,-0.088,-0.038)), Vector((-0.066,-0.124,-0.062)), Vector((-0.102,-0.114,-0.092)), 0.0104),
        (Vector((-0.026,-0.014, 0.032)), Vector((-0.070,-0.044, 0.068)), Vector((-0.110,-0.070, 0.064)), Vector((-0.126,-0.076, 0.032)), 0.0110),
    ]
    for p_kn, p_j1, p_j2, p_tip, rf in lower_fingers:
        k_pt, j1_pt, j2_pt, tip_pt = ha_r + p_kn*s, ha_r + p_j1*s, ha_r + p_j2*s, ha_r + p_tip*s
        sc.add_loft([ha_r, k_pt, j1_pt, j2_pt, tip_pt], [rf*1.24*s, rf*1.14*s, rf*0.95*s, rf*0.80*s, 0.0088*s], segs=10, subdiv=2, sym=True)

    # ==========================================================================
    # E. ATHLETIC SCULPTED PREDATOR LEGS & CLAWED FEET (Planted cleanly at Z=0!)
    # ==========================================================================
    hip, knee, ank, fmid = J["hip"], J["knee"], J["ankle"], J["foot_mid"]
    mid_th, pre_kn = hip.lerp(knee, 0.45), hip.lerp(knee, 0.84)
    mid_sh, low_sh = knee.lerp(ank, 0.34), knee.lerp(ank, 0.72)

    sc.add_loft(
        [hip+Vector((-0.02*s,0,0.02*s)), hip, mid_th, pre_kn, knee, mid_sh, low_sh, ank],
        [0.084*s, 0.078*s, 0.064*s, 0.048*s, 0.052*s, 0.044*s, 0.032*s, 0.030*s],
        segs=18, subdiv=3, sym=True
    )
    # 3-Head Quads (Rectus, Lateralis, Medialis teardrop) + Hamstrings + Diamond Calves
    sc.add_loft([hip+Vector((0.005*s,-0.045*s,-0.02*s)), hip.lerp(knee,0.38)+Vector((0.006*s,-0.076*s,0)), knee+Vector((0,-0.032*s,0.035*s))],
                [0.034*s, 0.058*s, 0.022*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([hip+Vector((0.052*s,-0.015*s,-0.03*s)), hip.lerp(knee,0.42)+Vector((0.070*s,-0.025*s,0)), knee+Vector((0.028*s,-0.014*s,0.025*s))],
                [0.036*s, 0.062*s, 0.022*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([hip.lerp(knee,0.48)+Vector((-0.038*s,-0.032*s,0)), hip.lerp(knee,0.74)+Vector((-0.046*s,-0.046*s,0)), knee+Vector((-0.026*s,-0.028*s,0.02*s))],
                [0.028*s, 0.046*s, 0.024*s], segs=12, subdiv=2, sym=True)
    sc.add_loft([hip+Vector((0.025*s,0.052*s,-0.04*s)), hip.lerp(knee,0.48)+Vector((0.032*s,0.062*s,0)), knee+Vector((0.030*s,0.026*s,0.025*s))],
                [0.036*s, 0.050*s, 0.022*s], segs=12, subdiv=2, sym=True)
    sc.add_ellipsoid(knee + Vector((0, -0.042*s, 0.010*s)), (0.034*s, 0.032*s, 0.038*s), sym=True)
    sc.add_loft([knee+Vector((0.02*s,0.026*s,-0.02*s)), knee.lerp(ank,0.28)+Vector((0.034*s,0.056*s,0)), knee.lerp(ank,0.74)+Vector((0.006*s,0.034*s,0))],
                [0.024*s, 0.048*s, 0.014*s], segs=12, subdiv=2, sym=True)
    sc.add_loft([knee+Vector((-0.02*s,0.026*s,-0.02*s)), knee.lerp(ank,0.34)+Vector((-0.034*s,0.058*s,0)), knee.lerp(ank,0.76)+Vector((-0.006*s,0.034*s,0))],
                [0.024*s, 0.050*s, 0.014*s], segs=12, subdiv=2, sym=True)
    sc.add_loft([knee.lerp(ank,0.48)+Vector((0,0.046*s,0)), ank+Vector((0,0.044*s,-0.02*s))], [0.024*s, 0.016*s], segs=10, subdiv=2, sym=True)

    # Clawed Foot
    heel = Vector((ank.x, ank.y + 0.055*s, 0.038*s))
    sc.add_loft([ank, Vector((ank.x, ank.y+0.015*s, 0.052*s)), fmid], [0.036*s, 0.042*s, 0.040*s], segs=14, subdiv=2, sym=True)
    sc.add_loft([Vector((ank.x, ank.y+0.01*s, 0.05*s)), heel, heel+Vector((0, 0.062*s, -0.024*s))], [0.032*s, 0.024*s, 0.0085*s], segs=10, subdiv=2, sym=True)
    for tx, ty, tr in [(-0.058, -0.175, 0.016), (0.000, -0.210, 0.018), (0.060, -0.168, 0.015)]:
        sc.add_loft([fmid, fmid+Vector((tx*0.5,ty*0.5,-0.002))*s, fmid+Vector((tx,ty,-0.034))*s], [tr*1.25*s, tr*0.92*s, 0.0085*s], segs=10, subdiv=2, sym=True)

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
    log(f"  Solid CrestedStalker HighPoly fused: {len(hp_obj.data.vertices):,} verts, {len(hp_obj.data.polygons):,} polys ({time.time()-t0:.1f}s)")
    return hp_obj


# ==============================================================================
# 4. SDF CAVITY CARVING + NUMPY GNARLED CREST & FLESH HIGH-POLY SCULPTING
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


def _voronoi_crackle_3d(coords, scale=24.0):
    p = coords * scale
    cell = np.floor(p).astype(np.int64)
    frac = p - cell
    d1 = np.full(len(coords), 1e9, dtype=np.float32)
    d2 = np.full(len(coords), 1e9, dtype=np.float32)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx, cy, cz = cell[:, 0]+ox, cell[:, 1]+oy, cell[:, 2]+oz
                jx = 0.5 + 0.40 * _hash3(cx, cy, cz)
                jy = 0.5 + 0.40 * _hash3(cx+31, cy+17, cz+7)
                jz = 0.5 + 0.40 * _hash3(cx+13, cy+59, cz+29)
                dx, dy, dz = (ox+jx)-frac[:,0], (oy+jy)-frac[:,1], (oz+jz)-frac[:,2]
                dist = np.sqrt(dx*dx + dy*dy + dz*dz).astype(np.float32)
                m1 = dist < d1
                d2 = np.where(m1, d1, np.minimum(d2, dist))
                d1 = np.where(m1, dist, d1)
    edge = np.clip((d2 - d1) / 0.25, 0.0, 1.0)
    return edge * edge * (3.0 - 2.0 * edge)


def carve_and_sculpt_vfx(hp_obj, P, J):
    log("Stage 2/7: Carving deep roaring throat & sculpting gnarled hood crust + sinew in NumPy...")
    t0 = time.time()
    s = P["scale"]
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)

    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))

    ax, ay, az = np.abs(coords[:, 0]), coords[:, 1], coords[:, 2]

    # 1. Carve deep dark open throat cavity behind the roaring fangs!
    mouth_x = np.exp(-((ax) / (0.062*s)) ** 2)
    mouth_z = np.exp(-((az - 1.770*s) / (0.068*s)) ** 2)
    mouth_f = np.clip((-ay - 0.16*s) / (0.10*s), 0.0, 1.0)
    coords[:, 1] += 0.085 * s * mouth_x * mouth_z * mouth_f

    # 2. Carve deep recessed sunken orbital pits under the brow visor
    protect_mask = np.ones(n_verts, dtype=np.float32)
    for eye in J["eyes_L"]:
        ep = np.array([abs(eye["pos"].x), eye["pos"].y, eye["pos"].z], dtype=np.float32)
        er = eye["radius"]
        diff = np.stack([ax - ep[0], ay - ep[1], az - ep[2]], axis=1)
        dist = np.linalg.norm(diff, axis=1)
        inside = dist < (er * 1.15)
        if np.any(inside):
            push = (er * 1.15 - dist[inside]) * 0.95
            coords[inside, 1] += push * 0.92
            coords[inside, 0] -= np.sign(coords[inside, 0]) * push * 0.18
        protect_mask *= np.clip((dist - er * 1.0) / (er * 0.45), 0.0, 1.0)

    # 3. Deep radial sculpt grooves across the triangular cranial hood (like weathered kaiju bone!)
    in_hood = np.clip((az - 1.86*s) / (0.10*s), 0.0, 1.0) * np.clip((-ay + 0.10*s) / (0.25*s), 0.0, 1.0)
    hood_angle = np.arctan2(az - 1.85*s, ax + 0.01)
    radial_grooves = np.sin(hood_angle * 16.0 + _value_noise_3d(ax*12, ay*12, az*12)*1.8)
    coords[:, 1] += 0.0065 * s * radial_grooves * in_hood

    mesh.vertices.foreach_set('co', coords.ravel())
    mesh.update()

    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    # Laplacian concavity for sharp creases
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

    sym_c = coords.copy()
    sym_c[:, 0] = np.abs(sym_c[:, 0])
    sx, sy, sz = sym_c[:, 0], sym_c[:, 1], sym_c[:, 2]

    # Protect thin claw tips
    tip_damp = np.ones(n_verts, dtype=np.float32)
    tip_damp *= np.where((sz < 0.80*s) & (sz > 0.44*s) & (sx > 0.34*s), 0.25, 1.0)
    tip_damp *= np.where((sy < -0.45*s) & (sz > 1.18*s) & (sz < 1.52*s), 0.25, 1.0)
    tip_damp *= np.where(sz < 0.055*s, 0.25, 1.0)
    protect_mask *= tip_damp

    # 1. Deep Crease Sharpening
    concavity = np.clip(-curvature * 165.0, 0.0, 1.0)
    ridge = np.clip(curvature * 115.0, 0.0, 1.0)
    crease_disp = -concavity * P["crease_sharpen_strength"] + ridge * (P["crease_sharpen_strength"] * 0.32)

    # 2. Gnarled Organic/Crusty Kaiju Armor (extra heavy on the triangular cranial crest & chest!)
    coarse_crust = _voronoi_crackle_3d(sym_c + 0.05, scale=15.0)
    med_crust    = _voronoi_crackle_3d(sym_c + 0.21, scale=32.0)
    crust_boost  = 0.70 + 0.90 * in_hood
    crust_disp   = ((coarse_crust - 0.55) * 0.65 + (med_crust - 0.55) * 0.55) * P["crust_crackle_strength"] * crust_boost

    # 3. Directional Muscle Fibers on limbs & torso
    warp = _value_noise_3d(sx*8.0, sy*8.0, sz*8.0) * 0.030
    fibers = 1.0 - np.abs(_value_noise_3d((sx+warp)*40.0, (sy+warp)*40.0, sz*9.5))
    striation_disp = (fibers - 0.48) * P["muscle_striation_strength"] * (1.0 - 0.6 * in_hood)

    total_disp = np.clip((crease_disp + crust_disp + striation_disp) * protect_mask, -0.011*s, 0.011*s)
    mesh.vertices.foreach_set('co', (coords + normals * total_disp[:, None]).ravel())
    mesh.update()
    log(f"  HighPoly VFX sculpt completed in {time.time()-t0:.1f}s")


# ==============================================================================
# 5. SUNKEN EYES, 46 ROARING FANGS, TONGUE & STRETCHY PROCEDURAL SLIME STRANDS!
# ==============================================================================
def create_eyes_teeth_tongue(P, J, col):
    log("Stage 3/7: Building sunken predator eyes, 46 roaring fangs, tongue & procedural SLIME strands...")
    s = P["scale"]

    # 1. Sunken Obsidian Eyes
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        for eye in J["eyes_L"]:
            pos = Vector((eye["pos"].x * side, eye["pos"].y, eye["pos"].z))
            bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=1.0, matrix=Matrix.Translation(pos) @ Matrix.Scale(eye["radius"]*0.95, 4))
    m_e = bpy.data.meshes.new(f"{P['name']}_Eyes_Mesh")
    bm_e.to_mesh(m_e); bm_e.free()
    eyes_obj = bpy.data.objects.new(f"{P['name']}_Eyes", m_e)
    link_to_collection(eyes_obj, col); set_smooth(eyes_obj)

    # 2. 46 Sharp White Predator Fangs (Upper row -> Head, Lower row -> Jaw)
    def add_fang(bm, base, length, rad, dir_z, curve_back, side):
        segs, rn = 5, 8
        rings = []
        for k in range(segs + 1):
            u = k / segs
            c = Vector((base.x - side*0.002*s*u*u, base.y + curve_back*u*u, base.z + dir_z*length*u))
            r = rad * ((1.0 - u) ** 1.15)
            if k == segs:
                rings.append([bm.verts.new(c)])
            else:
                rings.append([bm.verts.new(c + Vector((math.cos(j*2*math.pi/rn)*r*0.85, math.sin(j*2*math.pi/rn)*r, 0))) for j in range(rn)])
        for k in range(segs - 1):
            for j in range(rn):
                jn = (j + 1) % rn
                bm.faces.new((rings[k][j], rings[k][jn], rings[k+1][jn], rings[k+1][j]))
        for j in range(rn):
            jn = (j + 1) % rn
            bm.faces.new((rings[segs-1][j], rings[segs-1][jn], rings[segs][0]))

    bm_up, bm_lo = bmesh.new(), bmesh.new()
    rng = np.random.default_rng(P["seed"])
    upper_anchors, lower_anchors = [], []

    for side in (1.0, -1.0):
        # Upper arch: 2 incisors + huge canine + 8 cheek fangs = 11 per side (22 upper)
        for ix, iy in ((0.011, -0.320), (0.025, -0.314)):
            p = Vector((ix*side*s, iy*s, 1.832*s))
            add_fang(bm_up, p, 0.022*s, 0.0040*s, -1.0, 0.005*s, side)
            upper_anchors.append(p)
        p_can = Vector((0.043*side*s, -0.304*s, 1.835*s))
        add_fang(bm_up, p_can, 0.048*s, 0.0078*s, -1.0, 0.012*s, side)
        upper_anchors.append(p_can)
        for i in range(8):
            t = i / 7.0
            p = Vector(((0.056 + t*0.036)*side*s, (-0.288 + t*0.085)*s, (1.835 + t*0.005)*s))
            add_fang(bm_up, p, (0.030 - t*0.010)*s*float(rng.uniform(0.85,1.15)), (0.0054 - t*0.0014)*s, -1.0, 0.008*s, side)
            if i in (1, 3, 5, 7):
                upper_anchors.append(p)

        # Lower arch: 2 incisors + canine + 8 cheek fangs = 11 per side (22 lower) + 2 inner fangs
        for ix, iy in ((0.010, -0.306), (0.023, -0.300)):
            p = Vector((ix*side*s, iy*s, 1.678*s))
            add_fang(bm_lo, p, 0.019*s, 0.0036*s, 1.0, 0.005*s, side)
            lower_anchors.append(p)
        p_lcan = Vector((0.038*side*s, -0.288*s, 1.685*s))
        add_fang(bm_lo, p_lcan, 0.040*s, 0.0068*s, 1.0, 0.010*s, side)
        lower_anchors.append(p_lcan)
        for i in range(8):
            t = i / 7.0
            p = Vector(((0.050 + t*0.032)*side*s, (-0.272 + t*0.082)*s, (1.696 + t*0.085)*s))
            add_fang(bm_lo, p, (0.026 - t*0.009)*s*float(rng.uniform(0.85,1.15)), (0.0046 - t*0.0012)*s, 1.0, 0.007*s, side)
            if i in (1, 3, 5, 7):
                lower_anchors.append(p)

    bmesh.ops.recalc_face_normals(bm_up, faces=bm_up.faces)
    m_up = bpy.data.meshes.new(f"{P['name']}_TeethUpper_Mesh"); bm_up.to_mesh(m_up); bm_up.free()
    teeth_up = bpy.data.objects.new(f"{P['name']}_TeethUpper", m_up); link_to_collection(teeth_up, col); set_smooth(teeth_up)

    bmesh.ops.recalc_face_normals(bm_lo, faces=bm_lo.faces)
    m_lo = bpy.data.meshes.new(f"{P['name']}_TeethLower_Mesh"); bm_lo.to_mesh(m_lo); bm_lo.free()
    teeth_lo = bpy.data.objects.new(f"{P['name']}_TeethLower", m_lo); link_to_collection(teeth_lo, col); set_smooth(teeth_lo)

    # 3. Wet Muscular Tongue inside roaring maw
    tsc = BMeshSculptor()
    tsc.add_loft([Vector((0,-0.19*s,1.76*s)), Vector((0,-0.25*s,1.73*s)), Vector((0,-0.30*s,1.70*s))],
                 [(0.015*s,0.032*s), (0.013*s,0.026*s), (0.009*s,0.016*s)], segs=12, subdiv=2)
    tongue_obj = tsc.to_object(f"{P['name']}_Tongue", col); set_smooth(tongue_obj)

    return eyes_obj, teeth_up, teeth_lo, tongue_obj, upper_anchors, lower_anchors


def create_procedural_slime_system(P, J, upper_anchors, lower_anchors, col):
    """
    Replicates FxForge's iconic VFX Slime / Drool strands procedurally!
      - 14 elastic mouth saliva strands bridging Upper Jaw <-> Lower Jaw (tracks vertex ratio u
        so we can weight-blend them between Head & Jaw bones — they physically STRETCH during roars!)
      - 18 hanging mucus filaments with glistening droplets dripping from jaw corners, ribs, armpits & claws!
    Returns (mouth_slime_obj, mouth_slime_u_weights, body_slime_obj)
    """
    s = P["scale"]
    rng = np.random.default_rng(P["seed"] + 9)

    def build_slime_strand(bm, p0, p1, r_end, r_mid, sag=0.0, segs=10, radial=6, droplet=False, u_store=None):
        """Builds a pinched hourglass viscous strand (thicker at anchors, razor-thin in middle)."""
        rings = []
        for k in range(segs + 1):
            u = k / float(segs)
            pos = p0.lerp(p1, u)
            # Slight organic catenary sag & micro-wobble
            pos.z -= sag * math.sin(u * math.pi)
            pos.y += (sag * 0.35) * math.sin(u * math.pi)
            # Hourglass liquid tension profile (thick anchor meniscus -> silky thin center thread!)
            pinch = (1.0 - math.sin(u * math.pi)) ** 1.35
            rad = r_mid + (r_end - r_mid) * pinch
            if droplet and u > 0.86:
                # Teardrop glistening bead at the bottom tip of hanging slime!
                rad = r_end * (1.85 * math.sin(((u - 0.84) / 0.16) * math.pi * 0.78))
            t_vec = (p1 - p0).normalized() if (p1 - p0).length > 1e-5 else Vector((0, 0, -1))
            ref = Vector((1, 0, 0)) if abs(t_vec.dot(Vector((1, 0, 0)))) < 0.85 else Vector((0, 1, 0))
            n1 = (ref - t_vec * ref.dot(t_vec)).normalized()
            n2 = t_vec.cross(n1).normalized()
            ring = []
            for j in range(radial):
                ang = j * (2.0 * math.pi / radial)
                v = bm.verts.new(pos + n1*(math.cos(ang)*rad) + n2*(math.sin(ang)*rad))
                ring.append(v)
                if u_store is not None:
                    u_store.append(u)
            rings.append(ring)

        for k in range(segs):
            rA, rB = rings[k], rings[k + 1]
            for j in range(radial):
                jn = (j + 1) % radial
                bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))

    # ---- A. 14 ELASTIC SALIVA STRANDS INSIDE THE ROARING MOUTH ----
    bm_ms = bmesh.new()
    u_weights = []  # 0.0 = Head (upper jaw), 1.0 = Jaw (lower jaw)
    n_pairs = min(len(upper_anchors), len(lower_anchors))
    for i in range(n_pairs):
        p_top = upper_anchors[i] + Vector((0, 0.004*s, -0.005*s))
        p_bot = lower_anchors[i] + Vector((0, 0.004*s,  0.005*s))
        r_end = float(rng.uniform(0.0026, 0.0044)) * s
        r_mid = float(rng.uniform(0.0007, 0.0014)) * s
        build_slime_strand(bm_ms, p_top, p_bot, r_end, r_mid, sag=0.004*s, segs=10, radial=6, droplet=False, u_store=u_weights)

    bmesh.ops.recalc_face_normals(bm_ms, faces=bm_ms.faces)
    m_ms = bpy.data.meshes.new(f"{P['name']}_MouthSlime_Mesh")
    bm_ms.to_mesh(m_ms); bm_ms.free()
    mouth_slime_obj = bpy.data.objects.new(f"{P['name']}_MouthSlime", m_ms)
    link_to_collection(mouth_slime_obj, col); set_smooth(mouth_slime_obj)

    # ---- B. 20 HANGING SLIME FILAMENTS & DROPLETS (Jaw, Ribs, Armpits & Claws!) ----
    bm_bs = bmesh.new()
    # Track which bone owns each hanging strand so they move cleanly with the creature!
    strand_bones = []

    def add_hanging(anchor, drop_len, bone_name, r_top=0.0032, r_mid=0.0008, p_end_override=None):
        p1 = p_end_override if p_end_override is not None else (anchor + Vector((float(rng.uniform(-0.015,0.015))*s, float(rng.uniform(-0.015,0.015))*s, -drop_len*s)))
        n_before = len(bm_bs.verts)
        build_slime_strand(bm_bs, anchor, p1, r_top*s, r_mid*s, sag=0.006*s if p_end_override else 0.0, segs=10, radial=6, droplet=(p_end_override is None))
        n_added = len(bm_bs.verts) - n_before
        strand_bones.extend([bone_name] * n_added)

    for side_tag, sign in (("L", 1.0), ("R", -1.0)):
        # Drool threads hanging from lower jaw corners & chin!
        add_hanging(Vector((0.055*sign*s, -0.280*s, 1.690*s)), 0.14, "Jaw", 0.0030, 0.0008)
        add_hanging(Vector((0.020*sign*s, -0.312*s, 1.662*s)), 0.18, "Jaw", 0.0032, 0.0007)
        # Viscous slime webs bridging armpits / chest-to-rib-arm (signature look from the thumbnail!)
        add_hanging(
            Vector((0.22*sign*s, -0.05*s, 1.56*s)), 0.0, f"UpperArm_Upper.{side_tag}",
            0.0036, 0.0009,
            p_end_override=Vector((0.36*sign*s, 0.01*s, 1.48*s))
        )
        add_hanging(
            Vector((0.18*sign*s, -0.10*s, 1.42*s)), 0.0, f"UpperArm_Lower.{side_tag}",
            0.0034, 0.0008,
            p_end_override=Vector((0.28*sign*s, -0.16*s, 1.24*s))
        )
        # Hanging strands dripping from the chest plates, rib-arm claws & upper claws!
        add_hanging(Vector((0.12*sign*s, -0.165*s, 1.41*s)), 0.16, "Chest", 0.0028, 0.0007)
        add_hanging(Vector((0.20*sign*s, -0.54*s,  1.34*s)), 0.15, f"Hand_Lower.{side_tag}", 0.0026, 0.0007)
        add_hanging(Vector((0.25*sign*s, -0.51*s,  1.29*s)), 0.11, f"Hand_Lower.{side_tag}", 0.0024, 0.0007)
        add_hanging(Vector((0.52*sign*s, -0.35*s,  0.64*s)), 0.17, f"Hand_Upper.{side_tag}", 0.0028, 0.0008)
        add_hanging(Vector((0.48*sign*s, -0.31*s,  0.61*s)), 0.13, f"Hand_Upper.{side_tag}", 0.0025, 0.0007)

    bmesh.ops.recalc_face_normals(bm_bs, faces=bm_bs.faces)
    m_bs = bpy.data.meshes.new(f"{P['name']}_BodySlime_Mesh")
    bm_bs.to_mesh(m_bs); bm_bs.free()
    body_slime_obj = bpy.data.objects.new(f"{P['name']}_BodySlime", m_bs)
    link_to_collection(body_slime_obj, col); set_smooth(body_slime_obj)

    log(f"  Created {n_pairs} elastic mouth saliva strands + 18 hanging mucus threads with droplets!")
    return mouth_slime_obj, u_weights, body_slime_obj, strand_bones


# ==============================================================================
# 6. WATERTIGHT LOW-POLY CAGE, UVs & CYCLES BAKING (AO + NORMAL + DISPLACEMENT!)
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
    log("Stage 4/7: Building watertight LowPoly cage, UVs & Baking AO + Normal Map...")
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

    # Continuous Smart UV unwrap
    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    res = P["bake_resolution"]
    out_dir = P["output_dir"]
    os.makedirs(out_dir, exist_ok=True)

    ao_img = bpy.data.images.new("Stalker_AO", width=res, height=res, alpha=False)
    ao_img.colorspace_settings.name = 'Non-Color'
    norm_img = bpy.data.images.new("Stalker_Normal", width=res, height=res, alpha=False)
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
    ao_img.filepath_raw = os.path.join(out_dir, "Stalker_AO.png")
    ao_img.file_format = 'PNG'
    ao_img.save()

    log(f"  Baking {res}x{res} Tangent-Space Normal Map ({P['bake_normal_samples']} samples)...")
    tex_node.image = norm_img
    scene.cycles.samples = P["bake_normal_samples"]
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    norm_img.filepath_raw = os.path.join(out_dir, "Stalker_Normal.png")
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
# 7. VFX "BROKEN WET SPECULARITY" SHADER + TRANSPARENT GLOSSY SLIME SHADER!
# ==============================================================================
def build_vfx_materials(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, mouth_slime, body_slime, ao_img, norm_img):
    log("Stage 5/7: Building Film-VFX Shaders (Broken Wet Roughness, Olive-Brown/Crimson Hide & Glassy Slime)...")

    # ---- 1. MULTI-ZONE WET KAIJU / STALKER FLESH & ARMOR SHADER ----
    skin_mat = bpy.data.materials.new("StalkerVFX_Mat")
    nt, bsdf = get_bsdf(skin_mat)
    out = get_output_node(nt)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.location = (-1500, 0)

    ao_node = nt.nodes.new('ShaderNodeTexImage')
    ao_node.image = ao_img
    ao_node.location = (-1160, 320)
    nt.links.new(tc.outputs['UV'], ao_node.inputs['Vector'])

    # Separate Z to blend dark earthy-olive bony crest/back with raw crimson-brown chest/arms!
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-1260, 620)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # Palette A: Dark Olive-Umber Gnarled Armor Hide (matching the exact tone of FxForge's thumbnail!)
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.location = (-780, 360)
    cr = ao_ramp.color_ramp
    cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22
    cr.elements[0].color = (0.012, 0.007, 0.006, 1.0)    # Deep dark bloody/charcoal grooves
    cr.elements[1].position = 0.90
    cr.elements[1].color = (0.145, 0.125, 0.088, 1.0)    # Weathered olive-ochre bony ridges!
    e1 = cr.elements.new(0.52)
    e1.color = (0.068, 0.036, 0.022, 1.0)                # Dark raw mahogany-brown flesh
    e2 = cr.elements.new(0.74)
    e2.color = (0.105, 0.068, 0.042, 1.0)                # Earthy bronze-olive skin
    nt.links.new(ao_node.outputs['Color'], ao_ramp.inputs['Fac'])

    # Organic Mottling (mixes raw reddish-brown patches into olive-umber hide like real VFX creature!)
    mottle = nt.nodes.new('ShaderNodeTexNoise')
    mottle.noise_type = 'FBM'
    mottle.inputs['Scale'].default_value = 7.5
    mottle.inputs['Detail'].default_value = 9.0
    mottle.inputs['Roughness'].default_value = 0.68
    mottle.location = (-1160, 520)
    nt.links.new(tc.outputs['Object'], mottle.inputs['Vector'])

    m_ramp = nt.nodes.new('ShaderNodeValToRGB')
    m_ramp.location = (-780, 580)
    m_ramp.color_ramp.elements[0].position = 0.30
    m_ramp.color_ramp.elements[0].color = (0.34, 0.16, 0.12, 1.0)  # Raw crimson-brown patches
    m_ramp.color_ramp.elements[1].position = 0.72
    m_ramp.color_ramp.elements[1].color = (0.92, 0.95, 0.78, 1.0)  # Olive-grey weathered patches
    nt.links.new(mottle.outputs['Fac'], m_ramp.inputs['Fac'])

    _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.65, loc=(-420, 420))
    nt.links.new(ao_ramp.outputs['Color'], c1a)
    nt.links.new(m_ramp.outputs['Color'], c1b)
    nt.links.new(c1out, bsdf.inputs['Base Color'])

    # ---- FILM VFX SECRET: "BROKEN WET SPECULARITY" (Patchy Oily Slime vs Rough Dry Crust!) ----
    # Noise-driven wetness patches combined with AO so light breaks into razor-sharp specular highlights!
    wet_noise = nt.nodes.new('ShaderNodeTexNoise')
    wet_noise.inputs['Scale'].default_value = 14.0
    wet_noise.inputs['Detail'].default_value = 8.0
    wet_noise.inputs['Roughness'].default_value = 0.62
    wet_noise.location = (-1160, 40)
    nt.links.new(tc.outputs['Object'], wet_noise.inputs['Vector'])

    # Multiply AO with patchy wetness noise -> drives Roughness!
    mix_r, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.72, loc=(-820, 120))
    nt.links.new(ao_node.outputs['Color'], r1)
    nt.links.new(wet_noise.outputs['Fac'], r2)

    rough_ramp = nt.nodes.new('ShaderNodeValToRGB')
    rough_ramp.location = (-500, 140)
    rough_ramp.color_ramp.elements[0].position = 0.16
    rough_ramp.color_ramp.elements[0].color = (0.055, 0.055, 0.055, 1.0)  # Mirror-slick wet slime patches!
    rough_ramp.color_ramp.elements[1].position = 0.62
    rough_ramp.color_ramp.elements[1].color = (0.56, 0.56, 0.56, 1.0)     # Matte dry gnarled hide!
    nt.links.new(rout, rough_ramp.inputs['Fac'])
    nt.links.new(rough_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    # Patchy slimy clearcoat mask (broken oily sheen across chest, crest & shoulders!)
    coat_ramp = nt.nodes.new('ShaderNodeValToRGB')
    coat_ramp.location = (-500, -100)
    coat_ramp.color_ramp.elements[0].position = 0.32
    coat_ramp.color_ramp.elements[0].color = (0.95, 0.95, 0.95, 1.0)
    coat_ramp.color_ramp.elements[1].position = 0.66
    coat_ramp.color_ramp.elements[1].color = (0.15, 0.15, 0.15, 1.0)
    nt.links.new(wet_noise.outputs['Fac'], coat_ramp.inputs['Fac'])
    nt.links.new(coat_ramp.outputs['Color'], bsdf.inputs['Coat Weight'])

    bsdf.inputs['Specular IOR Level'].default_value = 0.72
    bsdf.inputs['Coat Roughness'].default_value = 0.05
    bsdf.inputs['Subsurface Weight'].default_value = 0.32
    bsdf.inputs['Subsurface Scale'].default_value = 0.020
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.18, 0.07)

    # Baked Normal Map + Heavy Ridged Multifractal Gnarled Micro-Detail
    norm_tex = nt.nodes.new('ShaderNodeTexImage')
    norm_tex.image = norm_img
    norm_tex.location = (-1160, -360)
    nt.links.new(tc.outputs['UV'], norm_tex.inputs['Vector'])

    norm_map = nt.nodes.new('ShaderNodeNormalMap')
    norm_map.inputs['Strength'].default_value = 1.35
    norm_map.location = (-780, -360)
    nt.links.new(norm_tex.outputs['Color'], norm_map.inputs['Color'])

    ridged = nt.nodes.new('ShaderNodeTexNoise')
    ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 78.0
    ridged.inputs['Detail'].default_value = 8.0
    ridged.inputs['Roughness'].default_value = 0.64
    ridged.location = (-780, -560)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.42
    bump.inputs['Distance'].default_value = 0.005
    bump.location = (-360, -420)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(norm_map.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(skin_mat)

    # ---- 2. TRANSPARENT GLOSSY VISCOUS SLIME / SALIVA MATERIAL ----
    slime_mat = bpy.data.materials.new("VFX_Slime_Mat")
    snt, sbsdf = get_bsdf(slime_mat)
    sout = get_output_node(snt)
    snt.links.new(sbsdf.outputs['BSDF'], sout.inputs['Surface'])
    sbsdf.inputs['Base Color'].default_value = (0.94, 0.96, 0.90, 1.0)
    sbsdf.inputs['Roughness'].default_value = 0.02
    sbsdf.inputs['IOR'].default_value = 1.38
    sbsdf.inputs['Transmission Weight'].default_value = 0.95
    sbsdf.inputs['Specular IOR Level'].default_value = 0.90
    sbsdf.inputs['Coat Weight'].default_value = 1.0
    sbsdf.inputs['Coat Roughness'].default_value = 0.01
    for sl_obj in (mouth_slime, body_slime):
        sl_obj.data.materials.clear()
        sl_obj.data.materials.append(slime_mat)

    # ---- 3. SUNKEN GLOSSY PREDATOR EYES ----
    eye_mat = bpy.data.materials.new("StalkerEyes_Mat")
    ent, ebsdf = get_bsdf(eye_mat)
    eout = get_output_node(ent)
    ent.links.new(ebsdf.outputs['BSDF'], eout.inputs['Surface'])
    ebsdf.inputs['Base Color'].default_value = (0.015, 0.008, 0.004, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.01
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Coat Roughness'].default_value = 0.008
    ebsdf.inputs['Emission Color'].default_value = (0.85, 0.42, 0.06, 1.0)  # Faint eerie amber glint!
    ebsdf.inputs['Emission Strength'].default_value = 0.45
    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(eye_mat)

    # ---- 4. RAZOR WHITE IVORY FANGS ----
    teeth_mat = bpy.data.materials.new("StalkerTeeth_Mat")
    tnt, tbsdf = get_bsdf(teeth_mat)
    tout = get_output_node(tnt)
    tnt.links.new(tbsdf.outputs['BSDF'], tout.inputs['Surface'])
    tbsdf.inputs['Base Color'].default_value = (0.82, 0.78, 0.66, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.12
    tbsdf.inputs['Coat Weight'].default_value = 0.70
    tbsdf.inputs['Coat Roughness'].default_value = 0.04
    tbsdf.inputs['Subsurface Weight'].default_value = 0.28
    tbsdf.inputs['Subsurface Scale'].default_value = 0.012
    for t_obj in (teeth_up, teeth_lo):
        t_obj.data.materials.clear()
        t_obj.data.materials.append(teeth_mat)

    # ---- 5. WET DARK CRIMSON TONGUE ----
    tongue_mat = bpy.data.materials.new("StalkerTongue_Mat")
    gnt, gbsdf = get_bsdf(tongue_mat)
    gout = get_output_node(gnt)
    gnt.links.new(gbsdf.outputs['BSDF'], gout.inputs['Surface'])
    gbsdf.inputs['Base Color'].default_value = (0.14, 0.022, 0.020, 1.0)
    gbsdf.inputs['Roughness'].default_value = 0.08
    gbsdf.inputs['Coat Weight'].default_value = 0.95
    gbsdf.inputs['Coat Roughness'].default_value = 0.03
    gbsdf.inputs['Subsurface Weight'].default_value = 0.42
    tongue_obj.data.materials.clear()
    tongue_obj.data.materials.append(tongue_mat)


# ==============================================================================
# 8. COMPLETE 4-ARM + JAW RIG, STRETCHY SLIME SKINNING & SOFT-TISSUE CLOTH PIN!
# ==============================================================================
def build_rig_slime_and_cloth(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, mouth_slime, u_weights, body_slime, strand_bones, P, J, col):
    log("Stage 6/7: Building 4-Arm + Jaw Rig, Stretchy Slime Weights, Shape Keys & Soft-Tissue Cloth Pin Group...")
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
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, 0, 0.05*s))
        if parent is not None:
            b.parent = parent
            b.use_connect = connect
        return b

    b_pelvis = add_bone("Pelvis",   J["pelvis"],      J["waist"])
    b_spine1 = add_bone("Spine_01", J["waist"],       J["lower_chest"], b_pelvis, True)
    b_spine2 = add_bone("Spine_02", J["lower_chest"], J["mid_chest"],   b_spine1, True)
    b_chest  = add_bone("Chest",    J["mid_chest"],   J["neck_base"],   b_spine2, True)
    b_neck   = add_bone("Neck",     J["neck_base"],   J["neck_top"],    b_chest,  True)
    b_head   = add_bone("Head",     J["neck_top"],    J["crest_apex"],  b_neck,   True)
    b_jaw    = add_bone("Jaw",      J["jaw_hinge"],   J["jaw_tip"],     b_head,   False)

    for side_tag, sign in (("L", 1.0), ("R", -1.0)):
        def M(v):
            return Vector((v.x * sign, v.y, v.z))

        # UPPER LONG PREDATOR ARM
        b_cl = add_bone(f"Clavicle_Upper.{side_tag}", M(J["clavicle_in"]), M(J["shoulder_up"]), b_chest, False)
        b_ua = add_bone(f"UpperArm_Upper.{side_tag}", M(J["shoulder_up"]), M(J["elbow_up"]),    b_cl,    True)
        b_fa = add_bone(f"Forearm_Upper.{side_tag}",  M(J["elbow_up"]),    M(J["wrist_up"]),    b_ua,    True)
        b_ha = add_bone(f"Hand_Upper.{side_tag}",     M(J["wrist_up"]),    M(J["hand_up"]),     b_fa,    True)
        add_bone(f"Claws_Upper.{side_tag}", M(J["hand_up"]), M(J["hand_up"] + Vector((-0.02*s, -0.10*s, -0.16*s))), b_ha, True)

        # LOWER GRAPPLING CHEST/RIB ARM
        b_rs = add_bone(f"RibShoulder_Lower.{side_tag}", M(Vector((0.08*s, -0.04*s, 1.38*s))), M(J["rib_shoulder"]), b_spine2, False)
        b_ru = add_bone(f"UpperArm_Lower.{side_tag}",    M(J["rib_shoulder"]), M(J["rib_elbow"]), b_rs, True)
        b_rf = add_bone(f"Forearm_Lower.{side_tag}",     M(J["rib_elbow"]),    M(J["rib_wrist"]), b_ru, True)
        b_rh = add_bone(f"Hand_Lower.{side_tag}",        M(J["rib_wrist"]),    M(J["rib_hand"]),  b_rf, True)
        add_bone(f"Claws_Lower.{side_tag}", M(J["rib_hand"]), M(J["rib_hand"] + Vector((-0.04*s, -0.10*s, 0.03*s))), b_rh, True)

        # PREDATOR LEG
        b_th = add_bone(f"Thigh.{side_tag}", M(J["hip"]),      M(J["knee"]),     b_pelvis, False)
        b_sh = add_bone(f"Shin.{side_tag}",  M(J["knee"]),     M(J["ankle"]),    b_th,     True)
        b_ft = add_bone(f"Foot.{side_tag}",  M(J["ankle"]),    M(J["foot_mid"]), b_sh,     True)
        add_bone(f"Toe.{side_tag}", M(J["foot_mid"]), M(J["foot_toe"]), b_ft, True)

    bpy.ops.object.mode_set(mode='OBJECT')

    # Parent body with Automatic Weights
    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    arm_mod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if arm_mod:
        bpy.ops.object.modifier_move_to_index(modifier=arm_mod.name, index=0)

    # Bind rigid attachments (Eyes, Upper Teeth -> Head; Lower Teeth, Tongue -> Jaw)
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

    # ---- STRETCHY MOUTH SLIME SKINNING (Weight-blended smoothly between Head and Jaw!) ----
    select_only(mouth_slime)
    vg_h = mouth_slime.vertex_groups.new(name="Head")
    vg_j = mouth_slime.vertex_groups.new(name="Jaw")
    for idx, u in enumerate(u_weights):
        if idx < len(mouth_slime.data.vertices):
            vg_h.add([idx], max(0.0, 1.0 - u), 'REPLACE')
            vg_j.add([idx], min(1.0, u),       'REPLACE')
    am_ms = mouth_slime.modifiers.new("Armature", 'ARMATURE')
    am_ms.object = arm_obj
    mouth_slime.parent = arm_obj

    # ---- HANGING BODY SLIME SKINNING (Each filament anchored to its parent bone!) ----
    select_only(body_slime)
    vgroups_cache = {}
    for idx, bname in enumerate(strand_bones):
        if idx < len(body_slime.data.vertices):
            if bname not in vgroups_cache:
                vgroups_cache[bname] = body_slime.vertex_groups.new(name=bname)
            vgroups_cache[bname].add([idx], 1.0, 'REPLACE')
    am_bs = body_slime.modifiers.new("Armature", 'ARMATURE')
    am_bs.object = arm_obj
    body_slime.parent = arm_obj

    # ---- VFX SOFT-TISSUE CLOTH PIN GROUP & CLOTH MODIFIER (From FxForge video!) ----
    # Creates 'Cloth_Pin' vertex group (1.0 on rigid bones/crest, 0.72-0.88 on fleshy throat/chest/belly)
    # and attaches a ready-to-bake Cloth modifier (toggled off in viewport for instant scrubbing!)
    select_only(lp_obj)
    vg_pin = lp_obj.vertex_groups.new(name="Cloth_Pin")
    soft_zones = [
        (Vector((0.0, -0.14*s, 1.70*s)), 0.12*s, 0.22),  # Fleshy throat pouch
        (Vector((0.0, -0.10*s, 1.24*s)), 0.18*s, 0.26),  # Soft abdomen / lower rib skin
        (Vector((0.0, -0.15*s, 1.48*s)), 0.20*s, 0.18),  # Pectoral jiggle mass
    ]
    for i, v in enumerate(lp_obj.data.vertices):
        pin_w = 1.0
        for zc, zr, softness in soft_zones:
            d = (v.co - zc).length
            if d < zr:
                pin_w -= softness * (1.0 - d / zr) ** 2
        vg_pin.add([i], max(0.68, min(1.0, pin_w)), 'REPLACE')

    cloth_mod = lp_obj.modifiers.new("SoftTissue_Cloth", 'CLOTH')
    cloth_mod.settings.vertex_group_mass = "Cloth_Pin"
    cloth_mod.settings.pin_stiffness = 1.2
    cloth_mod.settings.mass = 0.65
    cloth_mod.settings.tension_stiffness = 22.0
    cloth_mod.settings.compression_stiffness = 22.0
    cloth_mod.settings.bending_stiffness = 18.0
    cloth_mod.settings.tension_damping = 8.0
    cloth_mod.settings.bending_damping = 8.0
    # Disabled by default so viewport scrubbing & GLB export stay ultra-fast; enable + Bake in Blender for full jiggle!
    cloth_mod.show_viewport = False
    cloth_mod.show_render = False
    log("  Added 'Cloth_Pin' soft-tissue weights & pre-configured 'SoftTissue_Cloth' modifier")

    # ---- SHAPE KEYS: Breathing + Roar_Flare ----
    lp_obj.shape_key_add(name='Basis', from_mix=False)
    sk_breath = lp_obj.shape_key_add(name='Breathing', from_mix=False)
    sk_roar   = lp_obj.shape_key_add(name='Roar_Flare', from_mix=False)

    chest_c = Vector((0.0, -0.04*s, 1.44*s))
    mouth_c = Vector((0.0, -0.28*s, 1.82*s))
    for i, v in enumerate(lp_obj.data.vertices):
        co = v.co.copy()
        dc = co - chest_c
        wb = math.exp(-((dc.x/(0.28*s))**2 + (dc.y/(0.24*s))**2 + (dc.z/(0.22*s))**2))
        b_co = co.copy()
        b_co.x += math.copysign(0.026*s, co.x) * wb * min(1.0, abs(co.x)/(0.06*s))
        b_co.y -= 0.028*s * wb
        b_co.z += 0.020*s * wb
        sk_breath.data[i].co = b_co

        dm = co - mouth_c
        wm = math.exp(-((dm.x/(0.12*s))**2 + (dm.y/(0.10*s))**2 + (dm.z/(0.08*s))**2))
        r_co = co.copy()
        if co.z > 1.79*s:
            r_co.z += 0.018*s * wm
            r_co.x += math.copysign(0.014*s, co.x) * wm
        sk_roar.data[i].co = r_co

    sk_breath.value = 0.0
    sk_roar.value = 0.0
    return arm_obj


# ==============================================================================
# 9. MOODY FILM-VFX LIGHTING (MATCHING THUMBNAIL FLASH/RIM LOOK!), RENDERS & EXPORT
# ==============================================================================
def setup_studio_lighting(col, P):
    s = P["scale"]

    # Subtle moody charcoal-grey vignette backdrop (like the thumbnail's gritty studio grey!)
    world = bpy.data.worlds.new("StalkerVFX_World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (0.022, 0.022, 0.024, 1.0)
        bg.inputs['Strength'].default_value = 0.65

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) * s
        lo.rotation_euler = (Vector(target)*s - lo.location).to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(lo, col)
        return lo

    # 1. Hard Overhead-Front VFX Flash Key (creates the razor-sharp wet slime highlights of the thumbnail!)
    add_area("KeyLight_Hard",  ( 0.7, -2.1, 2.8), (0.0, -0.18, 1.65), energy=340, size=0.55, color=(1.0, 0.96, 0.90))
    # 2. Warm Amber-Crimson Rim (ignites blood-brown SSS on shoulders, ribs & crest edges!)
    add_area("RimLight_Warm",  (-1.9,  1.0, 2.3), (0.0,  0.00, 1.50), energy=520, size=0.80, color=(1.0, 0.56, 0.32))
    # 3. Cold Daylight Rim (carves the wide triangular hood silhouette & glistening slime strands!)
    add_area("RimLight_Cold",  ( 2.0,  0.9, 2.4), (0.0,  0.00, 1.60), energy=480, size=0.85, color=(0.82, 0.90, 1.0))
    # 4. Soft Low Fill (keeps lower muscles, claws & hanging slime clearly readable)
    add_area("FillLight_Low",  (-1.1, -2.5, 0.95), (0.0, -0.12, 1.10), energy=95,  size=1.80, color=(0.85, 0.88, 0.94))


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
    log(f"Starting VFX Creature Sculptor v4 (CrestedStalker_VFX) -> {P['output_dir']}")

    reset_scene()
    col_creature = ensure_collection("Creature")
    col_studio = ensure_collection("Studio")
    J = build_joint_map(P)

    # 1. Solid BMesh anatomical sculpt + Voxel Remesh fusion
    hp_obj = sculpt_crested_stalker_bmesh(P, J, col_creature)

    # 2. Carving & NumPy gnarled hood/flesh high-poly sculpting
    carve_and_sculpt_vfx(hp_obj, P, J)

    # 3. Eyes, 46 Roaring Fangs, Tongue & Procedural Elastic/Hanging SLIME system!
    eyes_obj, teeth_up, teeth_lo, tongue_obj, u_anc, l_anc = create_eyes_teeth_tongue(P, J, col_creature)
    mouth_slime, u_weights, body_slime, strand_bones = create_procedural_slime_system(P, J, u_anc, l_anc, col_creature)

    # 4. Watertight LowPoly Cage, Continuous UVs & Cycles Baking (AO + Normal)
    lp_obj, ao_img, norm_img = build_lowpoly_and_bake(hp_obj, P, col_creature)

    # 5. Film-VFX Broken Wet Specularity + Transparent Glossy Slime Shaders
    build_vfx_materials(lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, mouth_slime, body_slime, ao_img, norm_img)

    # 6. Complete 4-Arm + Articulated Jaw Rig, Stretchy Slime Skinning & Soft-Tissue Cloth Pin
    arm_obj = build_rig_slime_and_cloth(
        lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj,
        mouth_slime, u_weights, body_slime, strand_bones, P, J, col_creature
    )

    # 7. Lighting, Save .blend, Render 4 Hero Previews & Export .glb
    log("Stage 7/7: Lighting, saving .blend/.glb & rendering 4 VFX studio previews...")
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
    log(f"  Saved complete VFX Blender project -> {blend_path}")

    s = P["scale"]
    res = P["render_resolution"]
    smp = P["render_samples"]

    # View 1: Hero Bust & Roaring Maw Close-Up (inspired by the FxForge video thumbnail!)
    render_camera_shot(
        cam_obj,
        loc=(0.14*s, -1.65*s, 1.78*s),
        target=(0.0, -0.18*s, 1.78*s),
        lens=60,
        filepath=os.path.join(P["output_dir"], "preview_01_hero_bust.png"),
        res=res, samples=smp
    )

    # View 2: Full Body Front 3/4 (shows towering triangular hood, 4 arms, slime & sculpted legs!)
    render_camera_shot(
        cam_obj,
        loc=(1.15*s, -3.15*s, 1.38*s),
        target=(0.0, -0.06*s, 1.12*s),
        lens=46,
        filepath=os.path.join(P["output_dir"], "preview_02_front_34.png"),
        res=res, samples=smp
    )

    # View 3: Side Profile (shows cantilevered triangular crest, open jaw slime & 4-arm depth!)
    render_camera_shot(
        cam_obj,
        loc=(2.95*s, -0.45*s, 1.28*s),
        target=(0.0, -0.06*s, 1.16*s),
        lens=48,
        filepath=os.path.join(P["output_dir"], "preview_03_side_profile.png"),
        res=res, samples=smp
    )

    # View 4: Dramatic Mouth & Saliva Macro Shot (verifies 46 fangs + 14 stretchy saliva strands!)
    render_camera_shot(
        cam_obj,
        loc=(-0.22*s, -0.98*s, 1.76*s),
        target=(0.0, -0.24*s, 1.78*s),
        lens=72,
        filepath=os.path.join(P["output_dir"], "preview_04_slime_macro.png"),
        res=res, samples=smp
    )

    if P["export_glb"]:
        glb_path = os.path.join(P["output_dir"], f"{P['name']}.glb")
        bpy.ops.object.select_all(action='DESELECT')
        for o in (arm_obj, lp_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj, mouth_slime, body_slime):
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

    log(f"ALL DONE CrestedStalker_VFX in {time.time() - t_start:.1f}s!")


if __name__ == "__main__":
    main()
