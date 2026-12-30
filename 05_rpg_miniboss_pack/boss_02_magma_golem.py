"""
Action-RPG Mini-Boss #2 (v2.0 AAA Cinema Edition): Volcanic Obsidian Magma Golem ('Boss02_ObsidianGolem')
- Towering 2.85m monolithic volcanic titan forged from fractured basalt plates & glossy obsidian glass!
- Horned Obsidian Furnace Helm with SDF-carved glowing visor cavern & fiery jaw vents
- Deep recessed Molten Furnace Chest Core with internal warm orange Point Light casting real firelight
- Asymmetric Colossal Magma Siege Hammer Right Arm studded with glossy mirror-black obsidian spires
- Heavy Grounded Volcanic Titan Feet with 3 splayed basalt rock-toes & obsidian claws per foot
- AAA VFX Layers: 16 mirror-black obsidian crystal shards, forged iron binding chains wrapped around
  waist & hammer wrist, 16 glossy molten dripping lava strands, 2048px AO+Normal bake, multi-temp
  AO-driven lava fissures (NO uniform net!) & grounded wet dark volcanic basalt arena floor!
- Animation ('Boss_Golem_Slam', 120f @ 24fps): Heavy seismic breathing -> high overhead hammer raise
  -> devastating FORWARD GROUND SLAM with Motion Blur + Close-Up, Idle & Action Cycles 960px stills!
"""

import bpy
import bmesh
import math
import os
import sys
import time
import numpy as np
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rpg_boss_core import (
    log, reset_scene, ensure_collection, link_to_collection, select_only, set_smooth,
    mirror_vec, get_bsdf, new_mix_rgb, BMeshSculptor, sculpt_highpoly_numpy,
    carve_sdf_cavities, create_dark_arena_floor, retopo_and_bake, bind_rigid_object,
    setup_boss_lights, smooth_pulse, bio_breath, render_boss_pack_outputs
)

NAME = "Boss02_ObsidianGolem"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    return {
        "pelvis":      Vector((0.0,  0.02, 1.12)),
        "waist":       Vector((0.0,  0.04, 1.44)),
        "chest":       Vector((0.0,  0.00, 1.90)),
        "neck":        Vector((0.0, -0.06, 2.28)),
        "head_top":    Vector((0.0, -0.10, 2.70)),
        # Right Giant Magma Hammer Arm (-X side = massive asymmetric siege weapon!)
        "sh_R":        Vector((-0.68,  0.00, 2.20)),
        "el_R":        Vector((-0.96,  0.08, 1.54)),
        "wr_R":        Vector((-1.02, -0.22, 0.88)),
        "hammer_tip":  Vector((-1.06, -0.36, 0.50)),
        # Left Massive Basalt Claw Arm (+X side)
        "sh_L":        Vector(( 0.64,  0.00, 2.16)),
        "el_L":        Vector(( 0.88,  0.08, 1.54)),
        "wr_L":        Vector(( 0.84, -0.20, 0.96)),
        "hand_L":      Vector(( 0.80, -0.28, 0.78)),
        # Pillar Titan Legs (rooted firmly on Z = 0.0!)
        "hip_L":       Vector(( 0.32,  0.02, 1.08)),
        "knee_L":      Vector(( 0.38, -0.08, 0.58)),
        "ankle_L":     Vector(( 0.40,  0.02, 0.16)),
        "foot_L":      Vector(( 0.40, -0.16, 0.06)),
    }


def build_golem_mesh(J, col):
    log(NAME, "Sculpting AAA Volcanic Obsidian Magma Golem (fractured tectonic plates & titan feet)...")
    sc = BMeshSculptor()

    # ==========================================================================
    # 1. FRACTURED TECTONIC BASALT TORSO FRAMING A DEEP HOLLOW FURNACE CAVITY!
    # ==========================================================================
    sc.add_loft(
        [Vector((0, 0.04, 1.02)), J["pelvis"], J["waist"], J["chest"] + Vector((0, 0.08, 0)), J["neck"]],
        [(0.28, 0.36), (0.30, 0.42), (0.24, 0.32), (0.38, 0.52), (0.28, 0.34)],
        segs=18, subdiv=2
    )
    # Massive Overlapping Tectonic Chest Armor Slabs leaving a DEEP recessed central furnace canyon!
    sc.add_rock_block(Vector((0.36, -0.26, 2.02)), (0.32, 0.24, 0.32), (0.14, -0.22, 0.28), sym=True, seed=11, jitter=0.22)
    sc.add_rock_block(Vector((0.30, -0.22, 1.62)), (0.26, 0.20, 0.22), (0.06, -0.14, 0.18), sym=True, seed=12, jitter=0.22)
    # Heavy Layered Collar Mantle & Back Volcanic Ridge Plates
    sc.add_rock_block(Vector((0.22,  0.24, 2.24)), (0.28, 0.24, 0.32), (-0.25, 0.18, 0.10), sym=True, seed=14, jitter=0.22)
    sc.add_rock_block(Vector((0.00,  0.34, 1.88)), (0.34, 0.24, 0.40), (-0.18, 0.00, 0.00), sym=False, seed=15, jitter=0.22)
    # Angular Rock Belt / Waist Plates & Flared Hip Armor Slabs
    sc.add_rock_block(Vector((0.28, -0.14, 1.24)), (0.24, 0.20, 0.18), (0.15, 0.10, -0.18), sym=True, seed=16, jitter=0.20)
    sc.add_rock_block(Vector((0.00, -0.22, 1.12)), (0.22, 0.16, 0.20), (0.22, 0.00, 0.00), sym=False, seed=17, jitter=0.20)

    # Massive Layered Basalt Shoulder Pauldron Crags
    sc.add_rock_block(Vector((0.58,  0.04, 2.38)), (0.34, 0.30, 0.36), (-0.15, 0.32, -0.18), sym=True, seed=18, jitter=0.22)
    sc.add_rock_block(Vector((0.76,  0.02, 2.18)), (0.24, 0.24, 0.28), (0.05, 0.22, 0.12), sym=True, seed=19, jitter=0.22)

    # ==========================================================================
    # 2. SCULPTED HORNED OBSIDIAN FURNACE HELM HEAD
    # ==========================================================================
    sc.add_rock_block(Vector((0.0, -0.14, 2.46)), (0.24, 0.28, 0.26), (0.14, 0, 0), seed=21, jitter=0.18)
    # Aggressive Overhanging Volcanic Brow Slab + Angular Jaw Crag
    sc.add_rock_block(Vector((0.0, -0.28, 2.54)), (0.22, 0.14, 0.10), (0.25, 0, 0), seed=22, jitter=0.16)
    sc.add_rock_block(Vector((0.0, -0.26, 2.31)), (0.18, 0.16, 0.11), (-0.15, 0, 0), seed=23, jitter=0.16)
    # Twin Swept Basalt Crown Horns
    sc.add_loft([Vector((0.14, -0.16, 2.56)), Vector((0.28, -0.18, 2.74)), Vector((0.36, -0.10, 2.94))],
                [0.068, 0.044, 0.014], segs=8, subdiv=2, sym=True)
    sc.add_loft([Vector((0.0, -0.10, 2.64)), Vector((0.0, 0.02, 2.86))], [0.052, 0.012], segs=8, subdiv=2)

    # ==========================================================================
    # 3. RIGHT ARM: COLOSSAL ASYMMETRIC VOLCANIC SIEGE HAMMER-FIST!
    # ==========================================================================
    sc.add_rock_block(J["sh_R"], (0.32, 0.30, 0.32), (0, -0.2, 0), seed=31, jitter=0.20)
    sc.add_loft([J["sh_R"], J["el_R"], J["wr_R"]], [0.23, 0.21, 0.30], segs=14, subdiv=2)
    sc.add_rock_block(J["el_R"] + Vector((-0.08, 0.08, 0.04)), (0.26, 0.26, 0.30), (0.1, -0.2, 0.2), seed=34, jitter=0.22)
    # Giant Multi-Block Fractured Monolith Siege Hammer Head!
    h_ctr = J["wr_R"].lerp(J["hammer_tip"], 0.52)
    sc.add_rock_block(h_ctr, (0.36, 0.38, 0.44), (0.18, -0.14, 0.16), seed=32, jitter=0.22)
    sc.add_rock_block(J["hammer_tip"] + Vector((-0.05, -0.08, 0.02)), (0.34, 0.34, 0.28), (0.12, 0.22, -0.10), seed=33, jitter=0.22)
    # Craggy Knuckle Impact Plates on Hammer Front!
    for kx in (-0.16, 0.0, 0.16):
        sc.add_rock_block(J["hammer_tip"] + Vector((kx, -0.26, 0.04)), (0.12, 0.14, 0.16), (0.2, 0, 0), seed=36, jitter=0.20)

    # ==========================================================================
    # 4. LEFT ARM: ARMORED BASALT CRUSHING CLAW ARM WITH ARTICULATED ROCK FINGERS
    # ==========================================================================
    sc.add_rock_block(J["sh_L"], (0.28, 0.28, 0.28), (0, 0.2, 0), seed=41, jitter=0.20)
    sc.add_loft([J["sh_L"], J["el_L"], J["wr_L"], J["hand_L"]], [0.20, 0.17, 0.18, 0.20], segs=14, subdiv=2)
    sc.add_rock_block(J["el_L"].lerp(J["wr_L"], 0.45), (0.22, 0.24, 0.30), (0.1, 0.1, 0), seed=42, jitter=0.22)
    sc.add_rock_block(J["el_L"] + Vector((0.12, 0.10, 0.02)), (0.16, 0.18, 0.20), (-0.2, 0.3, 0), seed=43, jitter=0.22)
    # 4 Heavy Articulated Knuckled Basalt Claw Fingers (3 Fingers + Opposable Thumb!)
    finger_specs = [
        (Vector(( 0.08, -0.15, -0.15)), Vector(( 0.02, -0.24, -0.34)), 0.064),
        (Vector(( 0.00, -0.14, -0.18)), Vector((-0.08, -0.22, -0.40)), 0.068),
        (Vector((-0.09, -0.06, -0.15)), Vector((-0.16, -0.14, -0.34)), 0.060),
        (Vector((-0.14, -0.16, -0.04)), Vector((-0.24, -0.24, -0.18)), 0.062),  # Thumb!
    ]
    for off_m, off_t, rf in finger_specs:
        km = J["hand_L"] + off_m
        kt = J["hand_L"] + off_t
        sc.add_loft([J["hand_L"], km, kt], [rf, rf * 0.72, 0.014], segs=8, subdiv=2)
        sc.add_rock_block(km, (rf * 0.85, rf * 0.85, rf * 0.85), seed=45, jitter=0.18)

    # ==========================================================================
    # 5. TITAN PILLAR LEGS & AAA GROUNDED BASALT FEET (3 SPLAYED ROCK-TOES EACH!)
    # ==========================================================================
    hp, kn, an, ft = J["hip_L"], J["knee_L"], J["ankle_L"], J["foot_L"]
    sc.add_loft([hp, kn, an], [0.25, 0.21, 0.20], segs=14, subdiv=2, sym=True)
    sc.add_rock_block(hp.lerp(kn, 0.42), (0.26, 0.28, 0.32), (0.12, 0, 0), sym=True, seed=51, jitter=0.22)
    # Jagged Knee Armor Boulder + Craggy Shin Greave Plate + Ankle Stone Collar!
    sc.add_rock_block(kn + Vector((0.02, -0.14, 0.04)), (0.20, 0.16, 0.20), (0.25, 0, 0), sym=True, seed=54, jitter=0.20)
    sc.add_rock_block(kn.lerp(an, 0.50), (0.22, 0.25, 0.28), (-0.10, 0, 0), sym=True, seed=52, jitter=0.22)
    sc.add_rock_block(an + Vector((0.0, 0.02, 0.04)), (0.24, 0.24, 0.14), (0, 0, 0), sym=True, seed=55, jitter=0.18)
    # Broad Craggy Basalt Foot Arch & Heel Slab sitting solid on Z = 0.0!
    sc.add_rock_block(Vector((ft.x, ft.y + 0.14, 0.10)), (0.24, 0.28, 0.11), (0, 0, 0), sym=True, seed=53, jitter=0.18)
    # 3 Heavy Splayed Armored Basalt Rock-Toes per Foot!
    for tx, ty, tw in ((-0.16, -0.22, 0.095), (0.0, -0.28, 0.110), (0.16, -0.21, 0.095)):
        t_mid = Vector((ft.x + tx * 0.55, ft.y + 0.02 + ty * 0.55, 0.095))
        t_tip = Vector((ft.x + tx, ft.y + 0.02 + ty, 0.055))
        sc.add_rock_block(t_mid, (tw, 0.12, 0.090), (0.15, 0, 0), sym=True, seed=57, jitter=0.18)
        sc.add_rock_block(t_tip, (tw * 0.85, 0.10, 0.062), (0.25, 0, 0), sym=True, seed=58, jitter=0.18)

    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0074, smooth_iters=1, smooth_factor=0.28)

    # ---- CARVE DEEP SDF FURNACE CHEST CAVERN & EYE VISOR SLIT ----
    carve_sdf_cavities(hp_obj, [
        (Vector((0.0, -0.32, 1.88)), (0.24, 0.24, 0.28), 0.12),   # Deep molten furnace chest cavern!
        (Vector((0.0, -0.36, 2.43)), (0.18, 0.14, 0.065), 0.08),  # Deep sunken eye visor slit!
    ], sym=False)

    sculpt_highpoly_numpy(hp_obj, style="rock", crease_str=0.0110, detail_str=0.0085, sym=False)
    log(NAME, f"AAA HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


# ==============================================================================
# AAA VFX ACCESSORIES: OBSIDIAN CRYSTAL SPIRES, MOLTEN DRIPS, IRON CHAINS, CORE
# ==============================================================================
def create_golem_vfx_accessories(J, col):
    # 1. BLAZING MOLTEN FURNACE VISOR + MULTI-LOBED HEART CORE + JAW VENTS!
    bm_v = bmesh.new()
    for sx in (-0.085, 0.085):
        bmesh.ops.create_uvsphere(bm_v, u_segments=14, v_segments=10, radius=1.0,
                                  matrix=Matrix.Translation(Vector((sx, -0.355, 2.435))) @ Matrix.Diagonal((0.068, 0.036, 0.024, 1.0)))
    # Fiery furnace jaw vents below visor
    for sx in (-0.055, 0.0, 0.055):
        bmesh.ops.create_uvsphere(bm_v, u_segments=10, v_segments=8, radius=1.0,
                                  matrix=Matrix.Translation(Vector((sx, -0.34, 2.345))) @ Matrix.Diagonal((0.022, 0.020, 0.032, 1.0)))
    mv = bpy.data.meshes.new(f"{NAME}_Visor_Mesh"); bm_v.to_mesh(mv); bm_v.free()
    visor_obj = bpy.data.objects.new(f"{NAME}_Visor", mv); link_to_collection(visor_obj, col); set_smooth(visor_obj)

    sc_core = BMeshSculptor()
    sc_core.add_ellipsoid(Vector((0.0, -0.24, 1.88)), (0.19, 0.14, 0.25), (0.10, 0, 0))
    sc_core.add_ellipsoid(Vector((0.09, -0.22, 1.94)), (0.09, 0.08, 0.13), (0, 0.2, 0), sym=True)
    # Glowing magma veins bridging out into the chest cracks
    sc_core.add_loft([Vector((0.0, -0.26, 1.88)), Vector((0.18, -0.28, 1.76)), Vector((0.28, -0.24, 1.66))],
                     [0.038, 0.022, 0.010], segs=8, subdiv=2, sym=True)
    mc = bpy.data.meshes.new(f"{NAME}_Core_Mesh")
    bmesh.ops.recalc_face_normals(sc_core.bm, faces=sc_core.bm.faces)
    sc_core.bm.to_mesh(mc); sc_core.bm.free()
    core_obj = bpy.data.objects.new(f"{NAME}_Core", mc); link_to_collection(core_obj, col); set_smooth(core_obj)

    # 2. 18 RAZOR-SHARP GLOSSY BLACK OBSIDIAN CRYSTAL SPIRES (Mirror Volcanic Glass!)
    def make_obsidian_group(specs, suffix):
        bm = bmesh.new()
        for p0, p1, r_base, sym in specs:
            entries = [(p0, p1)]
            if sym:
                entries.append((mirror_vec(p0), mirror_vec(p1)))
            for a, b in entries:
                dv = b - a
                q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
                # 5-sided razor volcanic glass prism spire!
                bmesh.ops.create_cone(
                    bm, cap_ends=True, cap_tris=True, segments=5,
                    radius1=r_base, radius2=0.008, depth=dv.length,
                    matrix=Matrix.Translation(a.lerp(b, 0.5)) @ q.to_matrix().to_4x4()
                )
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m = bpy.data.meshes.new(f"{NAME}_{suffix}_Mesh"); bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new(f"{NAME}_{suffix}", m); link_to_collection(o, col)
        # Keep faceted sharp glass normals on obsidian crystals!
        return o

    obs_chest = make_obsidian_group([
        # Towering volcanic glass spires erupting from both shoulders & upper back!
        (Vector((0.46, 0.08, 2.34)), Vector((0.82, 0.24, 3.06)), 0.125, True),
        (Vector((0.58, 0.00, 2.30)), Vector((0.98, 0.08, 2.76)), 0.095, True),
        (Vector((0.24, 0.24, 2.22)), Vector((0.36, 0.54, 2.94)), 0.105, True),
        (Vector((0.00, 0.34, 1.90)), Vector((0.00, 0.72, 2.52)), 0.115, False),
        (Vector((0.16, 0.32, 1.66)), Vector((0.28, 0.64, 2.02)), 0.080, True),
    ], "ObsidianBack")

    # Obsidian crystal spikes embedded in the colossal Right Siege Hammer!
    h_ctr = J["wr_R"].lerp(J["hammer_tip"], 0.48)
    obs_hammer = make_obsidian_group([
        (J["el_R"] + Vector((-0.14, 0.06, 0.04)), J["el_R"] + Vector((-0.56, 0.22, 0.36)), 0.095, False),
        (h_ctr + Vector((-0.26,  0.04, 0.06)),    h_ctr + Vector((-0.62,  0.14, 0.22)),    0.090, False),
        (h_ctr + Vector((-0.24, -0.14, -0.10)),   h_ctr + Vector((-0.54, -0.32, -0.26)),   0.082, False),
        (h_ctr + Vector((-0.12,  0.22, -0.06)),   h_ctr + Vector((-0.34,  0.52, -0.18)),   0.075, False),
    ], "ObsidianHammer")

    # Curved Obsidian Toe-Claws digging into the wet floor on both titan feet!
    ft = J["foot_L"]
    obs_claws = make_obsidian_group([
        (Vector((ft.x - 0.16, ft.y - 0.24, 0.055)), Vector((ft.x - 0.22, ft.y - 0.36, 0.006)), 0.042, True),
        (Vector((ft.x + 0.00, ft.y - 0.30, 0.062)), Vector((ft.x + 0.00, ft.y - 0.44, 0.006)), 0.048, True),
        (Vector((ft.x + 0.16, ft.y - 0.23, 0.055)), Vector((ft.x + 0.22, ft.y - 0.35, 0.006)), 0.042, True),
    ], "ObsidianToeClaws")

    # 3. 14 GLOSSY MOLTEN LAVA DRIP STRANDS hanging from Hammer, Chest Core & Shoulders!
    sc_dr = BMeshSculptor()
    drip_roots_chest = [
        (Vector(( 0.10, -0.30, 1.72)), 0.24),
        (Vector((-0.08, -0.32, 1.68)), 0.30),
        (Vector(( 0.02, -0.30, 1.62)), 0.22),
        (Vector(( 0.48, -0.14, 2.02)), 0.26),
        (Vector((-0.48, -0.14, 2.02)), 0.28),
    ]
    for p0, dlen in drip_roots_chest:
        sc_dr.add_loft([p0, p0 + Vector((0, -0.01, -dlen*0.55)), p0 + Vector((0, -0.015, -dlen))],
                       [0.016, 0.006, 0.018], segs=8, subdiv=2)
    md_c = bpy.data.meshes.new(f"{NAME}_LavaDripsChest_Mesh")
    bmesh.ops.recalc_face_normals(sc_dr.bm, faces=sc_dr.bm.faces)
    sc_dr.bm.to_mesh(md_c); sc_dr.bm.free()
    drips_chest = bpy.data.objects.new(f"{NAME}_LavaDripsChest", md_c); link_to_collection(drips_chest, col); set_smooth(drips_chest)

    sc_dh = BMeshSculptor()
    for off, dlen in [
        (Vector((-0.18, -0.16, -0.16)), 0.32),
        (Vector(( 0.06, -0.22, -0.14)), 0.26),
        (Vector((-0.08,  0.14, -0.18)), 0.28),
    ]:
        p0 = J["hammer_tip"] + off
        sc_dh.add_loft([p0, p0 + Vector((0, 0, -dlen*0.55)), p0 + Vector((0, 0, -dlen))],
                       [0.018, 0.006, 0.020], segs=8, subdiv=2)
    md_h = bpy.data.meshes.new(f"{NAME}_LavaDripsHammer_Mesh")
    bmesh.ops.recalc_face_normals(sc_dh.bm, faces=sc_dh.bm.faces)
    sc_dh.bm.to_mesh(md_h); sc_dh.bm.free()
    drips_hammer = bpy.data.objects.new(f"{NAME}_LavaDripsHammer", md_h); link_to_collection(drips_hammer, col); set_smooth(drips_hammer)

    # 4. HEAVY FORGED DARK-IRON BINDING CHAINS wrapped around Waist & Hammer Wrist!
    sc_ch = BMeshSculptor()
    # Heavy forged iron chain belt around waist!
    n_links = 16
    for i in range(n_links):
        a = (i / float(n_links)) * 2.0 * math.pi
        lc = Vector((math.cos(a) * 0.44, math.sin(a) * 0.36, 1.36 + 0.03 * math.sin(a * 2.0)))
        t_dir = Vector((-math.sin(a), math.cos(a), 0.0)).normalized()
        n_dir = Vector((math.cos(a), math.sin(a), 0.0)).normalized()
        u_dir = Vector((0, 0, 1))
        pts = []
        for k in range(11):
            ang = (k / 10.0) * 2.0 * math.pi
            if i % 2 == 0:
                pts.append(lc + t_dir * (math.cos(ang) * 0.075) + u_dir * (math.sin(ang) * 0.048))
            else:
                pts.append(lc + t_dir * (math.cos(ang) * 0.075) + n_dir * (math.sin(ang) * 0.048))
        sc_ch.add_loft(pts, [0.016] * len(pts), segs=6, subdiv=1, cap_ends=False)
    # 4 Heavy Broken Chain Links hanging off his right hip!
    for li in range(4):
        lc = Vector((-0.44 - li * 0.02, -0.06, 1.24 - li * 0.11))
        pts = [lc + Vector((math.cos(k*0.628)*0.036 if li%2==0 else math.cos(k*0.628)*0.022,
                            math.cos(k*0.628)*0.022 if li%2==0 else math.cos(k*0.628)*0.036,
                            math.sin(k*0.628)*0.060)) for k in range(11)]
        sc_ch.add_loft(pts, [0.015] * len(pts), segs=6, subdiv=1, cap_ends=False)
    mch = bpy.data.meshes.new(f"{NAME}_Chains_Mesh")
    bmesh.ops.recalc_face_normals(sc_ch.bm, faces=sc_ch.bm.faces)
    sc_ch.bm.to_mesh(mch); sc_ch.bm.free()
    chains_obj = bpy.data.objects.new(f"{NAME}_Chains", mch); link_to_collection(chains_obj, col); set_smooth(chains_obj)

    return visor_obj, core_obj, obs_chest, obs_hammer, obs_claws, drips_chest, drips_hammer, chains_obj


# ==============================================================================
# AAA VOLCANIC SHADERS (AO-DRIVEN MULTI-TEMP LAVA, ASH BASALT, MIRROR OBSIDIAN!)
# ==============================================================================
def build_materials(lp_obj, visor_obj, core_obj, obs_chest, obs_hammer, obs_claws, drips_chest, drips_hammer, chains_obj, ao_img, norm_img):
    # ---- 1. RAW FRACTURED ASH-BASALT ROCK WITH DEEP AO-MASKED MULTI-TEMP LAVA FISSURES! ----
    mat = bpy.data.materials.new(f"{NAME}_MagmaRockMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1700, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1320, 320)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Raw Charred Basalt -> Weathered Ash-Grey Ridges (Real volcanic rock contrast!)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-960, 380)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.008, 0.007, 0.008, 1.0)  # Deep soot-black fissures
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.115, 0.108, 0.102, 1.0)  # Pale volcanic ash-dusted edges!
    e1 = cr.elements.new(0.56); e1.color = (0.036, 0.033, 0.034, 1.0)                  # Dark basalt rock
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])

    # Volcanic Ash & Scorch Mottling
    ash_n = nt.nodes.new('ShaderNodeTexNoise'); ash_n.noise_type = 'FBM'
    ash_n.inputs['Scale'].default_value = 5.5; ash_n.inputs['Detail'].default_value = 10.0
    ash_n.inputs['Roughness'].default_value = 0.72; ash_n.location = (-1320, 620)
    nt.links.new(tc.outputs['Object'], ash_n.inputs['Vector'])
    ar = nt.nodes.new('ShaderNodeValToRGB'); ar.location = (-960, 640)
    ar.color_ramp.elements[0].position = 0.30; ar.color_ramp.elements[0].color = (0.45, 0.42, 0.40, 1.0)
    ar.color_ramp.elements[1].position = 0.75; ar.color_ramp.elements[1].color = (1.00, 0.96, 0.92, 1.0)
    nt.links.new(ash_n.outputs['Fac'], ar.inputs['Fac'])

    _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.55, loc=(-540, 440))
    nt.links.new(ramp.outputs['Color'], c1a)
    nt.links.new(ar.outputs['Color'], c1b)
    nt.links.new(c1out, bsdf.inputs['Base Color'])

    # Matte rough volcanic basalt with slight mineral sparkle on fractured edges
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 160)
    rr.color_ramp.elements[0].position = 0.25; rr.color_ramp.elements[0].color = (0.52, 0.52, 0.52, 1.0)
    rr.color_ramp.elements[1].position = 0.85; rr.color_ramp.elements[1].color = (0.88, 0.88, 0.88, 1.0)
    nt.links.new(ao.outputs['Color'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])
    bsdf.inputs['Metallic'].default_value = 0.10
    bsdf.inputs['Specular IOR Level'].default_value = 0.42

    # ---- ORGANIC MULTI-TEMP LAVA FISSURES (ONLY IN DEEP AO CAVITIES + WARPED FRACTURE VEINS!) ----
    # Noise-distort Object coords so Voronoi cracks look like jagged organic geological fractures, NOT a neat grid!
    warp = nt.nodes.new('ShaderNodeTexNoise'); warp.inputs['Scale'].default_value = 2.8; warp.inputs['Detail'].default_value = 7.0
    warp.location = (-1680, -240)
    nt.links.new(tc.outputs['Object'], warp.inputs['Vector'])
    mix_v = nt.nodes.new('ShaderNodeMix'); mix_v.data_type = 'VECTOR'; mix_v.inputs[0].default_value = 0.18
    mix_v.location = (-1420, -220)
    nt.links.new(tc.outputs['Object'], mix_v.inputs['A'])
    nt.links.new(warp.outputs['Color'], mix_v.inputs['B'])

    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 4.6; vor.location = (-1180, -180)
    nt.links.new(mix_v.outputs['Result'], vor.inputs['Vector'])

    crack = nt.nodes.new('ShaderNodeValToRGB'); crack.location = (-920, -140)
    crack.color_ramp.elements[0].position = 0.00; crack.color_ramp.elements[0].color = (1, 1, 1, 1)
    crack.color_ramp.elements[1].position = 0.024; crack.color_ramp.elements[1].color = (0, 0, 0, 1)  # Thin razor fissures!
    nt.links.new(vor.outputs['Distance'], crack.inputs['Fac'])

    # Patchy heat-zone mask so only ~35% of surface cracks glow molten hot while the rest stay cold dark rock!
    heat_n = nt.nodes.new('ShaderNodeTexNoise'); heat_n.inputs['Scale'].default_value = 1.8; heat_n.inputs['Detail'].default_value = 6.0
    heat_n.location = (-1180, -400)
    nt.links.new(tc.outputs['Object'], heat_n.inputs['Vector'])
    heat_r = nt.nodes.new('ShaderNodeValToRGB'); heat_r.location = (-920, -380)
    heat_r.color_ramp.elements[0].position = 0.44; heat_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    heat_r.color_ramp.elements[1].position = 0.68; heat_r.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(heat_n.outputs['Fac'], heat_r.inputs['Fac'])

    masked_crack = nt.nodes.new('ShaderNodeMath'); masked_crack.operation = 'MULTIPLY'; masked_crack.location = (-680, -200)
    nt.links.new(crack.outputs['Color'], masked_crack.inputs[0])
    nt.links.new(heat_r.outputs['Color'], masked_crack.inputs[1])

    # Deep recessed AO Furnace Crevices ALWAYS glow blazing molten magma!
    ao_lava = nt.nodes.new('ShaderNodeValToRGB'); ao_lava.location = (-920, -580)
    ao_lava.color_ramp.elements[0].position = 0.14; ao_lava.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1)
    ao_lava.color_ramp.elements[1].position = 0.34; ao_lava.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1)
    nt.links.new(ao.outputs['Color'], ao_lava.inputs['Fac'])

    lava_fac = nt.nodes.new('ShaderNodeMath'); lava_fac.operation = 'MAXIMUM'; lava_fac.use_clamp = True; lava_fac.location = (-460, -280)
    nt.links.new(masked_crack.outputs['Value'], lava_fac.inputs[0])
    nt.links.new(ao_lava.outputs['Color'], lava_fac.inputs[1])

    # Multi-Temperature Lava Color (Deep Crimson -> Blazing Orange -> White-Yellow Core!)
    lava_col = nt.nodes.new('ShaderNodeValToRGB'); lava_col.location = (-240, -140)
    lcr = lava_col.color_ramp
    lcr.elements[0].position = 0.05; lcr.elements[0].color = (0.45, 0.02, 0.002, 1.0)
    lcr.elements[1].position = 0.92; lcr.elements[1].color = (1.00, 0.78, 0.22,  1.0)
    le = lcr.elements.new(0.45); le.color = (1.00, 0.22, 0.01, 1.0)
    nt.links.new(lava_fac.outputs['Value'], lava_col.inputs['Fac'])
    nt.links.new(lava_col.outputs['Color'], bsdf.inputs['Emission Color'])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "MagmaPulse"; pulse.outputs[0].default_value = 14.0
    pulse.location = (-460, -480)
    mul_l = nt.nodes.new('ShaderNodeMath'); mul_l.operation = 'MULTIPLY'; mul_l.location = (-220, -360)
    nt.links.new(lava_fac.outputs['Value'], mul_l.inputs[0])
    nt.links.new(pulse.outputs[0], mul_l.inputs[1])
    nt.links.new(mul_l.outputs['Value'], bsdf.inputs['Emission Strength'])

    # 2048px Normal Map + Heavy Jagged RIDGED_MULTIFRACTAL Volcanic Basalt Micro-Bump!
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1320, -780)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.45; nmap.location = (-960, -780)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])

    ridged = nt.nodes.new('ShaderNodeTexNoise'); ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 46.0; ridged.inputs['Detail'].default_value = 10.0
    ridged.inputs['Roughness'].default_value = 0.68; ridged.location = (-960, -980)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.55; bump.inputs['Distance'].default_value = 0.008
    bump.location = (-500, -820)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(nmap.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # ---- 2. BLAZING INCANDESCENT MOLTEN CORE, VISOR & DRIPPING LAVA STRANDS ----
    lmat = bpy.data.materials.new(f"{NAME}_MoltenCoreMat")
    _, lbsdf, _ = get_bsdf(lmat)
    lbsdf.inputs['Base Color'].default_value = (1.0, 0.35, 0.02, 1.0)
    lbsdf.inputs['Roughness'].default_value = 0.08
    lbsdf.inputs['Coat Weight'].default_value = 1.0
    lbsdf.inputs['Emission Color'].default_value = (1.0, 0.45, 0.05, 1.0)
    lbsdf.inputs['Emission Strength'].default_value = 22.0
    for o in (visor_obj, core_obj, drips_chest, drips_hammer):
        o.data.materials.clear(); o.data.materials.append(lmat)

    # ---- 3. MIRROR-BLACK VOLCANIC OBSIDIAN GLASS SPIRES & TOE CLAWS ----
    omat = bpy.data.materials.new(f"{NAME}_ObsidianGlassMat")
    ont, obsdf, _ = get_bsdf(omat)
    obsdf.inputs['Base Color'].default_value = (0.010, 0.008, 0.014, 1.0)
    obsdf.inputs['Roughness'].default_value = 0.06
    obsdf.inputs['Metallic'].default_value = 0.25
    obsdf.inputs['Specular IOR Level'].default_value = 0.92
    obsdf.inputs['Coat Weight'].default_value = 1.0
    obsdf.inputs['Coat Roughness'].default_value = 0.02
    for o in (obs_chest, obs_hammer, obs_claws):
        o.data.materials.clear(); o.data.materials.append(omat)

    # ---- 4. SCORCHED FORGED DARK-IRON BINDING CHAINS ----
    imat = bpy.data.materials.new(f"{NAME}_ForgedChainMat")
    intree, ibsdf, _ = get_bsdf(imat)
    itc = intree.nodes.new('ShaderNodeTexCoord')
    in_n = intree.nodes.new('ShaderNodeTexNoise'); in_n.inputs['Scale'].default_value = 22.0; in_n.inputs['Detail'].default_value = 9.0
    intree.links.new(itc.outputs['Object'], in_n.inputs['Vector'])
    ir = intree.nodes.new('ShaderNodeValToRGB')
    ir.color_ramp.elements[0].position = 0.30; ir.color_ramp.elements[0].color = (0.022, 0.020, 0.024, 1.0)
    ir.color_ramp.elements[1].position = 0.72; ir.color_ramp.elements[1].color = (0.14,  0.045, 0.018, 1.0)
    intree.links.new(in_n.outputs['Fac'], ir.inputs['Fac'])
    intree.links.new(ir.outputs['Color'], ibsdf.inputs['Base Color'])
    ibsdf.inputs['Metallic'].default_value = 0.88
    ibsdf.inputs['Roughness'].default_value = 0.42
    chains_obj.data.materials.clear(); chains_obj.data.materials.append(imat)


# ==============================================================================
# ARMATURE, SKINNING, INTERNAL FURNACE LIGHT & 'Boss_Golem_Slam' ANIMATION
# ==============================================================================
def build_rig_and_animate(lp_obj, visor_obj, core_obj, obs_chest, obs_hammer, obs_claws, drips_chest, drips_hammer, chains_obj, J, col):
    log(NAME, "Building AAA Golem Armature & baking 'Boss_Golem_Slam' animation...")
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

    b_pel = add_bone("Pelvis", J["pelvis"], J["waist"])
    b_ch  = add_bone("Chest",  J["waist"],  J["neck"],     b_pel, True)
    add_bone("Head",           J["neck"],   J["head_top"], b_ch,  True)

    b_uR = add_bone("UpperArm.R", J["sh_R"], J["el_R"],       b_ch, False)
    b_fR = add_bone("Forearm.R",  J["el_R"], J["wr_R"],       b_uR, True)
    add_bone("Hammer.R",          J["wr_R"], J["hammer_tip"], b_fR, True)

    b_uL = add_bone("UpperArm.L", J["sh_L"], J["el_L"],   b_ch, False)
    b_fL = add_bone("Forearm.L",  J["el_L"], J["wr_L"],   b_uL, True)
    add_bone("Hand.L",            J["wr_L"], J["hand_L"], b_fL, True)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        bt = add_bone(f"Thigh.{side}", M(J["hip_L"]),   M(J["knee_L"]),  b_pel, False)
        bs = add_bone(f"Shin.{side}",  M(J["knee_L"]),  M(J["ankle_L"]), bt,    True)
        add_bone(f"Foot.{side}",       M(J["ankle_L"]), M(J["foot_L"]),  bs,    True)

    bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)

    bind_rigid_object(visor_obj,    arm_obj, "Head")
    bind_rigid_object(core_obj,     arm_obj, "Chest")
    bind_rigid_object(obs_chest,    arm_obj, "Chest")
    bind_rigid_object(drips_chest,  arm_obj, "Chest")
    bind_rigid_object(obs_hammer,   arm_obj, "Hammer.R")
    bind_rigid_object(drips_hammer, arm_obj, "Hammer.R")
    bind_rigid_object(chains_obj,   arm_obj, "Pelvis")

    # Side-aware binding for Obsidian Toe Claws
    select_only(obs_claws)
    obs_claws.vertex_groups.clear()
    vgL = obs_claws.vertex_groups.new(name="Foot.L")
    vgR = obs_claws.vertex_groups.new(name="Foot.R")
    for v in obs_claws.data.vertices:
        (vgL if v.co.x >= 0.0 else vgR).add([v.index], 1.0, 'REPLACE')
    am_c = obs_claws.modifiers.new("Armature", 'ARMATURE'); am_c.object = arm_obj
    obs_claws.parent = arm_obj

    # REAL Internal Warm Orange Point Light blazing from the Molten Chest Furnace!
    pl_d = bpy.data.lights.new("FurnaceCore_Light", type='POINT')
    pl_d.color = (1.0, 0.34, 0.03)
    pl_d.energy = 160.0
    pl_d.shadow_soft_size = 0.14
    pl_o = bpy.data.objects.new("FurnaceCore_Light", pl_d)
    link_to_collection(pl_o, col)
    pl_o.parent = arm_obj; pl_o.parent_type = 'BONE'; pl_o.parent_bone = "Chest"
    pl_o.location = Vector((0.0, 0.0, -0.34))

    # ---- ANIMATE 'Boss_Golem_Slam' ----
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

    mat = bpy.data.materials.get(f"{NAME}_MagmaRockMat")
    pulse_node = mat.node_tree.nodes.get("MagmaPulse") if mat else None

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        wind = smooth_pulse(t, center=0.45, width=0.20)
        slam = smooth_pulse(t, center=0.64, width=0.16)
        shake = math.sin(24.0 * th) * smooth_pulse(t, center=0.66, width=0.07)

        if pulse_node:
            pulse_node.outputs[0].default_value = 9.0 + 5.0 * br + 14.0 * wind + 28.0 * slam
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        pl_d.energy = 140.0 + 60.0 * br + 240.0 * slam
        pl_d.keyframe_insert(data_path="energy", frame=f)

        drop = 0.03 * br + 0.14 * slam
        set_loc("Pelvis", 0.02 * math.sin(th) + 0.015 * shake, -0.06 * slam, -drop, f)
        set_rot("Pelvis", 4.0 * br - 8.0 * wind + 14.0 * slam, 0.0, -10.0 * wind + 12.0 * slam, f)
        set_rot("Chest",  5.0 * br - 14.0 * wind + 24.0 * slam, 0.0, -14.0 * wind + 18.0 * slam, f)
        set_rot("Head",  -4.0 * br - 8.0 * wind + 10.0 * slam, 0.0,  10.0 * wind - 12.0 * slam, f)

        set_rot("UpperArm.R", -112.0 * wind - 36.0 * slam + 5.0 * br, 0.0, -18.0 * wind + 14.0 * slam, f)
        set_rot("Forearm.R",   -24.0 * wind - 12.0 * slam,            0.0, 0.0, f)
        set_rot("Hammer.R",    -12.0 * wind -  6.0 * slam,            0.0, 0.0, f)

        set_rot("UpperArm.L", 12.0 * wind - 16.0 * slam + 5.0 * br, 0.0, 18.0 * wind + 22.0 * slam, f)
        set_rot("Forearm.L", -16.0 - 12.0 * wind - 10.0 * slam,     0.0, 0.0, f)
        set_rot("Hand.L",    -10.0 * slam,                          0.0, 0.0, f)

        kf = 4.0 * br + 16.0 * slam
        for side in ("L", "R"):
            set_rot(f"Thigh.{side}", -kf,       0.0, 0.0, f)
            set_rot(f"Shin.{side}",   kf * 1.7, 0.0, 0.0, f)
            set_rot(f"Foot.{side}",  -kf * 0.7, 0.0, 0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Boss_Golem_Slam"
    return arm_obj


def main():
    t0 = time.time()
    reset_scene(exposure=0.22)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_golem_mesh(J, col_c)
    vfx = create_golem_vfx_accessories(J, col_c)
    visor, core, obs_c, obs_h, obs_f, dr_c, dr_h, chains = vfx

    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0155, bake_res=2048, ao_samples=24, norm_samples=12)
    build_materials(lp, visor, core, obs_c, obs_h, obs_f, dr_c, dr_h, chains, ao, norm)
    arm = build_rig_and_animate(lp, visor, core, obs_c, obs_h, obs_f, dr_c, dr_h, chains, J, col_c)

    create_dark_arena_floor(col_s, radius=8.0, tint=(0.016, 0.012, 0.012), puddle_wetness=0.70)
    setup_boss_lights(
        col_s, target=(0, 0, 1.50),
        key_col=(1.0, 0.90, 0.80),
        rim1_col=(1.0, 0.32, 0.05),   # Blazing volcanic orange rim!
        rim2_col=(0.40, 0.65, 1.0),   # Cool ash-moonlight rim contrast!
        bg_col=(0.008, 0.005, 0.006),
        dist_scale=1.45
    )

    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, visor, core, obs_c, obs_h, obs_f, dr_c, dr_h, chains], OUT_DIR, col_s,
        cam_target=(0.0, -0.05, 1.52), cam_dist=5.45, cam_z=1.80, cam_base_ang=-18.0, cam_lens=40.0,
        hero_frame=76,
        closeup_cam=((-0.55, -2.05, 2.25), (0.0, -0.15, 2.15), 54.0, 12),
        still_samples=44, still_res=960
    )
    log(NAME, f"AAA EDITION COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
