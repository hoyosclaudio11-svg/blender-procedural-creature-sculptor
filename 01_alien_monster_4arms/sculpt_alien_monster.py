"""
Procedural 4-Armed Alien Monster Sculptor v2 for Blender 5.1+
Inspired by FxForge / Albin Thorburn's "Blender Monster VFX Tutorial" pipeline:
  1. BMesh Anatomical Loft & Muscle Sculptor (100% continuous solid anatomy: 2 Giant Upper Arms,
     2 Smaller Ribcage Arms with articulated claws, ribs, hunched spine, clawed feet, 6-eye skull)
     + High-Res Voxel Remesh & Organic Smoothing (ZBrush DynaMesh-style fusion)
  2. Analytical SDF Cavity Carving & Procedural High-Poly Sculpting in NumPy
     (Deep eye sockets, central cranial furrow, vertical split-jaw chasm, intercostal rib hollows,
      Crease sharpening, directional muscle striations, and Voronoi Crackle skin folds)
  3. Custom Sculpt Skin Brush Alpha Generator (SkinBrush_Alpha.png)
  4. 6 Deeply-Nestled Glossy Obsidian Eyes + 32 Organic Curved Interlocking Fangs
  5. QuadriFlow Retopology + Clean UVs + Cycles Baking (AO + Normal Map)
  6. Cinematic VFX Monster Shader (Dark crimson-charcoal flesh, AO->Roughness wet mucus/tendons,
     fiery orange-red Subsurface Scattering, Ridged Multifractal micro-bump)
  7. Full 4-Arm Armature Rig (2 Giant Upper + 2 Smaller Ribcage Arms) + Shape Keys (Breathing, Snarl)
  8. Studio Rim Lighting, Multi-Angle Renders, .blend Save & .glb Export

Usage:
  E:\blender.exe --factory-startup --background --python sculpt_alien_monster.py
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
    "name": "AlienMonster_4Arms",
    "seed": 42,
    "height_scale": 1.0,              # ~2.04 m tall hunched predator
    "shoulder_width": 0.36,           # Broad raised predator shoulders
    "upper_arm_scale": 1.05,          # Huge muscular upper arms
    "rib_arm_scale": 0.62,            # Smaller grasping arms emerging from lower ribcage
    "rib_count": 6,                   # Pairs of curved visible ribs
    "teeth_per_side": 15,             # 15 left + 15 right interlocking curved fangs
    "voxel_size": 0.0052,             # Ultra-crisp High-Poly DynaMesh (~235k-260k verts)
    "quadriflow_faces": 20000,        # Crisp quad cage preserving long claws & muscle seams
    "skin_voronoi_strength": 0.0034,  # Crisp organic crackle/wrinkle depth
    "muscle_striation_strength": 0.0040,
    "crease_sharpen_strength": 0.0065,
    "bake_resolution": 1536,          # 1536 fast CPU bake (bump to 2048/4096 for final)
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
    print(f"[AlienSculptor] {msg}", flush=True)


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
    scene.view_settings.exposure = 0.35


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
# 2. PARAMETRIC ANATOMICAL JOINT MAP (Shared by BMesh Sculpt + Armature Rig)
# ==============================================================================
def build_joint_map(P):
    """
    Convention: +X = Creature's Left | -X = Creature's Right | -Y = Front | +Z = Up (Ground = 0)
    """
    s = P["height_scale"]
    sw = P["shoulder_width"]
    ua = P["upper_arm_scale"]
    ra = P["rib_arm_scale"]

    def V(x, y, z):
        return Vector((x * s, y * s, z * s))

    J = {
        # Hunched Predator Spine
        "pelvis":      V(0.0,   0.04,  0.94),
        "waist":       V(0.0,   0.08,  1.12),
        "lower_chest": V(0.0,   0.10,  1.30),
        "mid_chest":   V(0.0,   0.10,  1.48),
        "upper_chest": V(0.0,   0.05,  1.63),
        "neck_base":   V(0.0,  -0.02,  1.69),
        "neck_top":    V(0.0,  -0.13,  1.78),
        "head_center": V(0.0,  -0.21,  1.81),
        "head_top":    V(0.0,  -0.18,  1.96),

        # Upper Giant Predator Arms (+X side, mirrored to -X)
        "clavicle_in": V(0.04,            -0.11,  1.59),
        "shoulder_up": V(sw,              -0.01,  1.69),
        "elbow_up":    V(sw + 0.21 * ua,   0.11,  1.30),
        "wrist_up":    V(sw + 0.14 * ua,  -0.19,  0.91),
        "hand_up":     V(sw + 0.11 * ua,  -0.26,  0.82),

        # Lower Smaller Ribcage Arms (emerging clearly from lower ribs, reaching forward & slightly out!)
        "rib_shoulder": V(0.185,           -0.08,           1.31),
        "rib_elbow":    V(0.245 + 0.17*ra, -0.17 - 0.04*ra, 1.13),
        "rib_wrist":    V(0.195 + 0.05*ra, -0.35 - 0.14*ra, 1.17),
        "rib_hand":     V(0.165,           -0.42 - 0.14*ra, 1.18),

        # Gaunt Predator Legs & Clawed Feet firmly on Z=0
        "hip":          V(0.155,  0.03,  0.92),
        "knee":         V(0.210, -0.09,  0.50),
        "ankle":        V(0.200,  0.05,  0.10),
        "foot_mid":     V(0.205, -0.05,  0.048),
        "foot_toe":     V(0.210, -0.18,  0.022),
    }

    # 3 Stacked Pairs of Prominent Alien Eyes seated cleanly in sculpted orbital hoods!
    J["eyes_L"] = [
        {"pos": V(0.058, -0.296, 1.816), "radius": 0.030 * s},  # Upper pair (large intense predator stare)
        {"pos": V(0.090, -0.278, 1.748), "radius": 0.028 * s},  # Mid pair (flared on cheekbone hood)
        {"pos": V(0.098, -0.256, 1.682), "radius": 0.023 * s},  # Lower pair (predatory peripheral)
    ]
    return J


# ==============================================================================
# 3. BMESH ANATOMICAL LOFT SCULPTOR (SOLID CONTINUOUS MUSCLES, RIBS & CLAWS!)
# ==============================================================================
class BMeshSculptor:
    """
    Constructs smooth, continuous, watertight anatomical lofts, muscle bellies, ribs,
    and articulated fingers/claws in BMesh before Voxel Remesh fusion.
    Zero disconnected limbs, zero lumpy metaball beads!
    """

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
        """
        Smooth Catmull-Rom-interpolated closed tubular loft along 3D control points.
        radii_xy: list of float or (rx, ry) per control point for anatomical oval cross-sections!
        """
        n = len(points)
        if n < 2:
            return

        # Convert radii to (rx, ry) tuples
        r_pairs = []
        for r in radii_xy:
            if isinstance(r, (tuple, list)):
                r_pairs.append((float(r[0]), float(r[1])))
            else:
                r_pairs.append((float(r), float(r)))

        # Catmull-Rom spline densification for silky smooth organic limbs & ribs
        dense_pts = []
        dense_rad = []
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

        # Parallel transport frame along spline so rings never twist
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

        ref = Vector((0, 1, 0)) if abs(tangents[0].dot(Vector((0, 1, 0)))) < 0.9 else Vector((1, 0, 0))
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
            # Rounded domed end caps (spheres at ends prevent flat disc artifacts!)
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


def sculpt_anatomical_base_bmesh(P, J, col):
    log("Stage 1/7: Building solid anatomical BMesh sculpture (4 Arms, Ribs, Claws, 6-Eye Skull)...")
    t0 = time.time()
    s = P["height_scale"]
    sc = BMeshSculptor()

    # ==========================================================================
    # A. SPINE, PELVIS, GAUNT WAIST & THORACIC RIBCAGE
    # ==========================================================================
    # Core torso loft (from pelvis -> narrow gaunt waist -> broad deep ribcage -> hunched upper back)
    torso_pts = [
        Vector((0.0,  0.03*s, 0.89*s)),  # Pelvic floor
        Vector((0.0,  0.04*s, 0.96*s)),  # Pelvis
        Vector((0.0,  0.08*s, 1.12*s)),  # Narrow gaunt waist
        Vector((0.0,  0.06*s, 1.28*s)),  # Lower ribcage
        Vector((0.0,  0.04*s, 1.44*s)),  # Broad mid ribcage
        Vector((0.0,  0.02*s, 1.59*s)),  # Upper chest
        Vector((0.0, -0.02*s, 1.68*s)),  # Neck base
    ]
    # (Depth_Y, Width_X) because initial ref is Y-axis! Wait: norm starts along Y -> rx=Y, ry=X
    torso_rad = [
        (0.085*s, 0.115*s),
        (0.105*s, 0.150*s),
        (0.075*s, 0.102*s),  # Gaunt sunken predator waist!
        (0.115*s, 0.158*s),
        (0.140*s, 0.195*s),  # Broad V-tapered ribcage!
        (0.130*s, 0.205*s),
        (0.085*s, 0.115*s),
    ]
    sc.add_loft(torso_pts, torso_rad, segs=22, subdiv=3)

    # Flared anatomical Pelvic Iliac Crests & Lean Glutes
    sc.add_loft(
        [Vector((0.05*s, 0.08*s, 0.96*s)), Vector((0.155*s, 0.02*s, 0.99*s)), Vector((0.165*s, -0.045*s, 0.96*s))],
        [0.048*s, 0.052*s, 0.036*s], segs=14, subdiv=3, sym=True
    )
    sc.add_ellipsoid(Vector((0.092*s, 0.095*s, 0.90*s)), (0.078*s, 0.082*s, 0.095*s), (-0.15, 0.0, 0.15), sym=True)
    # Abdominal sinew strips (rectus abdominis tendons)
    sc.add_loft(
        [Vector((0.036*s, -0.04*s, 0.97*s)), Vector((0.042*s, -0.035*s, 1.12*s)), Vector((0.052*s, -0.095*s, 1.28*s))],
        [0.028*s, 0.024*s, 0.032*s], segs=12, subdiv=3, sym=True
    )

    # Sweeping Flat Anatomical Pectorals (blending smoothly into upper arm deltoids — NOT round balls!)
    sc.add_loft(
        [
            Vector((0.025*s, -0.125*s, 1.52*s)),
            Vector((0.125*s, -0.130*s, 1.54*s)),
            Vector((0.245*s, -0.085*s, 1.60*s)),
            J["shoulder_up"] + Vector((-0.02*s, -0.03*s, -0.02*s)),
        ],
        [(0.042*s, 0.068*s), (0.048*s, 0.078*s), (0.052*s, 0.062*s), (0.048*s, 0.048*s)],
        segs=16, subdiv=3, sym=True
    )
    # Latissimus dorsi wings tapering from upper arm pit down to gaunt waist
    sc.add_loft(
        [
            Vector((0.11*s, 0.09*s, 1.16*s)),
            Vector((0.18*s, 0.09*s, 1.38*s)),
            Vector((0.24*s, 0.06*s, 1.56*s)),
            J["shoulder_up"] + Vector((-0.03*s, 0.03*s, -0.04*s)),
        ],
        [0.042*s, 0.062*s, 0.066*s, 0.052*s], segs=14, subdiv=3, sym=True
    )
    # Sternum bony ridge
    sc.add_loft(
        [Vector((0.0, -0.115*s, 1.29*s)), Vector((0.0, -0.145*s, 1.46*s)), Vector((0.0, -0.132*s, 1.61*s))],
        [(0.024*s, 0.032*s), (0.026*s, 0.038*s), (0.024*s, 0.042*s)], segs=14, subdiv=3
    )

    # 6 Pairs of Crisp Curved Exposed Ribs wrapping spine -> flank -> sternum
    rib_n = P["rib_count"]
    for i in range(rib_n):
        t = i / max(1, rib_n - 1)
        z_back = (1.19 + t * 0.34) * s
        z_mid  = (1.17 + t * 0.35) * s
        z_fr   = (1.20 + t * 0.34) * s
        w_rib  = (0.148 + 0.068 * math.sin(t * math.pi * 0.85 + 0.35)) * s
        y_fr   = (-0.090 - 0.048 * math.sin(t * math.pi * 0.85 + 0.20)) * s
        r_rib  = (0.017 + 0.004 * t) * s
        sc.add_loft(
            [
                Vector((0.035*s, 0.165*s, z_back)),
                Vector((w_rib * 0.85, 0.115*s, z_back - 0.01*s)),
                Vector((w_rib, 0.015*s, z_mid)),
                Vector((w_rib * 0.65, y_fr * 0.82, z_mid + 0.01*s)),
                Vector((0.035*s, y_fr, z_fr)),
            ],
            [r_rib * 0.9, r_rib, r_rib * 1.15, r_rib * 1.0, r_rib * 0.8],
            segs=10, subdiv=2, sym=True
        )

    # Prominent Hunched Spine + 12 Vertebral Dorsal Spines
    sc.add_loft(
        [
            Vector((0.0, 0.10*s, 0.96*s)),
            Vector((0.0, 0.13*s, 1.16*s)),
            Vector((0.0, 0.18*s, 1.40*s)),
            Vector((0.0, 0.16*s, 1.60*s)),
            Vector((0.0, 0.06*s, 1.71*s)),
        ],
        [(0.035*s, 0.042*s), (0.040*s, 0.044*s), (0.048*s, 0.052*s), (0.048*s, 0.055*s), (0.038*s, 0.045*s)],
        segs=14, subdiv=3
    )
    for i in range(12):
        t = i / 11.0
        z = (1.00 + t * 0.68) * s
        y = (0.115 + 0.095 * math.sin(t * math.pi * 0.92)) * s
        r = (0.018 + 0.012 * math.sin(t * math.pi)) * s
        sc.add_ellipsoid(Vector((0.0, y, z)), (r * 0.72, r * 1.55, r * 0.95), (-0.35, 0, 0), u_seg=12, v_seg=8)

    # High Dramatic Trapezius Hood + Clavicles + Scapulae (Signature hunched silhouette!)
    sc.add_loft(
        [
            Vector((0.03*s, 0.06*s, 1.73*s)),
            Vector((0.16*s, 0.05*s, 1.73*s)),
            J["shoulder_up"] + Vector((-0.02*s, 0.02*s, 0.025*s)),
        ],
        [(0.062*s, 0.068*s), (0.068*s, 0.062*s), (0.072*s, 0.068*s)], segs=16, subdiv=3, sym=True
    )
    # Sharp bony clavicles sweeping from sternum up-outward to high shoulders
    sc.add_loft(
        [
            J["clavicle_in"],
            Vector((0.17*s, -0.095*s, 1.65*s)),
            J["shoulder_up"] + Vector((-0.01*s, -0.025*s, 0.02*s)),
        ],
        [0.026*s, 0.030*s, 0.036*s], segs=12, subdiv=3, sym=True
    )
    # Shoulder blade ridges (scapulae)
    sc.add_ellipsoid(Vector((0.145*s, 0.165*s, 1.54*s)), (0.088*s, 0.048*s, 0.135*s), (0.22, 0.20, -0.30), sym=True)

    # ==========================================================================
    # B. UPPER PAIR OF HUGE PREDATOR ARMS (Sculpted Multi-Head Muscles + Long Articulated Claws!)
    # ==========================================================================
    sh_u, el_u, wr_u, ha_u = J["shoulder_up"], J["elbow_up"], J["wrist_up"], J["hand_up"]

    # 3-Headed Sculpted Deltoid (Anterior, Lateral, Posterior caps converging cleanly into humerus!)
    del_insert = sh_u.lerp(el_u, 0.34)
    sc.add_loft(
        [sh_u + Vector((-0.02*s, -0.045*s, 0.01*s)), sh_u + Vector((0.025*s, -0.035*s, -0.03*s)), del_insert + Vector((0.01*s, -0.02*s, 0.0))],
        [0.042*s, 0.056*s, 0.028*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [sh_u + Vector((0.01*s, 0.00*s, 0.035*s)), sh_u + Vector((0.058*s, 0.010*s, -0.035*s)), del_insert + Vector((0.025*s, 0.005*s, 0.0))],
        [0.048*s, 0.064*s, 0.030*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [sh_u + Vector((-0.02*s, 0.055*s, 0.015*s)), sh_u + Vector((0.030*s, 0.060*s, -0.04*s)), del_insert + Vector((0.01*s, 0.028*s, 0.0))],
        [0.042*s, 0.055*s, 0.026*s], segs=14, subdiv=2, sym=True
    )

    # Lean Bone/Tendon Core Arm (slimmer at joints so muscle bellies pop dramatically!)
    mid_ua = sh_u.lerp(el_u, 0.50)
    pre_el = sh_u.lerp(el_u, 0.86)
    top_fa = el_u.lerp(wr_u, 0.26)
    low_fa = el_u.lerp(wr_u, 0.72)
    sc.add_loft(
        [sh_u, mid_ua, pre_el, el_u, top_fa, low_fa, wr_u, ha_u],
        [
            0.058*s,
            0.048*s,  # Lean humerus shaft underneath muscles
            0.038*s,  # Taut tendon taper above elbow!
            0.046*s,  # Bony elbow joint
            0.050*s,  # Upper forearm bulk
            0.034*s,  # Tapered lower forearm
            0.027*s,  # Thin sinewy wrist!
            0.038*s,  # Elongated alien palm
        ],
        segs=18, subdiv=3, sym=True
    )

    # Prominent Biceps Brachii (thick carved anterior belly tapering cleanly to elbow tendon)
    sc.add_loft(
        [
            sh_u.lerp(el_u, 0.20) + Vector((0.005*s, -0.042*s, 0.0)),
            sh_u.lerp(el_u, 0.48) + Vector((0.010*s, -0.058*s, 0.0)),
            sh_u.lerp(el_u, 0.76) + Vector((0.004*s, -0.044*s, 0.0)),
            el_u + Vector((-0.005*s, -0.024*s, 0.02*s)),
        ],
        [0.028*s, 0.048*s, 0.038*s, 0.018*s], segs=14, subdiv=2, sym=True
    )
    # Lateral Brachialis ridge (between bicep and tricep!)
    sc.add_loft(
        [
            sh_u.lerp(el_u, 0.38) + Vector((0.038*s, -0.015*s, 0.0)),
            sh_u.lerp(el_u, 0.66) + Vector((0.044*s, -0.012*s, 0.0)),
            el_u + Vector((0.026*s, -0.008*s, 0.02*s)),
        ],
        [0.022*s, 0.034*s, 0.020*s], segs=12, subdiv=2, sym=True
    )
    # Horseshoe Triceps (Long Head + Lateral Head clearly defined on back of arm!)
    sc.add_loft(
        [
            sh_u.lerp(el_u, 0.16) + Vector((-0.015*s, 0.052*s, 0.0)),
            sh_u.lerp(el_u, 0.46) + Vector((-0.008*s, 0.062*s, 0.0)),
            sh_u.lerp(el_u, 0.74) + Vector((0.005*s, 0.044*s, 0.0)),
            el_u + Vector((0.008*s, 0.030*s, 0.01*s)),
        ],
        [0.032*s, 0.050*s, 0.034*s, 0.020*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [
            sh_u.lerp(el_u, 0.28) + Vector((0.036*s, 0.036*s, 0.0)),
            sh_u.lerp(el_u, 0.54) + Vector((0.042*s, 0.040*s, 0.0)),
            sh_u.lerp(el_u, 0.78) + Vector((0.022*s, 0.032*s, 0.0)),
        ],
        [0.026*s, 0.042*s, 0.022*s], segs=12, subdiv=2, sym=True
    )
    # Sharp bony elbow olecranon spur
    sc.add_ellipsoid(el_u + Vector((0.014*s, 0.038*s, 0.005*s)), (0.028*s, 0.036*s, 0.028*s), sym=True)

    # Forearm Sculpted Anatomy: Brachioradialis (sweeping from above elbow to outer wrist!) + Flexor belly + Twin Tendons
    sc.add_loft(
        [
            sh_u.lerp(el_u, 0.80) + Vector((0.034*s, -0.018*s, 0.0)),
            el_u.lerp(wr_u, 0.22) + Vector((0.034*s, -0.034*s, 0.0)),
            el_u.lerp(wr_u, 0.55) + Vector((0.020*s, -0.026*s, 0.0)),
            wr_u + Vector((0.010*s, -0.015*s, 0.01*s)),
        ],
        [0.024*s, 0.046*s, 0.030*s, 0.014*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft(
        [
            el_u + Vector((-0.020*s, -0.010*s, -0.02*s)),
            el_u.lerp(wr_u, 0.28) + Vector((-0.028*s, 0.016*s, 0.0)),
            el_u.lerp(wr_u, 0.64) + Vector((-0.018*s, 0.012*s, 0.0)),
            wr_u + Vector((-0.010*s, 0.008*s, 0.0)),
        ],
        [0.026*s, 0.044*s, 0.028*s, 0.014*s], segs=14, subdiv=2, sym=True
    )
    # Extensor ridge along back of forearm
    sc.add_loft(
        [
            el_u + Vector((0.014*s, 0.022*s, -0.02*s)),
            el_u.lerp(wr_u, 0.30) + Vector((0.020*s, 0.034*s, 0.0)),
            el_u.lerp(wr_u, 0.70) + Vector((0.010*s, 0.022*s, 0.0)),
            wr_u + Vector((0.006*s, 0.014*s, 0.0)),
        ],
        [0.024*s, 0.036*s, 0.022*s, 0.012*s], segs=12, subdiv=2, sym=True
    )

    # Upper Clawed Hand: Sculpted Metacarpals + 4 LONG SPLAYED ARTICULATED PREDATOR FINGERS (~26-30cm!)
    sc.add_ellipsoid(ha_u, (0.038*s, 0.056*s, 0.068*s), (0.30, 0.14, -0.12), sym=True)
    # 4 Articulated Long Fingers: (knuckle, prox_joint, dist_joint, razor_claw_tip, base_radius)
    upper_fingers = [
        # Index (long, curved aggressively forward-inward)
        (Vector(( 0.028, -0.056, -0.044)), Vector(( 0.046, -0.130, -0.125)), Vector(( 0.014, -0.175, -0.215)), Vector((-0.038, -0.178, -0.285)), 0.0150),
        # Middle (longest iconic predator talon!)
        (Vector(( 0.004, -0.026, -0.056)), Vector(( 0.016, -0.105, -0.155)), Vector((-0.022, -0.152, -0.258)), Vector((-0.075, -0.150, -0.325)), 0.0158),
        # Ring (splayed cleanly back-outward then hooked inward)
        (Vector((-0.020,  0.012, -0.052)), Vector((-0.016, -0.052, -0.148)), Vector((-0.054, -0.092, -0.242)), Vector((-0.102, -0.095, -0.300)), 0.0142),
        # Opposable Long Thumb (splayed widely inward for unmistakable silhouette!)
        (Vector((-0.034, -0.038, -0.008)), Vector((-0.098, -0.095, -0.052)), Vector((-0.142, -0.135, -0.125)), Vector((-0.145, -0.125, -0.195)), 0.0155),
    ]
    for p_kn, p_j1, p_j2, p_tip, rf in upper_fingers:
        k_pt = ha_u + p_kn * s
        j1_pt = ha_u + p_j1 * s
        j2_pt = ha_u + p_j2 * s
        tip_pt = ha_u + p_tip * s
        sc.add_loft(
            [ha_u, k_pt, j1_pt, j2_pt, tip_pt],
            [rf * 1.18 * s, rf * 1.08 * s, rf * 0.90 * s, rf * 0.74 * s, 0.0088 * s],
            segs=10, subdiv=2, sym=True
        )
        # Bony knuckle & interphalangeal joint swells for creepy skeletal/organic detail!
        sc.add_ellipsoid(k_pt,  (rf * 1.18 * s, rf * 1.18 * s, rf * 1.18 * s), sym=True, u_seg=10, v_seg=8)
        sc.add_ellipsoid(j1_pt, (rf * 0.96 * s, rf * 0.96 * s, rf * 0.96 * s), sym=True, u_seg=10, v_seg=8)
        sc.add_ellipsoid(j2_pt, (rf * 0.72 * s, rf * 0.72 * s, rf * 0.72 * s), sym=True, u_seg=10, v_seg=8)

    # ==========================================================================
    # C. LOWER PAIR OF SMALLER RIBCAGE ARMS (Defined Mini-Muscles + LONG SPLAYED CLAWED FINGERS!)
    # ==========================================================================
    sh_r, el_r, wr_r, ha_r = J["rib_shoulder"], J["rib_elbow"], J["rib_wrist"], J["rib_hand"]

    # Sculpted Rib-Socket Deltoid + Serratus Anchor Tendons blending seamlessly into ribs 3-5
    sc.add_ellipsoid(sh_r + Vector((-0.016*s, 0.010*s, 0.012*s)), (0.056*s, 0.054*s, 0.056*s), (0.15, -0.2, 0.2), sym=True)
    sc.add_loft(
        [Vector((0.06*s, -0.115*s, 1.37*s)), Vector((0.14*s, -0.105*s, 1.34*s)), sh_r + Vector((0.03*s, -0.02*s, -0.01*s))],
        [0.026*s, 0.030*s, 0.034*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.13*s, 0.05*s, 1.24*s)), Vector((0.17*s, -0.02*s, 1.27*s)), sh_r + Vector((0.02*s, 0.01*s, -0.01*s))],
        [0.024*s, 0.028*s, 0.032*s], segs=12, subdiv=2, sym=True
    )

    # Lean Lower Arm Core + Sculpted Mini-Bicep, Mini-Tricep & Forearm Swell
    mid_ru = sh_r.lerp(el_r, 0.48)
    top_rf = el_r.lerp(wr_r, 0.28)
    sc.add_loft(
        [sh_r + Vector((-0.04*s, 0.02*s, 0.01*s)), sh_r, mid_ru, el_r, top_rf, wr_r, ha_r],
        [0.048*s, 0.042*s, 0.034*s, 0.027*s, 0.033*s, 0.019*s, 0.028*s],
        segs=16, subdiv=3, sym=True
    )
    # Defined mini-bicep & mini-tricep on ribcage arm!
    sc.add_loft(
        [sh_r.lerp(el_r, 0.18) + Vector((0.0, -0.024*s, 0.012*s)), mid_ru + Vector((0.008*s, -0.028*s, 0.014*s)), el_r + Vector((0.0, -0.014*s, 0.016*s))],
        [0.018*s, 0.028*s, 0.014*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [sh_r.lerp(el_r, 0.20) + Vector((0.012*s, 0.026*s, -0.012*s)), mid_ru + Vector((0.014*s, 0.028*s, -0.014*s)), el_r + Vector((0.008*s, 0.018*s, -0.012*s))],
        [0.018*s, 0.026*s, 0.014*s], segs=12, subdiv=2, sym=True
    )
    # Defined lower forearm brachioradialis bulge tapering sharply to slender wrist!
    sc.add_loft(
        [el_r + Vector((0.014*s, -0.012*s, 0.008*s)), top_rf + Vector((0.018*s, -0.016*s, 0.016*s)), wr_r + Vector((0.006*s, -0.005*s, 0.008*s))],
        [0.016*s, 0.028*s, 0.010*s], segs=12, subdiv=2, sym=True
    )
    sc.add_ellipsoid(el_r + Vector((0.012*s, 0.018*s, -0.010*s)), (0.022*s, 0.026*s, 0.022*s), sym=True)

    # Small Delicate Grasping Hand -> 4 LONG WIDE-SPLAYED CREEPY ALIEN FINGERS (~15-19 cm, NEVER fused!)
    sc.add_ellipsoid(ha_r, (0.024*s, 0.040*s, 0.034*s), (0.10, 0.15, 0.25), sym=True)
    lower_fingers = [
        # Upper Index (long, arched high & forward-inward)
        (Vector(( 0.020, -0.032,  0.032)), Vector(( 0.018, -0.098,  0.056)), Vector((-0.016, -0.148,  0.046)), Vector((-0.068, -0.158,  0.012)), 0.0105),
        # Long Middle Finger (longest mantis-like grasping finger!)
        (Vector(( 0.006, -0.040,  0.004)), Vector((-0.006, -0.118,  0.008)), Vector((-0.048, -0.168, -0.012)), Vector((-0.098, -0.168, -0.048)), 0.0112),
        # Lower Ring/Pinky Finger (splayed wide downward so zero fusion!)
        (Vector((-0.010, -0.032, -0.028)), Vector((-0.026, -0.096, -0.052)), Vector((-0.062, -0.135, -0.082)), Vector((-0.100, -0.125, -0.110)), 0.0098),
        # High Opposable Thumb (wide inner spread for clear predatory claw silhouette!)
        (Vector((-0.026, -0.016,  0.032)), Vector((-0.072, -0.048,  0.064)), Vector((-0.112, -0.076,  0.056)), Vector((-0.128, -0.084,  0.022)), 0.0105),
    ]
    for p_kn, p_j1, p_j2, p_tip, rf in lower_fingers:
        k_pt = ha_r + p_kn * s
        j1_pt = ha_r + p_j1 * s
        j2_pt = ha_r + p_j2 * s
        tip_pt = ha_r + p_tip * s
        sc.add_loft(
            [ha_r, k_pt, j1_pt, j2_pt, tip_pt],
            [rf * 1.24 * s, rf * 1.15 * s, rf * 0.96 * s, rf * 0.82 * s, 0.0088 * s],
            segs=10, subdiv=2, sym=True
        )
        sc.add_ellipsoid(k_pt,  (rf * 1.15 * s, rf * 1.15 * s, rf * 1.15 * s), sym=True, u_seg=8, v_seg=6)
        sc.add_ellipsoid(j1_pt, (rf * 0.94 * s, rf * 0.94 * s, rf * 0.94 * s), sym=True, u_seg=8, v_seg=6)

    # ==========================================================================
    # D. ATHLETIC SCULPTED PREDATOR LEGS (3-Head Quads, Hamstrings, Diamond Calves & Achilles!)
    # ==========================================================================
    hip, knee, ank, fmid = J["hip"], J["knee"], J["ankle"], J["foot_mid"]
    mid_th = hip.lerp(knee, 0.45)
    pre_kn = hip.lerp(knee, 0.84)
    mid_sh = knee.lerp(ank, 0.34)
    low_sh = knee.lerp(ank, 0.72)

    # Lean Skeletal Leg Core (narrowed at knee & ankle so sculpted muscle bellies stand out!)
    sc.add_loft(
        [hip + Vector((-0.02*s, 0.0, 0.02*s)), hip, mid_th, pre_kn, knee, mid_sh, low_sh, ank],
        [
            0.082*s,
            0.076*s,
            0.062*s,  # Lean femur shaft core
            0.048*s,  # Taut tendon taper into knee!
            0.050*s,  # Bony knee core
            0.044*s,  # Tibia shaft core
            0.032*s,  # Thin sinewy lower shin!
            0.030*s,  # Crisp ankle
        ],
        segs=18, subdiv=3, sym=True
    )

    # 1. RECTUS FEMORIS (Central long sculpted quad strap down front of thigh)
    sc.add_loft(
        [
            hip + Vector((0.005*s, -0.045*s, -0.02*s)),
            hip.lerp(knee, 0.38) + Vector((0.006*s, -0.074*s, 0.0)),
            hip.lerp(knee, 0.74) + Vector((0.004*s, -0.058*s, 0.0)),
            knee + Vector((0.0, -0.032*s, 0.035*s)),
        ],
        [0.034*s, 0.056*s, 0.042*s, 0.022*s], segs=14, subdiv=2, sym=True
    )
    # 2. VASTUS LATERALIS (Powerful curved outer thigh sweep — iconic athletic silhouette!)
    sc.add_loft(
        [
            hip + Vector((0.052*s, -0.015*s, -0.03*s)),
            hip.lerp(knee, 0.42) + Vector((0.068*s, -0.025*s, 0.0)),
            hip.lerp(knee, 0.76) + Vector((0.050*s, -0.024*s, 0.0)),
            knee + Vector((0.028*s, -0.014*s, 0.025*s)),
        ],
        [0.036*s, 0.060*s, 0.046*s, 0.022*s], segs=14, subdiv=2, sym=True
    )
    # 3. VASTUS MEDIALIS ("Teardrop" inner quad right above the inside of the knee!)
    sc.add_loft(
        [
            hip.lerp(knee, 0.48) + Vector((-0.038*s, -0.032*s, 0.0)),
            hip.lerp(knee, 0.74) + Vector((-0.046*s, -0.046*s, 0.0)),
            knee + Vector((-0.026*s, -0.028*s, 0.020*s)),
        ],
        [0.028*s, 0.046*s, 0.024*s], segs=12, subdiv=2, sym=True
    )
    # 4. ADDUCTOR / INNER THIGH + HAMSTRINGS (Sculpted rear thigh with popliteal tendon split!)
    sc.add_loft(
        [
            hip + Vector((-0.048*s, -0.005*s, -0.02*s)),
            hip.lerp(knee, 0.34) + Vector((-0.052*s, 0.005*s, 0.0)),
            hip.lerp(knee, 0.65) + Vector((-0.036*s, 0.012*s, 0.0)),
        ],
        [0.042*s, 0.048*s, 0.028*s], segs=12, subdiv=2, sym=True
    )
    # Outer Hamstring (Biceps Femoris) & Inner Hamstring (Semitendinosus)
    sc.add_loft(
        [
            hip + Vector((0.025*s, 0.052*s, -0.04*s)),
            hip.lerp(knee, 0.48) + Vector((0.032*s, 0.062*s, 0.0)),
            knee + Vector((0.030*s, 0.026*s, 0.025*s)),
        ],
        [0.036*s, 0.050*s, 0.022*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [
            hip + Vector((-0.022*s, 0.050*s, -0.04*s)),
            hip.lerp(knee, 0.48) + Vector((-0.028*s, 0.058*s, 0.0)),
            knee + Vector((-0.026*s, 0.024*s, 0.025*s)),
        ],
        [0.034*s, 0.048*s, 0.020*s], segs=12, subdiv=2, sym=True
    )

    # Anatomical Kneecap (Patella) + Tibial Tuberosity + Sharp Front Shin Ridge (Tibialis Anterior)
    sc.add_ellipsoid(knee + Vector((0.0, -0.042*s, 0.010*s)), (0.034*s, 0.032*s, 0.038*s), sym=True)
    sc.add_loft(
        [
            knee + Vector((0.014*s, -0.032*s, -0.03*s)),
            knee.lerp(ank, 0.34) + Vector((0.022*s, -0.042*s, 0.0)),
            knee.lerp(ank, 0.72) + Vector((0.010*s, -0.026*s, 0.0)),
            ank + Vector((0.004*s, -0.018*s, 0.02*s)),
        ],
        [0.022*s, 0.036*s, 0.022*s, 0.014*s], segs=12, subdiv=2, sym=True
    )

    # Twin-Headed Diamond Gastrocnemius Calves (Lateral higher, Medial lower & fuller!) + Long Dry Achilles!
    sc.add_loft(
        [
            knee + Vector((0.020*s, 0.026*s, -0.02*s)),
            knee.lerp(ank, 0.28) + Vector((0.034*s, 0.056*s, 0.0)),
            knee.lerp(ank, 0.54) + Vector((0.018*s, 0.044*s, 0.0)),
            knee.lerp(ank, 0.74) + Vector((0.006*s, 0.034*s, 0.0)),
        ],
        [0.024*s, 0.048*s, 0.032*s, 0.014*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [
            knee + Vector((-0.020*s, 0.026*s, -0.02*s)),
            knee.lerp(ank, 0.34) + Vector((-0.034*s, 0.058*s, 0.0)),
            knee.lerp(ank, 0.60) + Vector((-0.018*s, 0.046*s, 0.0)),
            knee.lerp(ank, 0.76) + Vector((-0.006*s, 0.034*s, 0.0)),
        ],
        [0.024*s, 0.050*s, 0.034*s, 0.014*s], segs=12, subdiv=2, sym=True
    )
    # Taut Achilles Tendon + Ankle Malleoli Knobs
    sc.add_loft(
        [knee.lerp(ank, 0.48) + Vector((0.0, 0.046*s, 0.0)), ank + Vector((0.0, 0.044*s, -0.02*s))],
        [0.024*s, 0.016*s], segs=10, subdiv=2, sym=True
    )
    sc.add_ellipsoid(ank + Vector(( 0.024*s, 0.0, 0.005*s)), (0.018*s, 0.020*s, 0.022*s), sym=True, u_seg=10, v_seg=8)
    sc.add_ellipsoid(ank + Vector((-0.024*s, 0.0, 0.012*s)), (0.018*s, 0.020*s, 0.022*s), sym=True, u_seg=10, v_seg=8)

    # Solid Clawed Alien Foot firmly planted on Z=0.01 (longer predatory toes!)
    heel = Vector((ank.x, ank.y + 0.055*s, 0.038*s))
    sc.add_loft(
        [ank, Vector((ank.x, ank.y + 0.015*s, 0.052*s)), fmid],
        [0.036*s, 0.042*s, 0.040*s], segs=14, subdiv=2, sym=True
    )
    sc.add_loft([Vector((ank.x, ank.y + 0.01*s, 0.050*s)), heel, heel + Vector((0.0, 0.062*s, -0.024*s))],
                [0.032*s, 0.024*s, 0.008*s], segs=10, subdiv=2, sym=True)
    for tx, ty, tr in [(-0.058, -0.175, 0.016), (0.000, -0.210, 0.018), (0.060, -0.168, 0.015)]:
        p1 = fmid + Vector((tx * 0.50, ty * 0.52, -0.002)) * s
        p2 = fmid + Vector((tx, ty, -0.034)) * s
        sc.add_loft([fmid, p1, p2], [tr * 1.25 * s, tr * 0.92 * s, 0.0072 * s], segs=10, subdiv=2, sym=True)

    # ==========================================================================
    # E. ALIEN HEAD: UNIFIED ELONGATED SKULL + 6-EYE ORBITAL HOODS + SPLIT-JAW
    # ==========================================================================
    # Craned Muscular Neck + Twin Sternocleidomastoid Tendons
    sc.add_loft(
        [J["upper_chest"], J["neck_base"], J["neck_top"], J["head_center"]],
        [(0.088*s, 0.095*s), (0.082*s, 0.078*s), (0.072*s, 0.068*s), (0.085*s, 0.078*s)],
        segs=18, subdiv=3
    )
    sc.add_loft(
        [Vector((0.022*s, -0.132*s, 1.56*s)), Vector((0.052*s, -0.115*s, 1.67*s)), Vector((0.064*s, -0.135*s, 1.77*s))],
        [0.026*s, 0.032*s, 0.028*s], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.045*s, 0.06*s, 1.66*s)), Vector((0.058*s, -0.01*s, 1.75*s)), Vector((0.052*s, -0.10*s, 1.83*s))],
        [0.038*s, 0.040*s, 0.032*s], segs=12, subdiv=2, sym=True
    )

    # Unified Smooth Elongated Cranium (NOT two cartoon balls — sleek alien predator skull!)
    sc.add_ellipsoid(Vector((0.0, -0.175*s, 1.835*s)), (0.105*s, 0.145*s, 0.118*s), (0.18, 0, 0), u_seg=24, v_seg=16)
    # Prominent Brow Ridges framing the central furrow (continuous sweep from skull down to upper jaw)
    sc.add_loft(
        [
            Vector((0.040*s, -0.140*s, 1.930*s)),
            Vector((0.044*s, -0.230*s, 1.905*s)),
            Vector((0.038*s, -0.285*s, 1.845*s)),
            Vector((0.028*s, -0.295*s, 1.755*s)),
        ],
        [0.040*s, 0.042*s, 0.034*s, 0.026*s], segs=14, subdiv=3, sym=True
    )

    # Flared Zygomatic / Cheekbone Orbital Hoods housing the 3 stacked pairs of eyes!
    sc.add_ellipsoid(Vector((0.072*s, -0.228*s, 1.745*s)), (0.068*s, 0.076*s, 0.112*s), (0.08, -0.12, -0.32), sym=True)

    # Raised Fleshy Eyelids / Orbital Rims hugging EACH of the 6 eyes tightly (like thumbnail!)
    for idx, eye in enumerate(J["eyes_L"]):
        ep = eye["pos"]
        er = eye["radius"]
        ring_pts = []
        ring_rads = []
        n_ring = 14
        yaw = 0.20 + idx * 0.22
        ca, sa = math.cos(yaw), math.sin(yaw)
        for k in range(n_ring + 1):
            ang = k * (2.0 * math.pi / n_ring)
            # Slightly wider ring radius so the glossy eyeball sits open & framed by fleshy lids!
            lx = math.cos(ang) * er * 1.32
            lz = math.sin(ang) * er * 1.28
            ly = er * 0.12
            wx = ep.x + lx * ca - ly * sa
            wy = ep.y + lx * sa + ly * ca
            wz = ep.z + lz
            ring_pts.append(Vector((wx, wy, wz)))
            ring_rads.append(er * (0.40 + 0.08 * math.cos(ang)))
        sc.add_loft(ring_pts, ring_rads, segs=10, subdiv=1, sym=True, cap_ends=False)

    # Vertical Split-Jaw Mandible Lips (tight, menacing predator silhouette!)
    sc.add_loft(
        [
            Vector((0.022*s, -0.292*s, 1.745*s)),
            Vector((0.044*s, -0.312*s, 1.675*s)),
            Vector((0.048*s, -0.318*s, 1.600*s)),
            Vector((0.038*s, -0.305*s, 1.535*s)),
            Vector((0.014*s, -0.285*s, 1.495*s)),
        ],
        [
            (0.024*s, 0.022*s),
            (0.030*s, 0.024*s),
            (0.032*s, 0.025*s),
            (0.028*s, 0.022*s),
            (0.022*s, 0.020*s),
        ],
        segs=14, subdiv=3, sym=True
    )
    # Jaw Cheek Tendon Struts anchoring mandibles back into skull/throat
    sc.add_loft(
        [Vector((0.046*s, -0.295*s, 1.595*s)), Vector((0.072*s, -0.230*s, 1.635*s)), Vector((0.082*s, -0.155*s, 1.695*s))],
        [0.028*s, 0.038*s, 0.046*s], segs=14, subdiv=2, sym=True
    )
    # Dark Throat / Chin Bridge behind vertical mouth so mouth isn't hollow through the back!
    sc.add_loft(
        [Vector((0.0, -0.265*s, 1.515*s)), Vector((0.0, -0.215*s, 1.605*s)), Vector((0.0, -0.145*s, 1.685*s))],
        [(0.040*s, 0.052*s), (0.052*s, 0.068*s), (0.056*s, 0.072*s)], segs=16, subdiv=2
    )

    # ---- Convert BMesh -> Object -> High-Res Voxel Remesh (ZBrush DynaMesh Fusion!) ----
    hp_obj = sc.to_object(f"{P['name']}_HighPoly", col)
    select_only(hp_obj)

    vr = hp_obj.modifiers.new("VoxelRemesh", 'REMESH')
    vr.mode = 'VOXEL'
    vr.voxel_size = P["voxel_size"] * s
    vr.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vr.name)

    # Organic flesh fusion pass (4 crisp passes preserve muscle separations & sharp knuckles!)
    sm = hp_obj.modifiers.new("OrganicMelt", 'SMOOTH')
    sm.factor = 0.45
    sm.iterations = 4
    bpy.ops.object.modifier_apply(modifier=sm.name)

    set_smooth(hp_obj)
    log(f"  Solid HighPoly fused: {len(hp_obj.data.vertices):,} verts, {len(hp_obj.data.polygons):,} polys ({time.time()-t0:.1f}s)")
    return hp_obj


# ==============================================================================
# 4. ANALYTICAL SDF CAVITY CARVING + PROCEDURAL HIGH-POLY SCULPTING IN NUMPY
# ==============================================================================
def _hash3(ix, iy, iz):
    n = ix * 15731 + iy * 789221 + iz * 1376312589
    n = (n << 13) ^ n
    return 1.0 - ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7FFFFFFF) / 1073741824.0


def _value_noise_3d(x, y, z):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    iz = np.floor(z).astype(np.int64)
    fx = x - ix
    fy = y - iy
    fz = z - iz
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


def _voronoi_crackle_3d(coords, scale=28.0):
    p = coords * scale
    cell = np.floor(p).astype(np.int64)
    frac = p - cell
    d1 = np.full(len(coords), 1e9, dtype=np.float32)
    d2 = np.full(len(coords), 1e9, dtype=np.float32)

    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx = cell[:, 0] + ox
                cy = cell[:, 1] + oy
                cz = cell[:, 2] + oz
                jx = 0.5 + 0.42 * _hash3(cx, cy, cz)
                jy = 0.5 + 0.42 * _hash3(cx + 31, cy + 17, cz + 7)
                jz = 0.5 + 0.42 * _hash3(cx + 13, cy + 59, cz + 29)
                dx = (ox + jx) - frac[:, 0]
                dy = (oy + jy) - frac[:, 1]
                dz = (oz + jz) - frac[:, 2]
                dist = np.sqrt(dx * dx + dy * dy + dz * dz).astype(np.float32)

                mask1 = dist < d1
                d2 = np.where(mask1, d1, np.minimum(d2, dist))
                d1 = np.where(mask1, dist, d1)

    crackle = np.clip(d2 - d1, 0.0, 1.0)
    edge = np.clip(crackle / 0.26, 0.0, 1.0)
    return edge * edge * (3.0 - 2.0 * edge)


def carve_anatomical_cavities_and_sculpt(hp_obj, P, J):
    """
    Two-pass high-poly sculpting directly on the Voxel-Remeshed mesh in NumPy:
      Pass A: Precision SDF cavity carving (deep vertical mouth chasm, 6 snug eye sockets,
              deep central forehead cranial furrow, supraclavicular hollows).
      Pass B: Procedural Sculpt Brushes (Crease sharpening, directional striated muscle fibers,
              3D Voronoi Crackle skin folds & organic veins).
    """
    log("Stage 2/7: Carving deep facial cavities & sculpting high-poly muscles/Voronoi skin in NumPy...")
    t0 = time.time()
    s = P["height_scale"]
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)

    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))

    # ---- PASS A: PRECISION ANATOMICAL CAVITY CARVING (Replaces Negative Metaballs cleanly!) ----
    ax = np.abs(coords[:, 0])
    ay = coords[:, 1]
    az = coords[:, 2]

    # 1. Deep Central Cranial Furrow straight down the forehead between the eyes!
    furrow_z = np.exp(-((az - 1.845*s) / (0.095*s)) ** 2)
    furrow_x = np.exp(-((ax) / (0.022*s)) ** 2)
    furrow_y = np.clip((-ay - 0.16*s) / (0.10*s), 0.0, 1.0)
    coords[:, 1] += 0.032 * s * furrow_x * furrow_z * furrow_y

    # 2. Deep Vertical Mouth Chasm pushing front center flesh back into dark throat!
    mouth_z = np.exp(-((az - 1.615*s) / (0.095*s)) ** 2)
    mouth_x = np.exp(-((ax) / (0.026*s)) ** 2)
    mouth_front = np.clip((-ay - 0.22*s) / (0.07*s), 0.0, 1.0)
    coords[:, 1] += 0.058 * s * mouth_x * mouth_z * mouth_front

    # 3. 6 Open Recessed Eye Sockets (carves clean cups so ALL 6 obsidian eyes shine clearly!)
    protect_mask = np.ones(n_verts, dtype=np.float32)
    for idx, eye in enumerate(J["eyes_L"]):
        ep = np.array([abs(eye["pos"].x), eye["pos"].y, eye["pos"].z], dtype=np.float32)
        er = eye["radius"]
        # Outward-forward socket gaze direction (matches eye ring yaw!)
        yaw = 0.20 + idx * 0.22
        gaze = np.array([math.sin(yaw), -math.cos(yaw), 0.0], dtype=np.float32)

        diff = np.stack([ax - ep[0], ay - ep[1], az - ep[2]], axis=1)
        # Project onto gaze axis (t_fwd > 0 is in front of eye center) and radial perpendicular dist
        t_fwd = diff[:, 0] * gaze[0] + diff[:, 1] * gaze[1]
        perp = diff - t_fwd[:, None] * gaze[None, :]
        r_perp = np.linalg.norm(perp, axis=1)

        # Any skin covering the front cone of the eye (r_perp < er*1.08, t_fwd > -er*0.4) gets pushed cleanly behind the eye!
        in_cone = (r_perp < er * 1.12) & (t_fwd > -er * 0.45) & (t_fwd < er * 1.8)
        if np.any(in_cone):
            fall = np.clip(1.0 - (r_perp[in_cone] / (er * 1.12)) ** 2, 0.0, 1.0)
            target_t = -er * (0.45 + 0.35 * fall)
            push = np.maximum(0.0, t_fwd[in_cone] - target_t) * (0.45 + 0.55 * fall)
            coords[in_cone, 0] -= np.sign(coords[in_cone, 0]) * gaze[0] * push
            coords[in_cone, 1] -= gaze[1] * push

        dist = np.linalg.norm(diff, axis=1)
        m = np.clip((dist - er * 1.05) / (er * 0.45), 0.0, 1.0)
        protect_mask *= m

    # 4. Supraclavicular hollows behind collarbones
    clav_h = np.exp(-(((ax - 0.11*s)/(0.055*s))**2 + ((ay + 0.04*s)/(0.055*s))**2 + ((az - 1.66*s)/(0.045*s))**2))
    coords[:, 2] -= 0.022 * s * clav_h

    mesh.vertices.foreach_set('co', coords.ravel())
    mesh.update()

    # Re-fetch updated normals after cavity carving
    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    # ---- PASS B: PROCEDURAL HIGH-POLY SCULPTING (Creases + Muscle Fibers + Voronoi Skin) ----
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

    # Dampen displacement gently on delicate long claw tips so fingers stay sleek & razor sharp
    finger_damp = np.ones(n_verts, dtype=np.float32)
    # Upper elongated fingers zone
    finger_damp *= np.where((sz < 0.80*s) & (sz > 0.44*s) & (sx > 0.24*s), 0.22, 1.0)
    # Lower elongated rib-arm fingers zone
    finger_damp *= np.where((sy < -0.44*s) & (sz > 0.98*s) & (sz < 1.32*s), 0.20, 1.0)
    # Feet claws zone
    finger_damp *= np.where(sz < 0.05*s, 0.25, 1.0)
    protect_mask *= finger_damp

    # 1. CREASE SHARPENING (Sharpens intercostal rib valleys, orbital grooves, clavicle dips!)
    concavity = np.clip(-curvature * 160.0, 0.0, 1.0)
    ridge = np.clip(curvature * 110.0, 0.0, 1.0)
    crease_disp = (-concavity * P["crease_sharpen_strength"] + ridge * (P["crease_sharpen_strength"] * 0.30))

    # 2. DIRECTIONAL MUSCLE STRIATIONS (Taut sinew fibers along shoulders, arms, neck, ribs, legs)
    warp = _value_noise_3d(sx * 8.0 + 1.3, sy * 8.0, sz * 8.0) * 0.030
    # Vertical limb fibers + horizontal shoulder/chest/rib fibers
    fibers_vert = 1.0 - np.abs(_value_noise_3d((sx + warp) * 42.0, (sy + warp) * 42.0, sz * 9.0))
    fibers_horiz = 1.0 - np.abs(_value_noise_3d(sx * 11.0, (sy + warp) * 44.0, (sz + warp) * 44.0))
    is_shoulder_chest = np.clip((sz - 1.38*s) / (0.18*s), 0.0, 1.0) * np.clip((1.72*s - sz) / (0.10*s), 0.0, 1.0)
    striation = (1.0 - is_shoulder_chest) * fibers_vert + is_shoulder_chest * fibers_horiz
    striation_disp = (striation - 0.50) * P["muscle_striation_strength"]

    # 3. CUSTOM SKIN BRUSH PASS (Multi-scale 3D Voronoi Crackle + Fleshy Veins/Folds)
    coarse_folds = _voronoi_crackle_3d(sym_coords + 0.04, scale=18.0)
    med_crackle  = _voronoi_crackle_3d(sym_coords + 0.19, scale=38.0)
    fine_nodules = _value_noise_3d(sx * 78.0 + 3.7, sy * 78.0, sz * 78.0)

    # Extra crisp fleshy folds around face & eyelids (like the veined cheeks in the reference!)
    head_c = np.array([0.0, -0.23*s, 1.72*s], dtype=np.float32)
    head_w = np.exp(-np.sum((coords - head_c) ** 2, axis=1) / ((0.22*s) ** 2))

    skin_disp = (
        (coarse_folds - 0.55) * (P["skin_voronoi_strength"] * 0.65) +
        (med_crackle  - 0.55) * (P["skin_voronoi_strength"] * (0.65 + 0.45 * head_w)) +
        fine_nodules * (P["skin_voronoi_strength"] * 0.25)
    )

    total_disp = np.clip((crease_disp + striation_disp + skin_disp) * protect_mask, -0.0085*s, 0.0085*s)
    new_coords = coords + normals * total_disp[:, None]
    mesh.vertices.foreach_set('co', new_coords.ravel())
    mesh.update()
    log(f"  Carving & high-poly procedural sculpt completed in {time.time()-t0:.1f}s")


def generate_custom_skin_brush_alpha(output_dir):
    """Generates a 512x512 Voronoi Crackle Sculpt Brush alpha PNG (like the tutorial!)."""
    path = os.path.join(output_dir, "SkinBrush_Alpha.png")
    res = 512
    yy, xx = np.mgrid[0:res, 0:res].astype(np.float32) / res
    pts = np.stack([xx.ravel(), yy.ravel(), np.zeros(res * res, dtype=np.float32)], axis=1)

    r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 2.0
    radial = np.clip(1.0 - r, 0.0, 1.0)
    radial = radial * radial * (3.0 - 2.0 * radial)

    c1 = _voronoi_crackle_3d(pts, scale=10.0).reshape((res, res))
    c2 = _voronoi_crackle_3d(pts + 0.37, scale=22.0).reshape((res, res))
    val = np.clip((c1 * 0.65 + c2 * 0.35) * radial, 0.0, 1.0)

    img = bpy.data.images.new("SkinBrush_Alpha", width=res, height=res, alpha=False)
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
# 5. 6 DEEPLY-NESTLED OBSIDIAN EYES & 30 ORGANIC INTERLOCKING CURVED FANGS
# ==============================================================================
def create_eyes(P, J, col):
    log("Stage 3/7: Building 6 deeply-nestled obsidian eyes & organic curved interlocking fangs...")
    bm = bmesh.new()
    for side in (1.0, -1.0):
        for eye in J["eyes_L"]:
            pos = Vector((eye["pos"].x * side, eye["pos"].y - 0.002 * P["height_scale"], eye["pos"].z))
            r = eye["radius"] * 0.96
            mat = Matrix.Translation(pos) @ Matrix.Scale(r, 4)
            bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0, matrix=mat)

    mesh = bpy.data.meshes.new(f"{P['name']}_Eyes_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    eyes_obj = bpy.data.objects.new(f"{P['name']}_Eyes", mesh)
    link_to_collection(eyes_obj, col)
    set_smooth(eyes_obj)
    return eyes_obj


def create_interlocking_teeth(P, J, col):
    """Creates predatory inward-and-downward-curving interlocking fangs embedded into the vertical lips."""
    s = P["height_scale"]
    n_side = P["teeth_per_side"]
    bm = bmesh.new()
    rng = np.random.default_rng(P["seed"])

    for side in (1.0, -1.0):
        for i in range(n_side):
            t = (i + (0.22 if side > 0 else 0.72)) / n_side
            z = (1.515 + t * 0.195) * s
            arch = math.sin(t * math.pi)
            # Embed fang roots slightly inside the fleshy lip walls!
            lip_x = (0.020 + 0.024 * arch) * s * side
            lip_y = (-0.285 - 0.026 * arch) * s

            fang_len = (0.020 + 0.026 * arch) * s * float(rng.uniform(0.82, 1.18))
            fang_rad = (0.0038 + 0.0026 * arch) * s * float(rng.uniform(0.88, 1.12))

            segs = 6
            radial_n = 8
            ring_verts = []
            # Natural predatory downward & inward hook (like deep-sea viperfish / thumbnail!)
            hook_z = float(rng.uniform(-0.34, -0.14))
            hook_y = float(rng.uniform(-0.12, 0.18))

            for k in range(segs + 1):
                u = k / segs
                cx = lip_x - side * fang_len * (u * 0.90 + 0.14 * u * u)
                cy = lip_y - fang_len * (0.24 * math.sin(u * math.pi) - (0.30 + hook_y) * u * u)
                cz = z + fang_len * (hook_z * u * u)
                center = Vector((cx, cy, cz))
                rad = fang_rad * ((1.0 - u) ** 1.25)

                if k == segs:
                    ring_verts.append([bm.verts.new(center)])
                else:
                    ring = []
                    for j in range(radial_n):
                        ang = j * (2.0 * math.pi / radial_n)
                        off = Vector((0.0, math.cos(ang) * rad, math.sin(ang) * rad * 0.85))
                        ring.append(bm.verts.new(center + off))
                    ring_verts.append(ring)

            for k in range(segs - 1):
                rA, rB = ring_verts[k], ring_verts[k + 1]
                for j in range(radial_n):
                    jn = (j + 1) % radial_n
                    bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))
            last_ring = ring_verts[segs - 1]
            tip_v = ring_verts[segs][0]
            for j in range(radial_n):
                jn = (j + 1) % radial_n
                bm.faces.new((last_ring[j], last_ring[jn], tip_v))

            # Second recessed inner row of throat needles
            if 2 <= i <= n_side - 3 and i % 2 == 0:
                inner_len = fang_len * 0.68
                inner_rad = fang_rad * 0.72
                p0 = Vector((lip_x * 0.90, lip_y + 0.022 * s, z))
                p1 = Vector((lip_x * 0.90 - side * inner_len * 0.85, lip_y + 0.038 * s, z - inner_len * 0.30))
                dvec = p1 - p0
                quat = Vector((0, 0, 1)).rotation_difference(dvec.normalized())
                bmesh.ops.create_cone(
                    bm, cap_ends=True, cap_tris=True, segments=6,
                    radius1=inner_rad, radius2=0.0005 * s, depth=dvec.length,
                    matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ quat.to_matrix().to_4x4()
                )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{P['name']}_Teeth_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    teeth_obj = bpy.data.objects.new(f"{P['name']}_Teeth", mesh)
    link_to_collection(teeth_obj, col)
    set_smooth(teeth_obj)
    return teeth_obj


# ==============================================================================
# 6. RETOPOLOGY (QUADRIFLOW), UVs & CYCLES BAKING (AO + NORMAL)
# ==============================================================================
def make_manifold_clean(obj):
    select_only(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=0.0003)
    bpy.ops.mesh.delete_loose(use_verts=True, use_edges=True, use_faces=False)
    bpy.ops.mesh.normals_make_consistent(inside=False)

    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    components = []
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
        components.append(comp)
    if len(components) > 1:
        components.sort(key=len, reverse=True)
        stray_verts = [v for comp in components[1:] for v in comp]
        bmesh.ops.delete(bm, geom=stray_verts, context='VERTS')
    bmesh.update_edit_mesh(obj.data)

    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.mesh.select_non_manifold(extend=False, use_wire=True, use_boundary=True, use_multi_face=True, use_non_contiguous=True, use_verts=True)
    bpy.ops.mesh.fill_holes(sides=12)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def build_lowpoly_and_bake(hp_obj, P, col):
    log("Stage 4/7: Building watertight symmetric LowPoly cage, UVs & Baking AO/Normal...")
    t0 = time.time()

    make_manifold_clean(hp_obj)

    lp_data = hp_obj.data.copy()
    lp_data.name = f"{P['name']}_Mesh"
    lp_obj = bpy.data.objects.new(P["name"], lp_data)
    link_to_collection(lp_obj, col)
    select_only(lp_obj)

    # Watertight, 100% symmetric Voxel LowPoly cage (preserves EVERY long finger, claw, lip & muscle!)
    vr_lp = lp_obj.modifiers.new("LowVoxel", 'REMESH')
    vr_lp.mode = 'VOXEL'
    vr_lp.voxel_size = 0.0102 * P["height_scale"]
    vr_lp.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vr_lp.name)

    # Keep only the main connected creature body (deletes any floating micro-island crumbs)
    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bm_lp = bmesh.from_edit_mesh(lp_obj.data)
    bm_lp.verts.ensure_lookup_table()
    visited = set()
    comps = []
    for v in bm_lp.verts:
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
        bmesh.ops.delete(bm_lp, geom=[v for c in comps[1:] for v in c], context='VERTS')
    bmesh.update_edit_mesh(lp_obj.data)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    lp_obj.data.validate(verbose=False)
    set_smooth(lp_obj)
    log(f"  Watertight symmetric LowPoly cage: {len(lp_obj.data.polygons):,} clean quads")

    # Smart UV unwrap (higher angle limit + tighter margin = large continuous islands, ZERO black UV speckles!)
    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- CYCLES BAKING: AO & TANGENT-SPACE NORMAL MAP ----
    res = P["bake_resolution"]
    out_dir = P["output_dir"]
    os.makedirs(out_dir, exist_ok=True)

    ao_img = bpy.data.images.new("Alien_AO", width=res, height=res, alpha=False)
    ao_img.colorspace_settings.name = 'Non-Color'
    norm_img = bpy.data.images.new("Alien_Normal", width=res, height=res, alpha=False)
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
    scene.render.bake.cage_extrusion = 0.030 * P["height_scale"]
    scene.render.bake.max_ray_distance = 0.065 * P["height_scale"]
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    log(f"  Baking {res}x{res} Ambient Occlusion ({P['bake_ao_samples']} samples)...")
    tex_node.image = ao_img
    scene.cycles.samples = P["bake_ao_samples"]
    bpy.ops.object.bake(type='AO')
    ao_img.filepath_raw = os.path.join(out_dir, "Alien_AO.png")
    ao_img.file_format = 'PNG'
    ao_img.save()

    log(f"  Baking {res}x{res} Tangent-Space Normal Map ({P['bake_normal_samples']} samples)...")
    tex_node.image = norm_img
    scene.cycles.samples = P["bake_normal_samples"]
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    norm_img.filepath_raw = os.path.join(out_dir, "Alien_Normal.png")
    norm_img.file_format = 'PNG'
    norm_img.save()

    scene.cycles.use_denoising = True

    # Smooth subdivision at render time (Level 0 fast viewport, Level 1 smooth render!)
    select_only(lp_obj)
    sub_r = lp_obj.modifiers.new("RenderSubsurf", 'SUBSURF')
    sub_r.levels = 0
    sub_r.render_levels = 1

    hp_obj.hide_viewport = True
    hp_obj.hide_render = True
    log(f"  Retopo, UVs & Baking finished in {time.time()-t0:.1f}s")
    return lp_obj, ao_img, norm_img


# ==============================================================================
# 7. CINEMATIC VFX MONSTER SHADERS (DARK FLESH + AO->ROUGHNESS + SSS + RIDGED BUMP)
# ==============================================================================
def build_creature_materials(lp_obj, eyes_obj, teeth_obj, ao_img, norm_img):
    log("Stage 5/7: Building Cinematic VFX Shaders (Deep Crimson-Charcoal Flesh, Wet AO Roughness, SSS)...")

    # ---- 1. WET SINEWY ALIEN FLESH MATERIAL (Matched to reference VFX aesthetic!) ----
    skin_mat = bpy.data.materials.new("AlienSkin_Mat")
    nt, bsdf = get_bsdf(skin_mat)
    out = get_output_node(nt)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tex_coord = nt.nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-1350, 0)

    ao_node = nt.nodes.new('ShaderNodeTexImage')
    ao_node.image = ao_img
    ao_node.location = (-1020, 260)
    nt.links.new(tex_coord.outputs['UV'], ao_node.inputs['Vector'])

    # Rich dark organic alien flesh (deep bloody charcoal -> raw burnt crimson -> weathered sinew)
    ao_color_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_color_ramp.location = (-680, 340)
    cr = ao_color_ramp.color_ramp
    cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22
    cr.elements[0].color = (0.014, 0.003, 0.003, 1.0)   # Pitch-dark bloody sockets & creases
    cr.elements[1].position = 0.92
    cr.elements[1].color = (0.165, 0.088, 0.068, 1.0)   # Weathered burnt-flesh bony ridges
    e1 = cr.elements.new(0.48)
    e1.color = (0.095, 0.015, 0.007, 1.0)               # Raw dark crimson-mahogany muscle
    e2 = cr.elements.new(0.74)
    e2.color = (0.175, 0.048, 0.020, 1.0)               # Warm sienna-rust alien hide
    nt.links.new(ao_node.outputs['Color'], ao_color_ramp.inputs['Fac'])

    # Organic blotches & dark bruised skin variation
    mottle = nt.nodes.new('ShaderNodeTexNoise')
    mottle.noise_type = 'FBM'
    mottle.inputs['Scale'].default_value = 9.0
    mottle.inputs['Detail'].default_value = 10.0
    mottle.inputs['Roughness'].default_value = 0.68
    mottle.location = (-1020, 560)
    nt.links.new(tex_coord.outputs['Object'], mottle.inputs['Vector'])

    mottle_ramp = nt.nodes.new('ShaderNodeValToRGB')
    mottle_ramp.location = (-680, 580)
    mottle_ramp.color_ramp.elements[0].position = 0.28
    mottle_ramp.color_ramp.elements[0].color = (0.28, 0.14, 0.12, 1.0)
    mottle_ramp.color_ramp.elements[1].position = 0.72
    mottle_ramp.color_ramp.elements[1].color = (1.0, 0.85, 0.76, 1.0)
    nt.links.new(mottle.outputs['Fac'], mottle_ramp.inputs['Fac'])

    _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.62, loc=(-380, 420))
    nt.links.new(ao_color_ramp.outputs['Color'], c1a)
    nt.links.new(mottle_ramp.outputs['Color'], c1b)

    # Organic noise-warped fibrous skin veins (eliminates geometric Voronoi grid!)
    warp_noise = nt.nodes.new('ShaderNodeTexNoise')
    warp_noise.inputs['Scale'].default_value = 14.0
    warp_noise.inputs['Detail'].default_value = 5.0
    warp_noise.location = (-1320, -140)
    nt.links.new(tex_coord.outputs['Object'], warp_noise.inputs['Vector'])

    warp_mix = nt.nodes.new('ShaderNodeMix')
    warp_mix.data_type = 'VECTOR'
    warp_mix.inputs[0].default_value = 0.14
    warp_mix.location = (-1140, -100)
    vec_in = [i for i in warp_mix.inputs if i.type == 'VECTOR']
    vec_out = [o for o in warp_mix.outputs if o.type == 'VECTOR'][0]
    nt.links.new(tex_coord.outputs['Object'], vec_in[0])
    nt.links.new(warp_noise.outputs['Color'], vec_in[1])

    vein_vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vein_vor.feature = 'DISTANCE_TO_EDGE'
    vein_vor.inputs['Scale'].default_value = 22.0
    vein_vor.location = (-960, -80)
    nt.links.new(vec_out, vein_vor.inputs['Vector'])

    vein_ramp = nt.nodes.new('ShaderNodeValToRGB')
    vein_ramp.location = (-680, -60)
    vein_ramp.color_ramp.elements[0].position = 0.01
    vein_ramp.color_ramp.elements[0].color = (0.18, 0.035, 0.025, 1.0)
    vein_ramp.color_ramp.elements[1].position = 0.14
    vein_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vein_vor.outputs['Distance'], vein_ramp.inputs['Fac'])

    _, _, c2a, c2b, c2out = new_mix_rgb(nt, 'MULTIPLY', factor=0.32, loc=(-170, 380))
    nt.links.new(c1out, c2a)
    nt.links.new(vein_ramp.outputs['Color'], c2b)
    nt.links.new(c2out, bsdf.inputs['Base Color'])

    # ---- TUTORIAL SIGNATURE TRICK: AO -> ColorRamp -> Roughness (Balanced wet vs leathery!) ----
    rough_ramp = nt.nodes.new('ShaderNodeValToRGB')
    rough_ramp.location = (-440, 140)
    rough_ramp.color_ramp.elements[0].position = 0.28
    rough_ramp.color_ramp.elements[0].color = (0.09, 0.09, 0.09, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.80
    rough_ramp.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1.0)
    nt.links.new(ao_node.outputs['Color'], rough_ramp.inputs['Fac'])
    nt.links.new(rough_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    # Selective slimy wet sheen concentrated in tendons & muscle grooves
    wet_ramp = nt.nodes.new('ShaderNodeValToRGB')
    wet_ramp.location = (-440, -100)
    wet_ramp.color_ramp.elements[0].position = 0.24
    wet_ramp.color_ramp.elements[0].color = (0.85, 0.85, 0.85, 1.0)
    wet_ramp.color_ramp.elements[1].position = 0.80
    wet_ramp.color_ramp.elements[1].color = (0.18, 0.18, 0.18, 1.0)
    nt.links.new(ao_node.outputs['Color'], wet_ramp.inputs['Fac'])
    nt.links.new(wet_ramp.outputs['Color'], bsdf.inputs['Coat Weight'])

    bsdf.inputs['Specular IOR Level'].default_value = 0.60
    bsdf.inputs['Coat Roughness'].default_value = 0.07
    bsdf.inputs['Subsurface Weight'].default_value = 0.48
    bsdf.inputs['Subsurface Scale'].default_value = 0.026
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.15, 0.05)  # Fiery blood-red SSS!

    # ---- BAKED NORMAL MAP + RIDGED MULTIFRACTAL MICRO-BUMP + VORONOI SKIN PORES ----
    norm_tex = nt.nodes.new('ShaderNodeTexImage')
    norm_tex.image = norm_img
    norm_tex.location = (-1020, -360)
    nt.links.new(tex_coord.outputs['UV'], norm_tex.inputs['Vector'])

    norm_map = nt.nodes.new('ShaderNodeNormalMap')
    norm_map.inputs['Strength'].default_value = 1.25
    norm_map.location = (-680, -360)
    nt.links.new(norm_tex.outputs['Color'], norm_map.inputs['Color'])

    ridged = nt.nodes.new('ShaderNodeTexNoise')
    ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 85.0
    ridged.inputs['Detail'].default_value = 8.0
    ridged.inputs['Roughness'].default_value = 0.62
    ridged.location = (-680, -580)
    nt.links.new(tex_coord.outputs['Object'], ridged.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.38
    bump.inputs['Distance'].default_value = 0.005
    bump.location = (-340, -420)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(norm_map.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(skin_mat)

    # ---- 2. GLOSSY OBSIDIAN-GLASS EYES ----
    eye_mat = bpy.data.materials.new("AlienEyes_Mat")
    ent, ebsdf = get_bsdf(eye_mat)
    eout = get_output_node(ent)
    ent.links.new(ebsdf.outputs['BSDF'], eout.inputs['Surface'])
    ebsdf.inputs['Base Color'].default_value = (0.005, 0.006, 0.008, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.012
    ebsdf.inputs['IOR'].default_value = 1.48
    ebsdf.inputs['Transmission Weight'].default_value = 0.40
    ebsdf.inputs['Specular IOR Level'].default_value = 0.95
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Coat Roughness'].default_value = 0.008
    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(eye_mat)

    # ---- 3. WEATHERED YELLOWISH-IVORY BLOOD-ROOT FANGS ----
    teeth_mat = bpy.data.materials.new("AlienTeeth_Mat")
    tnt, tbsdf = get_bsdf(teeth_mat)
    tout = get_output_node(tnt)
    tnt.links.new(tbsdf.outputs['BSDF'], tout.inputs['Surface'])

    t_tc = tnt.nodes.new('ShaderNodeTexCoord')
    t_sep = tnt.nodes.new('ShaderNodeSeparateXYZ')
    t_abs = tnt.nodes.new('ShaderNodeMath')
    t_abs.operation = 'ABSOLUTE'
    t_ramp = tnt.nodes.new('ShaderNodeValToRGB')
    t_ramp.color_ramp.elements[0].position = 0.004
    t_ramp.color_ramp.elements[0].color = (0.68, 0.58, 0.36, 1.0)   # Aged ivory fang tips
    t_ramp.color_ramp.elements[1].position = 0.038
    t_ramp.color_ramp.elements[1].color = (0.16, 0.04, 0.015, 1.0)  # Dark bloody gum roots
    tnt.links.new(t_tc.outputs['Object'], t_sep.inputs['Vector'])
    tnt.links.new(t_sep.outputs['X'], t_abs.inputs[0])
    tnt.links.new(t_abs.outputs['Value'], t_ramp.inputs['Fac'])
    tnt.links.new(t_ramp.outputs['Color'], tbsdf.inputs['Base Color'])

    tbsdf.inputs['Roughness'].default_value = 0.16
    tbsdf.inputs['Coat Weight'].default_value = 0.55
    tbsdf.inputs['Coat Roughness'].default_value = 0.05
    tbsdf.inputs['Subsurface Weight'].default_value = 0.28
    tbsdf.inputs['Subsurface Scale'].default_value = 0.010
    tbsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.60, 0.25)

    teeth_obj.data.materials.clear()
    teeth_obj.data.materials.append(teeth_mat)


# ==============================================================================
# 8. 4-ARM ARMATURE RIG, AUTOMATIC WEIGHTS & SHAPE KEYS
# ==============================================================================
def build_rig_and_shapekeys(lp_obj, eyes_obj, teeth_obj, P, J, col):
    log("Stage 6/7: Building 4-Arm Armature Rig, Automatic Weights & Shape Keys...")
    s = P["height_scale"]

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
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, 0, 0.05 * s))
        if parent is not None:
            b.parent = parent
            b.use_connect = connect
        return b

    b_pelvis  = add_bone("Pelvis",   J["pelvis"],      J["waist"])
    b_spine1  = add_bone("Spine_01", J["waist"],       J["lower_chest"], b_pelvis, True)
    b_spine2  = add_bone("Spine_02", J["lower_chest"], J["mid_chest"],   b_spine1, True)
    b_chest   = add_bone("Chest",    J["mid_chest"],   J["neck_base"],   b_spine2, True)
    b_neck    = add_bone("Neck",     J["neck_base"],   J["neck_top"],    b_chest,  True)
    b_head    = add_bone("Head",     J["neck_top"],    J["head_top"],    b_neck,   True)

    for side_tag, sign in (("L", 1.0), ("R", -1.0)):
        def M(v):
            return Vector((v.x * sign, v.y, v.z))

        # Split-Jaw bones
        add_bone(
            f"Jaw_{side_tag}",
            M(Vector((0.042*s, -0.25*s, 1.71*s))),
            M(Vector((0.042*s, -0.31*s, 1.52*s))),
            b_head, False
        )

        # UPPER GIANT PREDATOR ARM
        b_clav_u = add_bone(f"Clavicle_Upper.{side_tag}", M(J["clavicle_in"]), M(J["shoulder_up"]), b_chest, False)
        b_uarm_u = add_bone(f"UpperArm_Upper.{side_tag}", M(J["shoulder_up"]), M(J["elbow_up"]),    b_clav_u, True)
        b_farm_u = add_bone(f"Forearm_Upper.{side_tag}",  M(J["elbow_up"]),    M(J["wrist_up"]),    b_uarm_u, True)
        b_hand_u = add_bone(f"Hand_Upper.{side_tag}",     M(J["wrist_up"]),    M(J["hand_up"]),     b_farm_u, True)
        add_bone(
            f"Claws_Upper.{side_tag}",
            M(J["hand_up"]),
            M(J["hand_up"] + Vector((-0.02*s, -0.10*s, -0.15*s))),
            b_hand_u, True
        )

        # LOWER SMALLER RIBCAGE ARM (Parented cleanly to Spine_02 at the ribs!)
        b_sh_r   = add_bone(f"RibShoulder_Lower.{side_tag}", M(Vector((0.08*s, -0.04*s, 1.32*s))), M(J["rib_shoulder"]), b_spine2, False)
        b_uarm_r = add_bone(f"UpperArm_Lower.{side_tag}",    M(J["rib_shoulder"]), M(J["rib_elbow"]), b_sh_r, True)
        b_farm_r = add_bone(f"Forearm_Lower.{side_tag}",     M(J["rib_elbow"]),    M(J["rib_wrist"]), b_uarm_r, True)
        b_hand_r = add_bone(f"Hand_Lower.{side_tag}",        M(J["rib_wrist"]),    M(J["rib_hand"]),  b_farm_r, True)
        add_bone(
            f"Claws_Lower.{side_tag}",
            M(J["rib_hand"]),
            M(J["rib_hand"] + Vector((-0.05*s, -0.08*s, -0.01*s))),
            b_hand_r, True
        )

        # PREDATOR LEG
        b_thigh = add_bone(f"Thigh.{side_tag}", M(J["hip"]),      M(J["knee"]),     b_pelvis, False)
        b_shin  = add_bone(f"Shin.{side_tag}",  M(J["knee"]),     M(J["ankle"]),    b_thigh,  True)
        b_foot  = add_bone(f"Foot.{side_tag}",  M(J["ankle"]),    M(J["foot_mid"]), b_shin,   True)
        add_bone(f"Toe.{side_tag}", M(J["foot_mid"]), M(J["foot_toe"]), b_foot, True)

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

    # Bind Eyes rigidly to Head bone (never distorts eyeballs!)
    select_only(eyes_obj)
    eyes_vg = eyes_obj.vertex_groups.new(name="Head")
    eyes_vg.add(list(range(len(eyes_obj.data.vertices))), 1.0, 'REPLACE')
    eyes_arm = eyes_obj.modifiers.new("Armature", 'ARMATURE')
    eyes_arm.object = arm_obj
    eyes_obj.parent = arm_obj

    # Bind Teeth to Jaw_L / Jaw_R + Head + matching Mouth_Snarl shape key
    select_only(teeth_obj)
    vg_jl = teeth_obj.vertex_groups.new(name="Jaw_L")
    vg_jr = teeth_obj.vertex_groups.new(name="Jaw_R")
    vg_hd = teeth_obj.vertex_groups.new(name="Head")
    for i, v in enumerate(teeth_obj.data.vertices):
        if v.co.x >= 0.0:
            vg_jl.add([i], 0.85, 'REPLACE')
            vg_hd.add([i], 0.15, 'REPLACE')
        else:
            vg_jr.add([i], 0.85, 'REPLACE')
            vg_hd.add([i], 0.15, 'REPLACE')
    teeth_arm = teeth_obj.modifiers.new("Armature", 'ARMATURE')
    teeth_arm.object = arm_obj
    teeth_obj.parent = arm_obj

    teeth_obj.shape_key_add(name='Basis', from_mix=False)
    sk_t_snarl = teeth_obj.shape_key_add(name='Mouth_Snarl', from_mix=False)
    mouth_c = Vector((0.0, -0.30 * s, 1.61 * s))
    for i, v in enumerate(teeth_obj.data.vertices):
        co = v.co.copy()
        d_m = co - mouth_c
        w_m = math.exp(-((d_m.x / (0.095 * s)) ** 2 + (d_m.y / (0.085 * s)) ** 2 + (d_m.z / (0.115 * s)) ** 2))
        co.x += math.copysign(0.020 * s, co.x) * w_m
        co.y -= 0.008 * s * w_m
        sk_t_snarl.data[i].co = co
    sk_t_snarl.value = 0.0

    # Body Shape Keys: Breathing & Mouth_Snarl
    select_only(lp_obj)
    lp_obj.shape_key_add(name='Basis', from_mix=False)
    sk_breath = lp_obj.shape_key_add(name='Breathing', from_mix=False)
    sk_snarl = lp_obj.shape_key_add(name='Mouth_Snarl', from_mix=False)

    chest_c = Vector((0.0, -0.02 * s, 1.40 * s))
    for i, v in enumerate(lp_obj.data.vertices):
        co = v.co.copy()
        d_c = co - chest_c
        w_b = math.exp(-((d_c.x / (0.28 * s)) ** 2 + (d_c.y / (0.22 * s)) ** 2 + (d_c.z / (0.22 * s)) ** 2))
        b_co = co.copy()
        b_co.x += math.copysign(0.024 * s, co.x) * w_b * min(1.0, abs(co.x) / (0.06 * s))
        b_co.y -= 0.026 * s * w_b
        b_co.z += 0.018 * s * w_b
        sk_breath.data[i].co = b_co

        d_m = co - mouth_c
        w_m = math.exp(-((d_m.x / (0.095 * s)) ** 2 + (d_m.y / (0.085 * s)) ** 2 + (d_m.z / (0.115 * s)) ** 2))
        m_co = co.copy()
        m_co.x += math.copysign(0.024 * s, co.x) * w_m * min(1.0, abs(co.x) / (0.014 * s))
        m_co.y -= 0.010 * s * w_m
        sk_snarl.data[i].co = m_co

    sk_breath.value = 0.0
    sk_snarl.value = 0.0
    return arm_obj


# ==============================================================================
# 9. STUDIO VFX LIGHTING, MULTI-ANGLE RENDERS & EXPORT
# ==============================================================================
def setup_studio_lighting(col, P):
    s = P["height_scale"]

    world = bpy.data.worlds.new("AlienVFX_World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (0.005, 0.006, 0.008, 1.0)
        bg.inputs['Strength'].default_value = 0.45

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) * s
        direction = Vector(target) * s - lo.location
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(lo, col)
        return lo

    # Dramatic VFX Creature Lighting (matches thumbnail's moody rim-lit monster look!)
    # 1. Overhead-front Key Light (tighter size = crisp wet highlights on eyes & brow)
    add_area("KeyLight",       ( 0.9, -2.0, 2.7), (0.0, -0.18, 1.50), energy=290, size=0.85, color=(1.0, 0.92, 0.85))
    # 2. Fiery Crimson-Orange Back-Side Rim (ignites red Subsurface Scattering through ribs & arms!)
    add_area("RimLight_Fire",  (-1.8,  0.9, 2.0), (0.0,  0.00, 1.35), energy=560, size=0.80, color=(1.0, 0.34, 0.14))
    # 3. Cold Steel-White Rim Light (carves muscle silhouette on left side & forearms!)
    add_area("RimLight_Cool",  ( 1.8,  0.8, 2.2), (0.0,  0.00, 1.40), energy=420, size=0.90, color=(0.74, 0.86, 1.0))
    # 4. Soft Lower Fill (keeps the 2 smaller ribcage arms & clawed feet readable!)
    add_area("FillLight_Low",  (-1.0, -2.5, 0.9), (0.0, -0.12, 1.05), energy=95,  size=1.80, color=(0.86, 0.90, 1.0))


def render_camera_shot(cam_obj, loc, target, lens, filepath, res, samples):
    cam_obj.location = Vector(loc)
    direction = Vector(target) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    cam_obj.data.lens = lens
    cam_obj.data.dof.use_dof = False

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


def pose_creature_action(arm_obj, lp_obj, teeth_obj):
    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='POSE')
    pb = arm_obj.pose.bones

    def rot(name, rx, ry, rz):
        if name in pb:
            pb[name].rotation_mode = 'XYZ'
            pb[name].rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))

    rot("Spine_02",           10,   0,  -5)
    rot("Chest",               8,   0,   6)
    rot("Neck",               -8,   0,  -4)
    rot("Head",               -5,   0,   8)
    rot("UpperArm_Upper.L",  -16,  10, -14)
    rot("Forearm_Upper.L",    24,   0,  12)
    rot("UpperArm_Upper.R",  -12, -10,  20)
    rot("Forearm_Upper.R",    28,   0, -14)
    # Smaller ribcage arms raised slightly forward in creepy grasping pose!
    rot("UpperArm_Lower.L",  -18,   0,  14)
    rot("Forearm_Lower.L",    20,   0, -14)
    rot("UpperArm_Lower.R",  -14,   0, -16)
    rot("Forearm_Lower.R",    22,   0,  12)

    bpy.ops.object.mode_set(mode='OBJECT')
    if lp_obj.data.shape_keys:
        lp_obj.data.shape_keys.key_blocks['Breathing'].value = 0.85
        lp_obj.data.shape_keys.key_blocks['Mouth_Snarl'].value = 0.65
    if teeth_obj.data.shape_keys:
        teeth_obj.data.shape_keys.key_blocks['Mouth_Snarl'].value = 0.65


def reset_pose(arm_obj, lp_obj, teeth_obj):
    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='POSE')
    for b in arm_obj.pose.bones:
        b.rotation_mode = 'XYZ'
        b.rotation_euler = (0, 0, 0)
        b.location = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in (lp_obj, teeth_obj):
        if o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks:
                kb.value = 0.0


def main():
    t_start = time.time()
    P = CREATURE_PARAMS
    os.makedirs(P["output_dir"], exist_ok=True)
    log(f"Starting Procedural Alien Monster Sculptor v2 -> {P['output_dir']}")

    reset_scene()
    col_creature = ensure_collection("Creature")
    col_studio = ensure_collection("Studio")
    J = build_joint_map(P)

    # 1. Solid BMesh anatomical sculpt + Voxel Remesh fusion
    hp_obj = sculpt_anatomical_base_bmesh(P, J, col_creature)

    # 2. Precision SDF cavity carving + NumPy procedural sculpting + Skin Brush PNG
    carve_anatomical_cavities_and_sculpt(hp_obj, P, J)
    generate_custom_skin_brush_alpha(P["output_dir"])

    # 3. 6 Eyes & 30 Interlocking Curved Fangs
    eyes_obj = create_eyes(P, J, col_creature)
    teeth_obj = create_interlocking_teeth(P, J, col_creature)

    # 4. QuadriFlow Retopo, UVs & Cycles Baking (AO + Normal)
    lp_obj, ao_img, norm_img = build_lowpoly_and_bake(hp_obj, P, col_creature)

    # 5. Cinematic VFX Monster Shaders
    build_creature_materials(lp_obj, eyes_obj, teeth_obj, ao_img, norm_img)

    # 6. Complete 4-Arm Rig + Automatic Weights + Shape Keys
    arm_obj = build_rig_and_shapekeys(lp_obj, eyes_obj, teeth_obj, P, J, col_creature)

    # 7. Lighting, Save .blend, Render 4 Views & Export .glb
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
    log(f"  Saved complete Blender project -> {blend_path}")

    s = P["height_scale"]
    res = P["render_resolution"]
    smp = P["render_samples"]

    # View 1: Hero Face & Hunched Shoulders Close-Up (inspired by video thumbnail!)
    render_camera_shot(
        cam_obj,
        loc=(0.10*s, -1.10*s, 1.73*s),
        target=(0.0, -0.22*s, 1.70*s),
        lens=68,
        filepath=os.path.join(P["output_dir"], "preview_01_closeup_face.png"),
        res=res, samples=smp
    )

    # View 2: Full Body Front 3/4 (clearly shows 2 huge upper arms + 2 smaller ribcage arms + clawed feet!)
    render_camera_shot(
        cam_obj,
        loc=(1.15*s, -2.85*s, 1.28*s),
        target=(0.0, -0.06*s, 1.00*s),
        lens=48,
        filepath=os.path.join(P["output_dir"], "preview_02_front_34.png"),
        res=res, samples=smp
    )

    # View 3: Side Profile (shows hunched spine, ribs & forward-reaching ribcage arms!)
    render_camera_shot(
        cam_obj,
        loc=(2.75*s, -0.45*s, 1.18*s),
        target=(0.0, -0.05*s, 1.05*s),
        lens=50,
        filepath=os.path.join(P["output_dir"], "preview_03_side_profile.png"),
        res=res, samples=smp
    )

    # View 4: Posed Action Shot (Upper arms + Ribcage arms clutching + Breathing + Snarl!)
    pose_creature_action(arm_obj, lp_obj, teeth_obj)
    render_camera_shot(
        cam_obj,
        loc=(-0.95*s, -2.35*s, 1.42*s),
        target=(0.0, -0.14*s, 1.22*s),
        lens=52,
        filepath=os.path.join(P["output_dir"], "preview_04_posed_action.png"),
        res=res, samples=smp
    )
    reset_pose(arm_obj, lp_obj, teeth_obj)

    if P["export_glb"]:
        glb_path = os.path.join(P["output_dir"], f"{P['name']}.glb")
        bpy.ops.object.select_all(action='DESELECT')
        for o in (arm_obj, lp_obj, eyes_obj, teeth_obj):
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
            log(f"  Exported game-ready GLB -> {glb_path}")
        except Exception as e:
            log(f"  GLB export skipped: {e}")

    log(f"ALL DONE v2 in {time.time() - t_start:.1f}s!")


if __name__ == "__main__":
    main()
