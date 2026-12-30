"""
Action-RPG Mini-Boss #3 (v2.0 AAA Cinema Edition): Ashbone Wyvern Drake ('Boss03_AshboneWyvern')
- Bipedal Elden-Ring dark-fantasy Wyvern with 3.6m veined solid crimson SSS wingspan!
- Sculpted Dragon Skull with SDF-carved deep eye sockets & flared nostrils, heavy horned brow crests,
  ribbed annulated curved main horns + cheek/jaw frill horns, layered ventral neck/chest scales,
  36 curved ivory fangs, wet crimson forked tongue & 10 elastic glowing ember-saliva strands!
- AAA Muscular Raptor Legs & Articulated Multi-Knuckle Demon-Raptor Feet with 8 glossy blackened
  keratin razor talons + blackened curved wing-thumb talons digging into the arena!
- 2048px Cycles AO+Normal Bake + RIDGED_MULTIFRACTAL Dragon Scale Micro-Bump + Broken Wet Specularity
  + Internal Fiery Throat Point Light + Grounded Wet Basalt Arena Floor + Close-Up, Idle, Action & MP4!
"""

import bpy
import bmesh
import math
import os
import sys
import time
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rpg_boss_core import (
    log, reset_scene, ensure_collection, link_to_collection, select_only, set_smooth,
    mirror_vec, get_bsdf, new_mix_rgb, BMeshSculptor, sculpt_highpoly_numpy,
    carve_sdf_cavities, create_dark_arena_floor, retopo_and_bake, bind_rigid_object,
    setup_boss_lights, smooth_pulse, bio_breath, render_boss_pack_outputs
)

NAME = "Boss03_AshboneWyvern"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    return {
        "pelvis":    Vector((0.0,  0.18, 0.94)),
        "chest":     Vector((0.0, -0.14, 1.26)),
        "neck_1":    Vector((0.0, -0.35, 1.58)),
        "neck_2":    Vector((0.0, -0.37, 1.90)),
        "head_base": Vector((0.0, -0.52, 2.04)),
        "snout_tip": Vector((0.0, -0.94, 1.94)),
        "jaw_hinge": Vector((0.0, -0.56, 1.93)),
        "jaw_tip":   Vector((0.0, -0.90, 1.76)),
        # Massive 3.6m Wyvern Wings
        "w_sh":      Vector((0.26, -0.16, 1.34)),
        "w_el":      Vector((0.78,  0.04, 1.54)),
        "w_wr":      Vector((1.26, -0.18, 2.02)),
        "w_tip1":    Vector((1.94,  0.12, 2.22)),
        "w_tip2":    Vector((1.68,  0.24, 1.54)),
        "w_tip3":    Vector((1.20,  0.22, 1.10)),
        "w_anchor":  Vector((0.18,  0.16, 0.96)),
        # Heavy Muscular Raptor Hind Legs (Planted solidly on Z = 0.0!)
        "hip_L":     Vector((0.24,  0.16, 0.94)),
        "knee_L":    Vector((0.30, -0.08, 0.58)),
        "hock_L":    Vector((0.28,  0.22, 0.28)),
        "foot_L":    Vector((0.28,  0.04, 0.06)),
        "toe_L":     Vector((0.28, -0.24, 0.015)),
        "tail": [
            Vector((0.0, 0.26, 0.90)),
            Vector((0.0, 0.70, 0.74)),
            Vector((0.0, 1.16, 0.65)),
            Vector((0.0, 1.62, 0.74)),
            Vector((0.0, 2.04, 0.95)),
            Vector((0.0, 2.38, 1.18)),
        ],
        "eyes_L": [
            (Vector((0.106, -0.665, 2.055)), 0.027),
        ],
    }


def build_wyvern_mesh(J, col):
    log(NAME, "Sculpting AAA Ashbone Wyvern Drake (dragon skull, armored scales, veined wings & raptor feet)...")
    sc = BMeshSculptor()

    # ==========================================================================
    # 1. ARMORED DRAKE TORSO, KEEL STERNUM, VENTRAL SCALE PLATES & S-NECK
    # ==========================================================================
    sc.add_loft(
        [J["pelvis"], Vector((0, 0.02, 1.10)), J["chest"], J["neck_1"], J["neck_2"], J["head_base"]],
        [(0.19, 0.23), (0.24, 0.25), (0.28, 0.28), (0.145, 0.155), (0.115, 0.120), (0.108, 0.112)],
        segs=20, subdiv=3
    )
    # Sharp Avian-Dragon Sternum Keel + Shoulder Flight-Muscle Deltoid Ridges
    sc.add_loft(
        [Vector((0, 0.06, 0.98)), Vector((0, -0.25, 1.14)), Vector((0, -0.34, 1.30)), Vector((0, -0.36, 1.48))],
        [(0.10, 0.14), (0.14, 0.22), (0.11, 0.19), (0.08, 0.12)],
        segs=16, subdiv=2
    )
    sc.add_ellipsoid(Vector((0.21, -0.15, 1.32)), (0.15, 0.14, 0.12), (0.0, 0.35, 0.1), sym=True)

    # Layered Overlapping Armored Ventral Dragon Belly/Throat Scale Plates (12 sculpted scutes!)
    for i in range(12):
        u = i / 11.0
        z_p = 1.06 + u * 0.86
        y_p = -0.22 - 0.19 * math.sin(u * math.pi * 0.78 + 0.2) - 0.08 * u
        w_p = 0.14 - 0.055 * u
        sc.add_ellipsoid(Vector((0, y_p, z_p)), (w_p, 0.052, 0.036), (0.35, 0, 0), u_seg=12, v_seg=8)

    # ==========================================================================
    # 2. SCULPTED ELDEN-RING DRAGON SKULL (Brow Horn-Crests, Cheek Frills & Jaw!)
    # ==========================================================================
    hb, sn = J["head_base"], J["snout_tip"]
    sc.add_loft(
        [hb + Vector((0, 0.05, 0.01)), hb, Vector((0, -0.66, 2.05)), Vector((0, -0.82, 1.99)), sn],
        [(0.125, 0.135), (0.118, 0.132), (0.102, 0.118), (0.074, 0.084), (0.046, 0.054)],
        segs=18, subdiv=3, up_hint=Vector((0, 0, 1))
    )
    # Heavy Overhanging Angular Dragon Brow Horn-Crests!
    sc.add_loft(
        [Vector((0.025, -0.78, 2.03)), Vector((0.088, -0.70, 2.095)), Vector((0.125, -0.60, 2.115)), Vector((0.115, -0.49, 2.085))],
        [(0.020, 0.024), (0.028, 0.030), (0.032, 0.030), (0.026, 0.024)], segs=10, subdiv=2, sym=True
    )
    # Flared Nostril Ridges + Aggressive Nasal Horn + Cheekbone Crown Frill Spikes!
    sc.add_ellipsoid(Vector((0.034, -0.88, 1.985)), (0.024, 0.036, 0.022), (0.1, 0, 0.2), sym=True)
    sc.add_loft([Vector((0.0, -0.87, 2.00)), Vector((0.0, -0.98, 2.14))], [0.028, 0.007], segs=8, subdiv=2)
    # 3 Swept Layered Cheek & Jaw Frill Horns per side!
    sc.add_loft([Vector((0.10, -0.56, 2.02)), Vector((0.20, -0.42, 2.06)), Vector((0.27, -0.28, 2.08))], [0.030, 0.020, 0.007], segs=8, subdiv=2, sym=True)
    sc.add_loft([Vector((0.09, -0.55, 1.96)), Vector((0.19, -0.44, 1.95)), Vector((0.24, -0.34, 1.92))], [0.026, 0.017, 0.007], segs=8, subdiv=2, sym=True)

    # Ribbed Annulated Swept Curved Main Dragon Horns + Secondary Lower Horns!
    h_pts = [Vector((0.075, -0.54, 2.10)), Vector((0.17, -0.38, 2.24)), Vector((0.26, -0.18, 2.38)), Vector((0.24, 0.04, 2.48))]
    sc.add_loft(h_pts, [0.046, 0.036, 0.024, 0.009], segs=12, subdiv=3, sym=True)
    # Horn annulation growth rings!
    for u_r in (0.18, 0.34, 0.50, 0.66):
        rp = h_pts[0].lerp(h_pts[2], u_r) + Vector((0, 0, 0.01 * math.sin(u_r * math.pi)))
        sc.add_ellipsoid(rp, (0.044*(1-u_r*0.35), 0.026, 0.044*(1-u_r*0.35)), (0.5, 0.2, 0.3), sym=True, u_seg=10, v_seg=6)

    # Articulated Wide-Open Lower Dragon Jaw with Armored Chin Beak!
    sc.add_loft([Vector((0.082, -0.54, 1.93)), Vector((0.064, -0.72, 1.83)), Vector((0.024, -0.90, 1.76))],
                [0.036, 0.028, 0.022], segs=12, subdiv=2, sym=True)
    sc.add_loft([Vector((0, -0.89, 1.755)), Vector((0, -0.72, 1.80)), Vector((0, -0.50, 1.89))],
                [(0.024, 0.036), (0.032, 0.058), (0.048, 0.074)], segs=12, subdiv=2)
    sc.add_loft([Vector((0, -0.88, 1.74)), Vector((0, -0.94, 1.67))], [0.020, 0.007], segs=8, subdiv=1)  # Chin spike!

    # 18 Jagged Dorsal Ridge Spines down Neck, Back & Whip Tail!
    dorsal_pts = [
        J["head_base"] + Vector((0, 0.06, 0.04)),
        J["neck_2"], J["neck_2"].lerp(J["neck_1"], 0.5), J["neck_1"],
        J["neck_1"].lerp(J["chest"], 0.5), J["chest"], J["chest"].lerp(J["pelvis"], 0.5), J["pelvis"],
    ] + J["tail"][:5]
    for i, p in enumerate(dorsal_pts):
        sp_h = 0.22 - 0.008 * i
        sc.add_loft([p + Vector((0, 0.07, 0.05)), p + Vector((0, 0.22, sp_h))], [0.026, 0.007], segs=8, subdiv=2)

    # ==========================================================================
    # 3. MASSIVE 3.6m SCULPTED VEINED WYVERN WINGS (Zero Holes!)
    # ==========================================================================
    sh, el, wr = J["w_sh"], J["w_el"], J["w_wr"]
    t1, t2, t3, anc = J["w_tip1"], J["w_tip2"], J["w_tip3"], J["w_anchor"]

    # Muscular Wing Arm + Flared Elbow/Wrist Knuckles!
    sc.add_loft([sh, sh.lerp(el, 0.45), el, el.lerp(wr, 0.5), wr], [0.115, 0.095, 0.082, 0.068, 0.068], segs=16, subdiv=2, sym=True)
    sc.add_ellipsoid(el + Vector((0, 0.05, 0)), (0.075, 0.075, 0.075), sym=True)
    sc.add_ellipsoid(wr, (0.078, 0.074, 0.078), sym=True)
    # Wing-Thumb Base Knuckle (curved obsidian claw attached separately!)
    sc.add_loft([wr, wr + Vector((0.02, -0.10, 0.09))], [0.036, 0.024], segs=10, subdiv=2, sym=True)

    # 3 Articulated Knuckled Wing Fingers fanning across the 3.6m span!
    for wt, r0, r1 in ((t1, 0.048, 0.012), (t2, 0.038, 0.011), (t3, 0.034, 0.010)):
        wm = wr.lerp(wt, 0.48) + Vector((0, -0.02, 0.03))
        sc.add_loft([wr, wm, wt], [r0, r0 * 0.65, r1], segs=10, subdiv=2, sym=True)
        sc.add_ellipsoid(wm, (r0 * 0.78, r0 * 0.78, r0 * 0.78), sym=True, u_seg=8, v_seg=6)

    # Solid Thickened Wing Membranes (Watertight 0.030m thickness -> ZERO holes!)
    inner_mid_trail = anc.lerp(t3, 0.52) + Vector((0.0, 0.06, -0.06))
    sc.add_thick_membrane([sh, el, wr], [anc, inner_mid_trail, t3], thickness=0.032, sym=True)
    sc.add_thick_membrane([wr, wr.lerp(t2, 0.5), t2], [wr, wr.lerp(t3, 0.5), t3], thickness=0.028, sym=True)
    sc.add_thick_membrane([wr, wr.lerp(t1, 0.5), t1], [wr, wr.lerp(t2, 0.5), t2], thickness=0.028, sym=True)

    # ==========================================================================
    # 4. AAA MUSCULAR RAPTOR HIND LEGS & ARTICULATED MULTI-KNUCKLE TALON FEET!
    # ==========================================================================
    hp, kn, hk, ft = J["hip_L"], J["knee_L"], J["hock_L"], J["foot_L"]
    sc.add_loft([hp, hp.lerp(kn, 0.45), kn, kn.lerp(hk, 0.45), hk, ft],
                [0.155, 0.135, 0.095, 0.078, 0.058, 0.062], segs=16, subdiv=2, sym=True)
    # Sculpted Avian-Dragon Thigh Quads, Drumstick Calf & Ankle Malleoli!
    sc.add_ellipsoid(hp.lerp(kn, 0.42) + Vector((0.035, -0.055, 0.01)), (0.105, 0.130, 0.18), (0.25, 0, 0), sym=True)
    sc.add_ellipsoid(kn.lerp(hk, 0.36) + Vector((0.0, 0.05, 0.0)), (0.074, 0.088, 0.12), (-0.2, 0, 0), sym=True)
    sc.add_ellipsoid(hk + Vector((0.0, 0.04, 0.0)), (0.052, 0.060, 0.052), sym=True)
    # Broad Scaly Reptile Instep Pad
    sc.add_ellipsoid(Vector((ft.x, ft.y - 0.03, 0.045)), (0.076, 0.072, 0.042), sym=True)

    # 3 Long Splayed Articulated Multi-Knuckle Raptor Toes + Heavy Rear Hallux!
    toe_specs = [
        (-0.048, -0.145, -0.250, 0.056, 0.027),
        ( 0.000,  0.000, -0.305, 0.064, 0.030),
        ( 0.048,  0.150, -0.240, 0.054, 0.026),
    ]
    for bx, dx, dy, az, tr in toe_specs:
        p0 = Vector((ft.x + bx, ft.y - 0.04, 0.048))
        p1 = Vector((ft.x + bx + dx * 0.46, ft.y - 0.04 + dy * 0.46, az))
        p2 = Vector((ft.x + bx + dx * 0.80, ft.y - 0.04 + dy * 0.80, 0.030))
        p3 = Vector((ft.x + bx + dx * 0.96, ft.y - 0.04 + dy * 0.96, 0.014))
        sc.add_loft([p0, p1, p2, p3], [tr * 1.15, tr * 0.96, tr * 0.82, tr * 0.70], segs=10, subdiv=2, sym=True)
        sc.add_ellipsoid(p1, (tr * 1.15, tr * 1.15, tr * 1.12), sym=True, u_seg=8, v_seg=6)
        sc.add_ellipsoid(p2, (tr * 0.96, tr * 0.98, tr * 0.94), sym=True, u_seg=8, v_seg=6)
    # Rear Raptor Dewclaw Toe
    sc.add_loft([Vector((ft.x, ft.y + 0.02, 0.052)), Vector((ft.x, ft.y + 0.14, 0.042)), Vector((ft.x, ft.y + 0.21, 0.018))],
                [0.030, 0.022, 0.016], segs=10, subdiv=2, sym=True)

    # ==========================================================================
    # 5. LONG BARBED DRAGON WHIP TAIL + DOUBLE-BLADED CAUDAL SPADE FIN
    # ==========================================================================
    tpts = J["tail"]
    sc.add_loft(tpts, [0.16, 0.112, 0.080, 0.058, 0.038, 0.016], segs=16, subdiv=3, up_hint=Vector((0, 0, 1)))
    sc.add_loft([tpts[-2], tpts[-2].lerp(tpts[-1], 0.45), tpts[-1] + Vector((0, 0.24, 0.16))],
                [(0.030, 0.042), (0.032, 0.145), (0.010, 0.012)], segs=12, subdiv=2)
    sc.add_loft([tpts[-2] + Vector((0.03, 0.05, 0.02)), tpts[-2] + Vector((0.18, 0.20, 0.08))], [0.026, 0.008], segs=8, subdiv=1, sym=True)

    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0072, smooth_iters=2)

    # ---- CARVE DEEP SDF EYE SOCKETS & FLARED DRAGON NOSTRILS! ----
    carve_sdf_cavities(hp_obj, [
        (Vector((0.102, -0.665, 2.055)), (0.038, 0.046, 0.034), 0.036),  # Deep dragon eye sockets
        (Vector((0.032, -0.895, 1.982)), (0.018, 0.030, 0.018), 0.026),  # Flared dragon nostrils
    ], sym=True)

    sculpt_highpoly_numpy(hp_obj, style="dragon", crease_str=0.0076, detail_str=0.0048, sym=True)
    log(NAME, f"AAA HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


# ==============================================================================
# AAA VFX ACCESSORIES: EYES, 36 FANGS, TONGUE, ELASTIC EMBER SALIVA, TALONS!
# ==============================================================================
def create_wyvern_vfx_accessories(J, col):
    # 1. FIERY DRAGON EYES
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        pos, r = J["eyes_L"][0]
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=1.0,
                                  matrix=Matrix.Translation(Vector((pos.x*side, pos.y, pos.z))) @ Matrix.Scale(r, 4))
    me = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_Eyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    # 2. 36 CURVED IVORY DRAGON FANGS
    def make_teeth_row(is_upper):
        bm = bmesh.new()
        for side in (1.0, -1.0):
            for i in range(9):
                t = i / 8.0
                if is_upper:
                    p0 = Vector(((0.028 + t * 0.056) * side, -0.90 + t * 0.30, 1.935 + t * 0.045))
                    flen = 0.058 if i in (1, 2) else (0.034 - t * 0.010)
                    p1 = p0 + Vector((0, 0.014, -flen))
                else:
                    p0 = Vector(((0.022 + t * 0.048) * side, -0.87 + t * 0.28, 1.775 + t * 0.115))
                    flen = 0.044 if i == 1 else (0.028 - t * 0.008)
                    p1 = p0 + Vector((0, 0.012, flen))
                dv = p1 - p0
                q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
                bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=8,
                                      radius1=0.0088 if i == 1 else 0.0056, radius2=0.0009, depth=dv.length,
                                      matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ q.to_matrix().to_4x4())
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m = bpy.data.meshes.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}_Mesh"); bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}", m); link_to_collection(o, col); set_smooth(o)
        return o

    t_up, t_lo = make_teeth_row(True), make_teeth_row(False)

    # 3. WET CRIMSON FORKED DRAGON TONGUE inside the roaring jaw!
    sc_tg = BMeshSculptor()
    sc_tg.add_loft(
        [Vector((0, -0.58, 1.88)), Vector((0, -0.72, 1.84)), Vector((0, -0.85, 1.80))],
        [(0.036, 0.018), (0.026, 0.014), (0.016, 0.008)], segs=10, subdiv=2
    )
    sc_tg.add_loft([Vector((0, -0.84, 1.80)), Vector((0.026, -0.94, 1.77))], [0.009, 0.003], segs=8, subdiv=1, sym=True)
    mtg = bpy.data.meshes.new(f"{NAME}_Tongue_Mesh")
    bmesh.ops.recalc_face_normals(sc_tg.bm, faces=sc_tg.bm.faces)
    sc_tg.bm.to_mesh(mtg); sc_tg.bm.free()
    tongue = bpy.data.objects.new(f"{NAME}_Tongue", mtg); link_to_collection(tongue, col); set_smooth(tongue)

    # 4. 10 ELASTIC TRANSLUCENT EMBER-SALIVA STRANDS stretching between Upper & Lower Jaws!
    bm_sl = bmesh.new()
    slime_u = []
    for side in (1.0, -1.0):
        for i in range(5):
            u_pos = i / 4.0
            p_top = Vector(((0.034 + u_pos * 0.044) * side, -0.86 + u_pos * 0.22, 1.93 + u_pos * 0.03))
            p_bot = Vector(((0.028 + u_pos * 0.040) * side, -0.84 + u_pos * 0.20, 1.78 + u_pos * 0.09))
            rings = []
            steps = 7
            for k in range(steps):
                v = k / float(steps - 1)
                p = p_top.lerp(p_bot, v) + Vector((0, 0.012 * math.sin(v * math.pi), 0))
                r = 0.0042 * (1.0 - 0.62 * math.sin(v * math.pi))
                ring = [bm_sl.verts.new(p + Vector((math.cos(j*1.047)*r, math.sin(j*1.047)*r, 0))) for j in range(6)]
                rings.append(ring)
                slime_u.extend([v] * 6)
            for k in range(steps - 1):
                for j in range(6):
                    jn = (j + 1) % 6
                    bm_sl.faces.new((rings[k][j], rings[k][jn], rings[k+1][jn], rings[k+1][j]))
    bmesh.ops.recalc_face_normals(bm_sl, faces=bm_sl.faces)
    msl = bpy.data.meshes.new(f"{NAME}_Slime_Mesh"); bm_sl.to_mesh(msl); bm_sl.free()
    slime = bpy.data.objects.new(f"{NAME}_Slime", msl); link_to_collection(slime, col); set_smooth(slime)

    # 5. CURVED BLACKENED OBSIDIAN RAPTOR FOOT TALONS + WING-THUMB HOOK CLAWS!
    sc_ft = BMeshSculptor()
    ft = J["foot_L"]
    for c0, cdir, cr in [
        (Vector((ft.x - 0.048 - 0.145 * 0.90, ft.y - 0.04 - 0.250 * 0.90, 0.024)), Vector((-0.048, -0.085, -0.020)), 0.019),
        (Vector((ft.x + 0.000,                ft.y - 0.04 - 0.305 * 0.90, 0.026)), Vector(( 0.000, -0.108, -0.022)), 0.021),
        (Vector((ft.x + 0.048 + 0.150 * 0.90, ft.y - 0.04 - 0.240 * 0.90, 0.024)), Vector(( 0.048, -0.080, -0.020)), 0.018),
        (Vector((ft.x,                        ft.y + 0.20,                0.024)), Vector(( 0.000,  0.082, -0.020)), 0.017),
    ]:
        c1 = c0 + cdir * 0.55 + Vector((0, 0, 0.018))
        c2 = Vector((c0.x + cdir.x, c0.y + cdir.y, 0.003))
        sc_ft.add_loft([c0, c1, c2], [(cr*0.72, cr*1.15), (cr*0.45, cr*0.78), (0.002, 0.003)], segs=10, subdiv=2, sym=True)
    mft = bpy.data.meshes.new(f"{NAME}_FootTalons_Mesh")
    bmesh.ops.recalc_face_normals(sc_ft.bm, faces=sc_ft.bm.faces)
    sc_ft.bm.to_mesh(mft); sc_ft.bm.free()
    foot_talons = bpy.data.objects.new(f"{NAME}_FootTalons", mft); link_to_collection(foot_talons, col); set_smooth(foot_talons)

    sc_wt = BMeshSculptor()
    wr = J["w_wr"]
    w0 = wr + Vector((0.02, -0.09, 0.08))
    w1 = wr + Vector((0.00, -0.22, 0.15))
    w2 = wr + Vector((-0.05, -0.32, 0.06))
    sc_wt.add_loft([w0, w1, w2], [(0.020, 0.028), (0.014, 0.020), (0.003, 0.004)], segs=10, subdiv=2, sym=True)
    mwt = bpy.data.meshes.new(f"{NAME}_WingTalons_Mesh")
    bmesh.ops.recalc_face_normals(sc_wt.bm, faces=sc_wt.bm.faces)
    sc_wt.bm.to_mesh(mwt); sc_wt.bm.free()
    wing_talons = bpy.data.objects.new(f"{NAME}_WingTalons", mwt); link_to_collection(wing_talons, col); set_smooth(wing_talons)

    return eyes, t_up, t_lo, tongue, slime, slime_u, foot_talons, wing_talons


# ==============================================================================
# AAA FILM-VFX DRAGON SHADERS (2K BAKE + BROKEN WET SPEC + EMBER SSS WINGS!)
# ==============================================================================
def build_materials(lp_obj, eyes, t_up, t_lo, tongue, slime, foot_talons, wing_talons, ao_img, norm_img):
    mat = bpy.data.materials.new(f"{NAME}_WyvernMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1650, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1280, 300)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Body Charred Ash-Obsidian Dragon Hide + Mottling
    body_r = nt.nodes.new('ShaderNodeValToRGB'); body_r.location = (-920, 380)
    cr = body_r.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.006, 0.005, 0.007, 1.0)
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.088, 0.074, 0.068, 1.0)
    e1 = cr.elements.new(0.56); e1.color = (0.035, 0.026, 0.026, 1.0)
    nt.links.new(ao.outputs['Color'], body_r.inputs['Fac'])

    # Wing Membrane Deep Translucent Crimson-Ember Color where |X| > 0.42
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1380, 620)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    abs_x = nt.nodes.new('ShaderNodeMath'); abs_x.operation = 'ABSOLUTE'; abs_x.location = (-1180, 620)
    nt.links.new(sep.outputs['X'], abs_x.inputs[0])
    w_mask = nt.nodes.new('ShaderNodeMapRange'); w_mask.clamp = True; w_mask.location = (-960, 620)
    w_mask.inputs['From Min'].default_value = 0.44; w_mask.inputs['From Max'].default_value = 0.86
    nt.links.new(abs_x.outputs['Value'], w_mask.inputs['Value'])

    wing_r = nt.nodes.new('ShaderNodeValToRGB'); wing_r.location = (-920, 140)
    wing_r.color_ramp.elements[0].position = 0.22; wing_r.color_ramp.elements[0].color = (0.030, 0.004, 0.004, 1.0)
    wing_r.color_ramp.elements[1].position = 0.90; wing_r.color_ramp.elements[1].color = (0.240, 0.032, 0.018, 1.0)
    nt.links.new(ao.outputs['Color'], wing_r.inputs['Fac'])

    _, mfac, ca, cb, cout = new_mix_rgb(nt, 'MIX', factor=0.5, loc=(-520, 380))
    nt.links.new(w_mask.outputs['Result'], mfac)
    nt.links.new(body_r.outputs['Color'], ca)
    nt.links.new(wing_r.outputs['Color'], cb)
    nt.links.new(cout, bsdf.inputs['Base Color'])

    # BROKEN WET SPECULARITY (Patchy oily reptilian sheen across scales & wings!)
    wet_n = nt.nodes.new('ShaderNodeTexNoise'); wet_n.inputs['Scale'].default_value = 14.0; wet_n.inputs['Detail'].default_value = 8.0
    wet_n.location = (-1280, 40)
    nt.links.new(tc.outputs['Object'], wet_n.inputs['Vector'])
    _, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.68, loc=(-920, 40))
    nt.links.new(ao.outputs['Color'], r1)
    nt.links.new(wet_n.outputs['Fac'], r2)

    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 80)
    rr.color_ramp.elements[0].position = 0.16; rr.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1.0)
    rr.color_ramp.elements[1].position = 0.66; rr.color_ramp.elements[1].color = (0.54, 0.54, 0.54, 1.0)
    nt.links.new(rout, rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Coat Weight'].default_value = 0.52
    bsdf.inputs['Coat Roughness'].default_value = 0.10
    bsdf.inputs['Subsurface Weight'].default_value = 0.36
    bsdf.inputs['Subsurface Scale'].default_value = 0.026
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.14, 0.04)

    # Subtle glowing volcanic ember veins pulsing inside deep scale crevices & throat!
    ao_em = nt.nodes.new('ShaderNodeValToRGB'); ao_em.location = (-920, -240)
    ao_em.color_ramp.elements[0].position = 0.08; ao_em.color_ramp.elements[0].color = (0.75, 0.75, 0.75, 1)
    ao_em.color_ramp.elements[1].position = 0.24; ao_em.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1)
    nt.links.new(ao.outputs['Color'], ao_em.inputs['Fac'])
    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "EmberPulse"; pulse.outputs[0].default_value = 2.4
    pulse.location = (-660, -340)
    mul_e = nt.nodes.new('ShaderNodeMath'); mul_e.operation = 'MULTIPLY'; mul_e.location = (-360, -240)
    nt.links.new(ao_em.outputs['Color'], mul_e.inputs[0])
    nt.links.new(pulse.outputs[0], mul_e.inputs[1])
    bsdf.inputs['Emission Color'].default_value = (1.0, 0.22, 0.02, 1.0)
    nt.links.new(mul_e.outputs['Value'], bsdf.inputs['Emission Strength'])

    # 2048px Normal Map + RIDGED_MULTIFRACTAL Dragon Scale Micro-Grain!
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1280, -560)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.40; nmap.location = (-920, -560)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    ridged = nt.nodes.new('ShaderNodeTexNoise'); ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 72.0; ridged.inputs['Detail'].default_value = 9.0
    ridged.location = (-920, -760)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.38; bump.inputs['Distance'].default_value = 0.005
    bump.location = (-460, -600)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(nmap.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # Blazing Amber-Orange Dragon Eyes
    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    _, ebsdf, _ = get_bsdf(emat)
    ebsdf.inputs['Base Color'].default_value = (0.04, 0.01, 0.0, 1.0)
    ebsdf.inputs['Emission Color'].default_value = (1.0, 0.36, 0.02, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 11.0
    eyes.data.materials.clear(); eyes.data.materials.append(emat)

    # Ivory Dragon Fangs
    tmat = bpy.data.materials.new(f"{NAME}_TeethMat")
    _, tbsdf, _ = get_bsdf(tmat)
    tbsdf.inputs['Base Color'].default_value = (0.82, 0.76, 0.60, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.14
    tbsdf.inputs['Coat Weight'].default_value = 0.75
    for o in (t_up, t_lo):
        o.data.materials.clear(); o.data.materials.append(tmat)

    # Wet Crimson Dragon Tongue
    tgmat = bpy.data.materials.new(f"{NAME}_TongueMat")
    _, tgbsdf, _ = get_bsdf(tgmat)
    tgbsdf.inputs['Base Color'].default_value = (0.18, 0.02, 0.02, 1.0)
    tgbsdf.inputs['Roughness'].default_value = 0.06
    tgbsdf.inputs['Coat Weight'].default_value = 1.0
    tgbsdf.inputs['Subsurface Weight'].default_value = 0.45
    tongue.data.materials.clear(); tongue.data.materials.append(tgmat)

    # Transparent Glossy Ember-Saliva Strands
    smat = bpy.data.materials.new(f"{NAME}_EmberSlimeMat")
    _, sbsdf, _ = get_bsdf(smat)
    sbsdf.inputs['Base Color'].default_value = (0.95, 0.88, 0.78, 1.0)
    sbsdf.inputs['Roughness'].default_value = 0.02
    sbsdf.inputs['IOR'].default_value = 1.38
    sbsdf.inputs['Transmission Weight'].default_value = 0.92
    sbsdf.inputs['Coat Weight'].default_value = 1.0
    sbsdf.inputs['Emission Color'].default_value = (1.0, 0.30, 0.02, 1.0)
    sbsdf.inputs['Emission Strength'].default_value = 0.85
    slime.data.materials.clear(); slime.data.materials.append(smat)

    # Glossy Blackened Obsidian Raptor Foot & Wing Talons
    clmat = bpy.data.materials.new(f"{NAME}_TalonsMat")
    _, clbsdf, _ = get_bsdf(clmat)
    clbsdf.inputs['Base Color'].default_value = (0.022, 0.015, 0.014, 1.0)
    clbsdf.inputs['Roughness'].default_value = 0.14
    clbsdf.inputs['Coat Weight'].default_value = 0.90
    clbsdf.inputs['Coat Roughness'].default_value = 0.04
    for o in (foot_talons, wing_talons):
        o.data.materials.clear(); o.data.materials.append(clmat)


# ==============================================================================
# ARMATURE, ELASTIC SLIME SKINNING, FIERY THROAT LIGHT & 'Boss_Wyvern_WingRoar'
# ==============================================================================
def build_rig_and_animate(lp_obj, eyes, t_up, t_lo, tongue, slime, slime_u, foot_talons, wing_talons, J, col):
    log(NAME, "Building AAA Wyvern Armature & baking 'Boss_Wyvern_WingRoar' animation...")
    arm_data = bpy.data.armatures.new(f"{NAME}_Armature")
    arm_obj = bpy.data.objects.new(f"{NAME}_Rig", arm_data)
    arm_obj.show_in_front = True
    link_to_collection(arm_obj, col)

    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name); b.head = head; b.tail = tail
        if parent:
            b.parent = parent; b.use_connect = connect
        return b

    b_pel = add_bone("Pelvis",  J["pelvis"],    J["chest"])
    b_ch  = add_bone("Chest",   J["chest"],     J["neck_1"],    b_pel, True)
    b_n1  = add_bone("Neck_01", J["neck_1"],    J["neck_2"],    b_ch,  True)
    b_n2  = add_bone("Neck_02", J["neck_2"],    J["head_base"], b_n1,  True)
    b_hd  = add_bone("Head",    J["head_base"], J["snout_tip"], b_n2,  True)
    add_bone("Jaw",             J["jaw_hinge"], J["jaw_tip"],   b_hd,  False)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        bw1 = add_bone(f"Wing_Upper.{side}", M(J["w_sh"]), M(J["w_el"]),   b_ch, False)
        bw2 = add_bone(f"Wing_Fore.{side}",  M(J["w_el"]), M(J["w_wr"]),   bw1,  True)
        add_bone(f"Wing_Tip1.{side}",        M(J["w_wr"]), M(J["w_tip1"]), bw2,  False)
        add_bone(f"Wing_Tip2.{side}",        M(J["w_wr"]), M(J["w_tip2"]), bw2,  False)
        add_bone(f"Wing_Tip3.{side}",        M(J["w_wr"]), M(J["w_tip3"]), bw2,  False)

        bt = add_bone(f"Thigh.{side}", M(J["hip_L"]),  M(J["knee_L"]), b_pel, False)
        bs = add_bone(f"Shin.{side}",  M(J["knee_L"]), M(J["hock_L"]), bt,    True)
        bh = add_bone(f"Hock.{side}",  M(J["hock_L"]), M(J["foot_L"]), bs,    True)
        add_bone(f"Foot.{side}",       M(J["foot_L"]), M(J["toe_L"]),  bh,    True)

    prev = b_pel
    for i in range(len(J["tail"]) - 1):
        prev = add_bone(f"Tail_0{i+1}", J["tail"][i], J["tail"][i+1], prev, i > 0)

    bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)

    bind_rigid_object(eyes,   arm_obj, "Head")
    bind_rigid_object(t_up,   arm_obj, "Head")
    bind_rigid_object(t_lo,   arm_obj, "Jaw")
    bind_rigid_object(tongue, arm_obj, "Jaw")

    # Elastic graduated Head <-> Jaw skinning on Ember-Saliva Strands (stretches when dragon roars!)
    select_only(slime)
    slime.vertex_groups.clear()
    vg_h = slime.vertex_groups.new(name="Head")
    vg_j = slime.vertex_groups.new(name="Jaw")
    for vi, u in enumerate(slime_u):
        if vi < len(slime.data.vertices):
            vg_h.add([vi], 1.0 - u, 'REPLACE')
            vg_j.add([vi], u,       'REPLACE')
    am_sl = slime.modifiers.new("Armature", 'ARMATURE'); am_sl.object = arm_obj
    slime.parent = arm_obj

    # Side-aware binding for Foot Talons & Wing-Thumb Talons!
    for obj_s, base_b in ((foot_talons, "Foot"), (wing_talons, "Wing_Fore")):
        select_only(obj_s)
        obj_s.vertex_groups.clear()
        vgL = obj_s.vertex_groups.new(name=f"{base_b}.L")
        vgR = obj_s.vertex_groups.new(name=f"{base_b}.R")
        for v in obj_s.data.vertices:
            (vgL if v.co.x >= 0.0 else vgR).add([v.index], 1.0, 'REPLACE')
        am_s = obj_s.modifiers.new("Armature", 'ARMATURE'); am_s.object = arm_obj
        obj_s.parent = arm_obj

    # REAL Fiery Orange Point Light inside the Dragon's Roaring Mouth!
    pl_d = bpy.data.lights.new("DragonFireThroat_Light", type='POINT')
    pl_d.color = (1.0, 0.30, 0.03)
    pl_d.energy = 45.0
    pl_d.shadow_soft_size = 0.06
    pl_o = bpy.data.objects.new("DragonFireThroat_Light", pl_d)
    link_to_collection(pl_o, col)
    pl_o.parent = arm_obj; pl_o.parent_type = 'BONE'; pl_o.parent_bone = "Head"
    pl_o.location = Vector((0.0, 0.14, -0.05))

    # ---- ANIMATE 'Boss_Wyvern_WingRoar' ----
    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='POSE')
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = 'XYZ'

    def set_rot(n, rx, ry, rz, f):
        if n in pb:
            pb[n].rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
            pb[n].keyframe_insert(data_path="rotation_euler", frame=f)

    def set_loc(n, x, y, z, f):
        if n in pb:
            pb[n].location = (x, y, z)
            pb[n].keyframe_insert(data_path="location", frame=f)

    mat = bpy.data.materials.get(f"{NAME}_WyvernMat")
    pulse_node = mat.node_tree.nodes.get("EmberPulse") if mat else None

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        roar = smooth_pulse(t, center=0.60, width=0.25)
        flap = math.sin(2.0 * th)

        if pulse_node:
            pulse_node.outputs[0].default_value = 1.6 + 1.8 * br + 8.5 * roar
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        pl_d.energy = 30.0 + 25.0 * br + 120.0 * roar
        pl_d.keyframe_insert(data_path="energy", frame=f)

        set_loc("Pelvis", 0.02 * math.sin(th), -0.02 * roar, -0.03 * br + 0.06 * roar, f)
        set_rot("Pelvis",  4.0 * br - 10.0 * roar, 0.0, 4.0 * math.sin(th), f)
        set_rot("Chest",   5.0 * br - 12.0 * roar, 0.0, 5.0 * math.sin(th - 0.4), f)

        set_rot("Neck_01",  6.0 * br - 14.0 * roar, 0.0, -7.0 * math.sin(th - 0.4), f)
        set_rot("Neck_02", -5.0 * br - 12.0 * roar, 0.0, -6.0 * math.sin(th - 0.8), f)
        set_rot("Head",     4.0 * br - 16.0 * roar, 4.0 * math.sin(th), -8.0 * math.sin(th - 1.1), f)
        set_rot("Jaw",      4.0 + 5.0 * br + 34.0 * roar, 0.0, 0.0, f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            w_lift = 14.0 * flap + 18.0 * roar
            w_lag  = 16.0 * math.sin(2.0 * th - 0.55) + 14.0 * roar
            w_tip  = 16.0 * math.sin(2.0 * th - 1.05) + 10.0 * roar
            set_rot(f"Wing_Upper.{side}", -6.0 * roar,  sgn * (-w_lift * 0.55), -sgn * (14.0 * roar + 8.0 * flap), f)
            set_rot(f"Wing_Fore.{side}",   0.0,         sgn * (-w_lag * 0.45),  -sgn * (12.0 * roar + 6.0 * flap), f)
            set_rot(f"Wing_Tip1.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.55), f)
            set_rot(f"Wing_Tip2.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.45), f)
            set_rot(f"Wing_Tip3.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.35), f)

            kf = 5.0 * br - 8.0 * roar
            set_rot(f"Thigh.{side}", -kf,       0.0, 0.0, f)
            set_rot(f"Shin.{side}",   kf * 1.4, 0.0, 0.0, f)
            set_rot(f"Hock.{side}",  -kf * 0.4, 0.0, 0.0, f)

        for i in range(1, 6):
            lag = i * 0.55
            set_rot(f"Tail_0{i}", (6.0 + i*2.5) * math.sin(2.0*th - lag), 0.0, (9.0 + i*3.5) * math.sin(th - lag), f)

    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Boss_Wyvern_WingRoar"
    return arm_obj


def main():
    t0 = time.time()
    reset_scene(exposure=0.25)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_wyvern_mesh(J, col_c)
    eyes, t_up, t_lo, tongue, slime, slime_u, f_tal, w_tal = create_wyvern_vfx_accessories(J, col_c)

    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0140, bake_res=2048, ao_samples=24, norm_samples=12)
    build_materials(lp, eyes, t_up, t_lo, tongue, slime, f_tal, w_tal, ao, norm)
    arm = build_rig_and_animate(lp, eyes, t_up, t_lo, tongue, slime, slime_u, f_tal, w_tal, J, col_c)

    create_dark_arena_floor(col_s, radius=8.5, tint=(0.016, 0.012, 0.012), puddle_wetness=0.68)
    setup_boss_lights(
        col_s, target=(0, 0, 1.35),
        key_col=(1.0, 0.92, 0.84),
        rim1_col=(1.0, 0.28, 0.06),   # Fiery ember backlight illuminating crimson SSS wings!
        rim2_col=(0.55, 0.78, 1.0),
        bg_col=(0.007, 0.005, 0.007),
        dist_scale=1.55
    )

    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes, t_up, t_lo, tongue, slime, f_tal, w_tal], OUT_DIR, col_s,
        cam_target=(0.0, 0.0, 1.25), cam_dist=5.45, cam_z=1.72, cam_base_ang=22.0, cam_lens=40.0,
        hero_frame=72,
        closeup_cam=((0.56, -2.02, 2.10), (0.0, -0.62, 1.92), 56.0, 12),
        still_samples=44, still_res=960
    )
    log(NAME, f"AAA EDITION COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
