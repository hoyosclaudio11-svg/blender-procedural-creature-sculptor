"""
Action-RPG Mini-Boss #5 (v2.0 AAA Cinema Edition): Hollow Bone Reaper ('Boss05_HollowBoneReaper')
- Towering 2.65m Bloodborne / Elden Ring dark-fantasy skeletal mantis-demon!
- Sculpted Demon Stag-Skull with SDF-carved deep eye sockets, hollow nasal cavity, cheekbones,
  articulated shrieking Jaw + 28 stained jagged teeth & gnarled coronet-ringed multi-tine antlers
- Full anatomical skeleton: 14 individually sculpted vertebrae, winged scapulae, 7 pairs of beveled
  ribs framing a hollow chest, S-clavicles, flared iliac pelvis, patella kneecaps, dual radius/ulna
  forearm bones, layered spiked bone shoulder crests & colossal 0.95m SERRATED bone scythe blades
- AAA VFX Layers: 32 glossy desiccated crimson-black sinew/tendon cords, 10 tattered dark burial-shroud
  cloth strips, blazing Soul-Heart + 8 swirling spectral wisps + internal ribcage cyan PointLight!
- 2048px Cycles AO+Normal Bake + Ridged Multifractal micro-grain + Broken Specular Aged-Bone Shader
- Dark Wet Basalt Arena Floor + Cycles Close-Up Portrait + Idle & Action Stills + 120f Motion-Blur MP4!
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
    carve_sdf_cavities, create_dark_arena_floor, create_tattered_shroud_strips,
    retopo_and_bake, bind_rigid_object, setup_boss_lights, smooth_pulse, bio_breath,
    render_boss_pack_outputs
)

NAME = "Boss05_HollowBoneReaper"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    return {
        "pelvis":     Vector((0.0,  0.04, 1.08)),
        "waist":      Vector((0.0,  0.11, 1.30)),
        "chest":      Vector((0.0,  0.13, 1.58)),
        "neck_base":  Vector((0.0,  0.03, 1.84)),
        "head_base":  Vector((0.0, -0.14, 2.00)),
        "snout_tip":  Vector((0.0, -0.36, 1.94)),
        "jaw_hinge":  Vector((0.0, -0.17, 1.92)),
        "jaw_tip":    Vector((0.0, -0.34, 1.82)),
        # Mantis-Reaper Arms with Colossal Serrated Curved Bone Scythes (+X mirrored to -X)
        "sh_L":       Vector((0.36,  0.01, 1.80)),
        "el_L":       Vector((0.64,  0.14, 1.38)),
        "wr_L":       Vector((0.54, -0.24, 1.18)),
        "scythe_mid": Vector((0.34, -0.64, 0.90)),
        "scythe_tip": Vector((0.06, -0.84, 0.50)),
        # Tall Digitigrade Demon Legs (planted cleanly on Z = 0.0!)
        "hip_L":      Vector((0.19,  0.04, 1.06)),
        "knee_L":     Vector((0.25, -0.15, 0.63)),
        "hock_L":     Vector((0.23,  0.15, 0.30)),
        "foot_L":     Vector((0.23, -0.02, 0.055)),
        "toe_L":      Vector((0.23, -0.22, 0.018)),
    }


def build_reaper_mesh(J, col):
    log(NAME, "Sculpting AAA Hollow Bone Reaper (anatomical skeleton, stag skull, serrated scythes)...")
    sc = BMeshSculptor()

    # ==========================================================================
    # 1. ANATOMICAL SPINE (14 Sculpted Vertebrae), WINGED SCAPULAE & HOLLOW RIBCAGE
    # ==========================================================================
    spine_pts = [J["pelvis"], J["waist"], J["chest"], J["neck_base"], J["head_base"]]
    sc.add_loft(
        spine_pts,
        [(0.072, 0.092), (0.052, 0.058), (0.062, 0.068), (0.054, 0.060), (0.048, 0.052)],
        segs=16, subdiv=3
    )
    # 14 Individual Sculpted Vertebral Discs + Sharp Dorsal Spinous Spikes + Transverse Wings!
    for i in range(14):
        u = i / 13.0
        z = 1.06 + u * 0.88
        y = 0.04 + 0.14 * math.sin(u * math.pi * 0.88) - 0.10 * (u ** 3)
        r_disc = 0.046 + 0.014 * math.sin(u * math.pi)
        sc.add_ellipsoid(Vector((0, y, z)), (r_disc * 1.15, r_disc * 0.92, 0.024), (0.25, 0, 0), u_seg=12, v_seg=8)
        # Sharp dorsal spinous process jutting out the back
        sp_len = 0.11 + 0.055 * math.sin(u * math.pi * 0.85)
        sc.add_loft([Vector((0, y + 0.03, z)), Vector((0, y + sp_len, z + 0.045))], [0.020, 0.007], segs=8, subdiv=1)
        # Lateral transverse bone processes
        sc.add_loft([Vector((0.025, y + 0.01, z)), Vector((0.088, y + 0.045, z - 0.01))], [0.016, 0.006], segs=8, subdiv=1, sym=True)

    # Segmented Sternum Plate (Manubrium + Rib-Anchor Gladiolus + Xiphoid Spear)
    sc.add_loft(
        [Vector((0, -0.175, 1.77)), Vector((0, -0.185, 1.62)), Vector((0, -0.165, 1.47)), Vector((0, -0.145, 1.37))],
        [(0.062, 0.022), (0.044, 0.020), (0.034, 0.018), (0.012, 0.010)],
        segs=12, subdiv=2
    )
    # 7 Pairs of Beveled Anatomical Ribs framing the HOLLOW Chest Cavity!
    for i in range(7):
        t = i / 6.0
        z_r = 1.35 + t * 0.40
        w_r = 0.19 + 0.115 * math.sin(t * math.pi * 0.85 + 0.28)
        y_back = 0.14 + 0.04 * math.sin(t * math.pi)
        y_front = -0.145 - 0.045 * math.sin(t * math.pi * 0.85 + 0.2)
        if i >= 2:  # Upper 5 true ribs sweep all the way into the sternum
            sc.add_loft(
                [
                    Vector((0.045, y_back, z_r + 0.035)),
                    Vector((w_r * 0.88, y_back - 0.04, z_r + 0.015)),
                    Vector((w_r, 0.02, z_r - 0.01)),
                    Vector((w_r * 0.74, y_front * 0.80, z_r - 0.022)),
                    Vector((0.036, y_front, z_r - 0.01)),
                ],
                [(0.018, 0.024), (0.020, 0.026), (0.022, 0.028), (0.018, 0.024), (0.015, 0.020)],
                segs=10, subdiv=2, sym=True
            )
        else:       # Lower 2 false floating ribs flare outward like bony claws!
            sc.add_loft(
                [
                    Vector((0.045, y_back - 0.01, z_r + 0.03)),
                    Vector((w_r * 0.92, 0.04, z_r)),
                    Vector((w_r * 0.76, -0.09, z_r - 0.03)),
                    Vector((w_r * 0.42, -0.13, z_r - 0.045)),
                ],
                [(0.016, 0.022), (0.018, 0.024), (0.015, 0.019), (0.008, 0.010)],
                segs=10, subdiv=2, sym=True
            )

    # S-Curved Clavicles (Collarbones) + Winged Scapulae (Shoulder Blades on back!)
    sc.add_loft(
        [Vector((0.04, -0.17, 1.77)), Vector((0.16, -0.14, 1.82)), Vector((0.28, -0.06, 1.82)), J["sh_L"]],
        [0.026, 0.028, 0.026, 0.038], segs=10, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.08, 0.19, 1.78)), Vector((0.22, 0.22, 1.74)), Vector((0.32, 0.12, 1.78))],
        [(0.034, 0.016), (0.056, 0.020), (0.042, 0.022)], segs=10, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.10, 0.20, 1.72)), Vector((0.19, 0.24, 1.56)), Vector((0.14, 0.20, 1.44))],
        [(0.045, 0.016), (0.052, 0.018), (0.020, 0.012)], segs=10, subdiv=2, sym=True
    )

    # Flared Angular Gothic Iliac Pelvis Wings (V-shaped anatomical pelvis, not a round ring!)
    sc.add_loft(
        [Vector((0.03, 0.10, 1.12)), Vector((0.15, 0.08, 1.22)), Vector((0.25, 0.00, 1.17)), Vector((0.21, -0.05, 1.05))],
        [(0.036, 0.022), (0.048, 0.020), (0.042, 0.018), (0.032, 0.022)],
        segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0.19, -0.04, 1.05)), Vector((0.11, -0.07, 0.96)), Vector((0.02, -0.06, 0.94))],
        [(0.034, 0.022), (0.026, 0.020), (0.024, 0.022)],
        segs=10, subdiv=2, sym=True
    )
    # Central Sacrum Shield + Bony Coccyx Tailbone
    sc.add_loft(
        [Vector((0, 0.08, 1.14)), Vector((0, 0.09, 1.02)), Vector((0, 0.17, 0.94)), Vector((0, 0.25, 0.84))],
        [(0.068, 0.024), (0.048, 0.022), (0.024, 0.018), (0.008, 0.008)], segs=10, subdiv=2
    )

    # ==========================================================================
    # 2. RAZOR-ANGULAR DEMONIC STAG-SKULL (Gaunt Scowling Brow, Sharp Cheekbones, Jaw & Antlers!)
    # ==========================================================================
    hb, sn = J["head_base"], Vector((0.0, -0.41, 1.92))
    # Elongated Gaunt Cranial Vault + Predatory Stag Snout
    sc.add_loft(
        [hb + Vector((0, 0.08, 0.03)), hb + Vector((0, 0.01, 0.02)), hb.lerp(sn, 0.42), hb.lerp(sn, 0.76) + Vector((0, 0, -0.015)), sn],
        [(0.088, 0.094), (0.094, 0.098), (0.072, 0.074), (0.048, 0.046), (0.030, 0.028)],
        segs=18, subdiv=3, up_hint=Vector((0, 0, 1))
    )
    # Razor-Sharp Scowling Supraorbital Brow Crests (tight V-angle overhanging the sockets!)
    sc.add_loft(
        [Vector((0.012, -0.295, 2.022)), Vector((0.064, -0.265, 2.052)), Vector((0.108, -0.195, 2.062)), Vector((0.096, -0.115, 2.030))],
        [(0.013, 0.018), (0.015, 0.022), (0.016, 0.022), (0.014, 0.018)], segs=10, subdiv=2, sym=True
    )
    # Thin Razor-Edged Zygomatic Cheekbone Arches (gaunt hollow skeletal cheeks!)
    sc.add_loft(
        [Vector((0.082, -0.135, 1.945)), Vector((0.104, -0.205, 1.942)), Vector((0.076, -0.275, 1.940)), Vector((0.038, -0.345, 1.925))],
        [(0.014, 0.018), (0.014, 0.018), (0.013, 0.016), (0.011, 0.014)], segs=10, subdiv=2, sym=True
    )
    # Sharp Central Sagittal Cranial Crest + Occipital Skull Spikes
    sc.add_loft(
        [Vector((0, -0.20, 2.07)), Vector((0, -0.07, 2.125)), Vector((0, 0.06, 2.06))],
        [(0.010, 0.022), (0.014, 0.034), (0.010, 0.018)], segs=10, subdiv=2
    )
    sc.add_loft([Vector((0.060, -0.04, 1.98)), Vector((0.135, 0.06, 1.97))], [0.018, 0.006], segs=8, subdiv=1, sym=True)

    # Articulated Hinged Skeletal Lower Jaw (sharp narrow predatory mandible!)
    sc.add_loft(
        [Vector((0.078, -0.16, 1.92)), Vector((0.068, -0.25, 1.855)), Vector((0.042, -0.33, 1.82)), Vector((0.012, -0.38, 1.815))],
        [0.018, 0.017, 0.016, 0.014], segs=10, subdiv=2, sym=True
    )
    sc.add_loft(
        [Vector((0, -0.38, 1.812)), Vector((0, -0.30, 1.822))],
        [(0.014, 0.022), (0.013, 0.020)], segs=10, subdiv=1
    )

    # Towering Gnarled Demon Stag Antlers with Coronet Pedicle Burrs & 8 Multi-Branch Tines!
    a0 = Vector((0.072, -0.14, 2.09))
    a1 = Vector((0.20,  -0.05, 2.26))
    a2 = Vector((0.35,   0.04, 2.46))
    a3 = Vector((0.32,  -0.06, 2.68))
    a4 = Vector((0.22,  -0.14, 2.78))
    # Bony antler base coronet ring (burr)
    sc.add_ellipsoid(a0 + Vector((0.01, 0, 0.01)), (0.046, 0.046, 0.028), (0.2, -0.4, 0), sym=True)
    # Main twisted antler beam
    sc.add_loft([a0, a1, a2, a3, a4], [0.036, 0.028, 0.022, 0.016, 0.008], segs=12, subdiv=3, sym=True)
    # Brow tine (sweeping forward over the face!)
    sc.add_loft([a0.lerp(a1, 0.45), a0.lerp(a1, 0.45) + Vector((0.05, -0.14, 0.09)), a0.lerp(a1, 0.45) + Vector((0.02, -0.24, 0.16))],
                [0.022, 0.015, 0.007], segs=8, subdiv=2, sym=True)
    # Bez & Trez mid tines
    sc.add_loft([a1, a1 + Vector((0.12, -0.16, 0.14)), a1 + Vector((0.14, -0.24, 0.28))],
                [0.022, 0.015, 0.007], segs=8, subdiv=2, sym=True)
    sc.add_loft([a2, a2 + Vector((0.16, -0.06, 0.14)), a2 + Vector((0.22, -0.14, 0.26))],
                [0.019, 0.013, 0.007], segs=8, subdiv=2, sym=True)
    # Rear crown spur
    sc.add_loft([a2, a2 + Vector((0.04, 0.14, 0.16))], [0.016, 0.007], segs=8, subdiv=2, sym=True)

    # ==========================================================================
    # 3. LAYERED BONE PAULDRONS, CONDYLE ARMS & COLOSSAL SERRATED BONE SCYTHES!
    # ==========================================================================
    sh, el, wr, sm, st = J["sh_L"], J["el_L"], J["wr_L"], J["scythe_mid"], J["scythe_tip"]

    # Layered Spiked Ossuary Shoulder Crests (replacing simple sphere!)
    sc.add_loft(
        [sh + Vector((-0.05, -0.06, 0.05)), sh + Vector((0.06, 0.0, 0.08)), sh + Vector((0.12, 0.05, 0.01))],
        [(0.048, 0.032), (0.064, 0.038), (0.042, 0.026)], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [sh + Vector((-0.02, 0.02, 0.02)), sh + Vector((0.09, 0.02, -0.04)), sh + Vector((0.11, 0.04, -0.12))],
        [(0.044, 0.030), (0.054, 0.030), (0.032, 0.020)], segs=12, subdiv=2, sym=True
    )
    # 3 Curved Jagged Shoulder Bone Horns!
    sc.add_loft([sh + Vector((0.04, 0.02, 0.06)), sh + Vector((0.14, 0.07, 0.18)), sh + Vector((0.20, 0.14, 0.30))],
                [0.032, 0.020, 0.007], segs=10, subdiv=2, sym=True)
    sc.add_loft([sh + Vector((0.06, -0.05, 0.04)), sh + Vector((0.16, -0.10, 0.14))],
                [0.024, 0.007], segs=8, subdiv=2, sym=True)
    sc.add_loft([sh + Vector((0.08, 0.06, 0.0)), sh + Vector((0.20, 0.12, 0.06))],
                [0.022, 0.007], segs=8, subdiv=1, sym=True)

    # Sculpted Humerus with Flared Condyle Knuckles at Shoulder & Elbow!
    sc.add_loft(
        [sh, sh.lerp(el, 0.22), sh.lerp(el, 0.52), sh.lerp(el, 0.84), el],
        [(0.054, 0.052), (0.042, 0.040), (0.036, 0.038), (0.048, 0.042), (0.056, 0.050)],
        segs=14, subdiv=2, sym=True
    )
    # Long Wicked Olecranon Elbow Spur
    sc.add_loft([el, el + Vector((0.06, 0.11, 0.03)), el + Vector((0.11, 0.22, 0.08))],
                [0.032, 0.020, 0.007], segs=10, subdiv=2, sym=True)

    # Twin Forearm Bones (Radius + Ulna slightly separated for skeletal realism!)
    sc.add_loft(
        [el + Vector((0.022, -0.015, 0.0)), el.lerp(wr, 0.5) + Vector((0.028, -0.022, 0.012)), wr + Vector((0.020, -0.01, 0.0))],
        [0.032, 0.026, 0.034], segs=12, subdiv=2, sym=True
    )
    sc.add_loft(
        [el + Vector((-0.020, 0.020, -0.01)), el.lerp(wr, 0.5) + Vector((-0.024, 0.024, -0.012)), wr + Vector((-0.018, 0.012, 0.0))],
        [0.030, 0.024, 0.032], segs=12, subdiv=2, sym=True
    )
    # Bony Wrist Collar & Withered Skeletal Thumb-Talon Guard!
    sc.add_ellipsoid(wr, (0.054, 0.050, 0.048), (0.3, 0.2, 0.1), sym=True)
    sc.add_loft([wr + Vector((-0.02, -0.03, -0.02)), wr + Vector((-0.09, -0.10, -0.05)), wr + Vector((-0.12, -0.14, -0.12))],
                [0.020, 0.014, 0.007], segs=8, subdiv=2, sym=True)

    # COLOSSAL CURVED SERRATED BONE SCYTHE BLADE (~0.95m!)
    p_b0 = wr + Vector((0.02, 0.04, 0.05))
    p_b1 = wr.lerp(sm, 0.45) + Vector((0.04, -0.02, 0.03))
    p_b2 = sm
    p_b3 = sm.lerp(st, 0.52) + Vector((0.02, -0.06, 0.03))
    p_b4 = st
    # Blade core (tall sharp flat-oval profile!)
    sc.add_loft(
        [p_b0, wr, p_b1, p_b2, p_b3, p_b4],
        [(0.044, 0.020), (0.062, 0.022), (0.082, 0.020), (0.094, 0.018), (0.068, 0.014), (0.012, 0.008)],
        segs=14, subdiv=3, sym=True, up_hint=Vector((0, 0, 1))
    )
    # Thickened dorsal bone ridge along the outer back of the scythe
    sc.add_loft(
        [p_b0 + Vector((0.02, 0.02, 0.04)), p_b1 + Vector((0.03, 0.01, 0.05)), p_b2 + Vector((0.03, -0.01, 0.06)), p_b3 + Vector((0.01, -0.02, 0.04)), p_b4],
        [0.026, 0.028, 0.025, 0.018, 0.007], segs=10, subdiv=2, sym=True
    )
    # 6 Wicked Jagged Serration Spikes curving along the scythe spine!
    blade_curve = [wr, p_b1, p_b2, p_b3]
    for k, bp in enumerate(blade_curve):
        sc.add_loft(
            [bp + Vector((0.02, 0.0, 0.04)), bp + Vector((0.07 + k*0.01, -0.05, 0.16 - k*0.02))],
            [0.022 - k*0.002, 0.007], segs=8, subdiv=1, sym=True
        )
    # Hooked inner barb near tip (like Bloodborne Burial Blade!)
    sc.add_loft([p_b3 + Vector((-0.02, 0.0, -0.02)), p_b3 + Vector((-0.08, 0.08, -0.08))], [0.022, 0.007], segs=8, subdiv=1, sym=True)

    # ==========================================================================
    # 4. AAA ANATOMICAL DIGITIGRADE LEGS, ARCHED METATARSALS & MULTI-JOINTED TALON FEET!
    # ==========================================================================
    hp, kn, hk, ft = J["hip_L"], J["knee_L"], J["hock_L"], J["foot_L"]
    # Sculpted Femur with Greater Trochanter Flare & Heavy Bi-Condyle Knee Knuckles!
    sc.add_loft(
        [hp + Vector((0.045, 0.01, 0.03)), hp, hp.lerp(kn, 0.45), hp.lerp(kn, 0.84), kn],
        [(0.068, 0.060), (0.062, 0.056), (0.048, 0.052), (0.060, 0.056), (0.068, 0.060)],
        segs=14, subdiv=2, sym=True
    )
    # Lateral & Medial Knee Condyle Knobs + Carved Patella Kneecap + Knee Bone Spurs
    sc.add_ellipsoid(kn + Vector(( 0.045, -0.01, 0.015)), (0.034, 0.042, 0.040), sym=True)
    sc.add_ellipsoid(kn + Vector((-0.038, -0.01, 0.015)), (0.032, 0.040, 0.038), sym=True)
    sc.add_ellipsoid(kn + Vector((0.0, -0.062, 0.012)), (0.044, 0.036, 0.052), (0.22, 0, 0), sym=True)
    sc.add_loft([kn + Vector((0.0, -0.065, 0.025)), kn + Vector((0.02, -0.155, 0.075))], [0.022, 0.007], segs=8, subdiv=1, sym=True)

    # Paired Tibia & Fibula Shin Bones + Jagged Anterior Shin Ridge Spikes!
    sc.add_loft([kn + Vector((-0.014, -0.018, 0)), kn.lerp(hk, 0.5) + Vector((-0.016, -0.022, 0)), hk + Vector((-0.012, -0.005, 0))],
                [0.046, 0.036, 0.044], segs=12, subdiv=2, sym=True)
    sc.add_loft([kn + Vector((0.028, 0.018, -0.02)), kn.lerp(hk, 0.5) + Vector((0.030, 0.018, 0)), hk + Vector((0.024, 0.012, 0))],
                [0.026, 0.020, 0.028], segs=10, subdiv=2, sym=True)
    # 3 Curved Bony Shin Spurs jutting forward along the tibial crest
    for u_s, sz_s in ((0.25, 0.07), (0.50, 0.06), (0.75, 0.05)):
        ps = kn.lerp(hk, u_s) + Vector((-0.01, -0.025, 0))
        sc.add_loft([ps, ps + Vector((0.01, -sz_s, 0.035))], [0.018, 0.006], segs=8, subdiv=1, sym=True)

    # Sculpted Calcaneus Hock Joint (Flared Ankle Knobs + Curved Wicked Heel Spur!)
    sc.add_ellipsoid(hk + Vector(( 0.034, 0.01, 0.0)), (0.028, 0.034, 0.032), sym=True)
    sc.add_ellipsoid(hk + Vector((-0.030, 0.01, 0.0)), (0.026, 0.032, 0.030), sym=True)
    sc.add_loft([hk, hk + Vector((0.01, 0.08, 0.02)), hk + Vector((0.015, 0.165, 0.065))],
                [0.034, 0.024, 0.007], segs=10, subdiv=2, sym=True)

    # Arched Skeletal Metatarsal Instep Bridge (Dual Parallel Foot Bones -> Broad Ankle-Foot Pad!)
    instep = Vector((ft.x, ft.y - 0.055, 0.072))
    sc.add_loft([hk + Vector((-0.015, -0.01, 0)), hk.lerp(instep, 0.5) + Vector((-0.022, -0.02, 0.01)), instep + Vector((-0.030, 0, 0))],
                [0.034, 0.028, 0.034], segs=12, subdiv=2, sym=True)
    sc.add_loft([hk + Vector(( 0.020, -0.01, 0)), hk.lerp(instep, 0.5) + Vector(( 0.026, -0.02, 0.01)), instep + Vector(( 0.034, 0, 0))],
                [0.030, 0.026, 0.032], segs=12, subdiv=2, sym=True)
    # Sculpted Tarsal Arch Knuckle Bridge & Grounded Foot Ball Pad
    sc.add_loft(
        [instep + Vector((-0.058, -0.01, -0.018)), instep + Vector((0.0, -0.025, 0.008)), instep + Vector((0.064, -0.01, -0.018))],
        [0.032, 0.040, 0.032], segs=12, subdiv=2, sym=True
    )
    sc.add_ellipsoid(Vector((ft.x, ft.y - 0.03, 0.042)), (0.068, 0.062, 0.038), sym=True)

    # 3 LONG SPLAYED MULTI-PHALANX SKELETAL DEMON TOES (Wide 36cm Footprint, 2 Knuckles + Arch!)
    # Format: (base_off_x, dir_x, len_y, mid_arch_z, base_r)
    toe_specs = [
        (-0.046, -0.145, -0.255, 0.058, 0.025),  # Inner splayed toe
        ( 0.002,  0.005, -0.310, 0.068, 0.028),  # Longest central raptor toe!
        ( 0.050,  0.155, -0.245, 0.056, 0.024),  # Outer wide stabilizing toe
    ]
    for bx, dx, dy, az, tr in toe_specs:
        p0 = Vector((ft.x + bx, ft.y - 0.045, 0.048))
        p1 = Vector((ft.x + bx + dx * 0.44, ft.y - 0.045 + dy * 0.44, az))        # Proximal knuckle (raised arch!)
        p2 = Vector((ft.x + bx + dx * 0.78, ft.y - 0.045 + dy * 0.78, 0.032))     # Distal knuckle (curving down!)
        p3 = Vector((ft.x + bx + dx * 0.96, ft.y - 0.045 + dy * 0.96, 0.014))     # Claw-root socket touching floor!
        sc.add_loft([p0, p1, p2, p3], [tr * 1.15, tr * 0.95, tr * 0.80, tr * 0.68], segs=10, subdiv=2, sym=True)
        # Sculpted knobby skeletal phalanx joints!
        sc.add_ellipsoid(p0, (tr * 1.32, tr * 1.25, tr * 1.22), sym=True, u_seg=10, v_seg=8)
        sc.add_ellipsoid(p1, (tr * 1.18, tr * 1.18, tr * 1.15), sym=True, u_seg=10, v_seg=8)
        sc.add_ellipsoid(p2, (tr * 0.98, tr * 1.02, tr * 0.96), sym=True, u_seg=10, v_seg=8)

    # Heavy Articulated Rear Hallux Dewclaw Toe bracing the back heel!
    r0 = Vector((ft.x, ft.y + 0.01, 0.052))
    r1 = Vector((ft.x - 0.015, ft.y + 0.115, 0.044))
    r2 = Vector((ft.x - 0.025, ft.y + 0.185, 0.018))
    sc.add_loft([r0, r1, r2], [0.028, 0.022, 0.016], segs=10, subdiv=2, sym=True)
    sc.add_ellipsoid(r1, (0.026, 0.028, 0.025), sym=True, u_seg=8, v_seg=6)

    # ---- High-Resolution Voxel Fusion (~350k+ verts!) ----
    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0058, smooth_iters=3)

    # ---- CARVE REAL SDF EYE SOCKETS, HOLLOW NASAL CAVITY & TEMPORAL CHEEK HOLLOWS! ----
    carve_sdf_cavities(hp_obj, [
        (Vector((0.060, -0.258, 1.988)), (0.046, 0.052, 0.040), 0.048),  # Deep hollow stag eye sockets!
        (Vector((0.000, -0.398, 1.948)), (0.024, 0.050, 0.032), 0.042),  # Deep hollow triangular nasal cavity!
        (Vector((0.082, -0.185, 1.978)), (0.038, 0.055, 0.038), 0.030),  # Recessed gaunt temporal cheek hollows!
    ], sym=True)

    # ---- HIGH-RES DIRECTIONAL BONE GRAIN, PITTED EROSION & FRACTURE SCULPTING ----
    sculpt_highpoly_numpy(hp_obj, style="bone", crease_str=0.0078, detail_str=0.0046, sym=True)
    log(NAME, f"AAA HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


# ==============================================================================
# AAA BOSS VFX ACCESSORIES: SINEWS, TEETH, SOUL HEART + WISPS, TATTERED SHROUD!
# ==============================================================================
def create_boss_vfx_accessories(J, col):
    """Builds 4 dedicated high-craft VFX accessory meshes for AAA Bloodborne/Souls detail."""
    # 1. DESICCATED DARK SINEW & TENDON CORDS bridging neck, shoulders, ribs, waist & knees!
    sc_sin = BMeshSculptor()
    sinew_cords = [
        # Neck cords (sternocleidomastoid & throat tendons)
        (Vector((0.055, -0.14, 1.77)), Vector((0.070, -0.12, 1.94)), 0.011, True),
        (Vector((0.032, -0.15, 1.75)), Vector((0.042, -0.16, 1.91)), 0.009, True),
        (Vector((0.068,  0.04, 1.80)), Vector((0.072, -0.04, 1.96)), 0.012, True),
        # Shoulder-to-Ribcage & Pectoral dried sinew straps
        (Vector((0.05,  -0.16, 1.66)), Vector((0.32,  -0.02, 1.76)), 0.013, True),
        (Vector((0.06,  -0.15, 1.56)), Vector((0.34,   0.00, 1.72)), 0.011, True),
        (Vector((0.18,   0.18, 1.68)), Vector((0.38,   0.04, 1.74)), 0.012, True),
        # Waist-to-Pelvis taut abdominal & spinal cords
        (Vector((0.09,  -0.11, 1.38)), Vector((0.14,  -0.06, 1.12)), 0.012, True),
        (Vector((0.15,   0.02, 1.36)), Vector((0.20,   0.00, 1.14)), 0.011, True),
        (Vector((0.07,   0.14, 1.38)), Vector((0.10,   0.10, 1.10)), 0.013, True),
        # Upper-Arm Bicep/Tricep dried tendon cords
        (J["sh_L"] + Vector((0.0, -0.04, -0.04)), J["el_L"] + Vector((-0.02, -0.04, 0.02)), 0.010, True),
        (J["sh_L"] + Vector((0.02, 0.05, -0.04)), J["el_L"] + Vector((0.02,  0.05, 0.02)), 0.011, True),
        # Leg Quad, Achilles & Foot Extensor Tendons strapping right down into each splayed toe!
        (J["hip_L"] + Vector((0.02, -0.05, -0.02)), J["knee_L"] + Vector((0.0, -0.05, 0.02)), 0.012, True),
        (J["knee_L"] + Vector((0.0,  0.05, -0.03)), J["hock_L"] + Vector((0.0,  0.075, 0.02)), 0.012, True),
        (J["hock_L"] + Vector((0.0,  0.06, -0.02)), J["foot_L"] + Vector((0.0,  0.06, 0.03)), 0.010, True),
        # Extensor tendons running down the front of the ankle into the 3 splayed toes!
        (J["hock_L"] + Vector((-0.01, -0.03, -0.02)), Vector((J["foot_L"].x - 0.10, J["foot_L"].y - 0.15, 0.052)), 0.008, True),
        (J["hock_L"] + Vector(( 0.00, -0.03, -0.02)), Vector((J["foot_L"].x + 0.00, J["foot_L"].y - 0.19, 0.062)), 0.009, True),
        (J["hock_L"] + Vector(( 0.02, -0.03, -0.02)), Vector((J["foot_L"].x + 0.11, J["foot_L"].y - 0.14, 0.050)), 0.008, True),
    ]
    for p0, p1, r, sym in sinew_cords:
        mid = p0.lerp(p1, 0.5) + Vector((0.0, -0.015, 0.0))
        sc_sin.add_loft([p0, mid, p1], [r * 1.15, r * 0.72, r * 1.10], segs=8, subdiv=2, sym=sym)
    m_sin = bpy.data.meshes.new(f"{NAME}_Sinews_Mesh")
    bmesh.ops.recalc_face_normals(sc_sin.bm, faces=sc_sin.bm.faces)
    sc_sin.bm.to_mesh(m_sin); sc_sin.bm.free()
    sinews = bpy.data.objects.new(f"{NAME}_Sinews", m_sin)
    link_to_collection(sinews, col); set_smooth(sinews)

    # 2. 28 STAINED JAGGED TEETH (Upper & Lower rows cleanly mounted to elongated Head & Jaw!)
    def make_teeth(is_upper):
        bm = bmesh.new()
        for side in (1.0, -1.0):
            for i in range(7):
                t = i / 6.0
                if is_upper:
                    p0 = Vector(((0.014 + t * 0.052) * side, -0.388 + t * 0.175, 1.908 + t * 0.024))
                    flen = 0.038 if i in (1, 2) else (0.024 - t * 0.006)
                    p1 = p0 + Vector((0.002 * side, -0.004, -flen))
                else:
                    p0 = Vector(((0.012 + t * 0.046) * side, -0.368 + t * 0.160, 1.826 + t * 0.038))
                    flen = 0.030 if i == 1 else (0.020 - t * 0.005)
                    p1 = p0 + Vector((0.002 * side, -0.003, flen))
                dv = p1 - p0
                q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
                bmesh.ops.create_cone(
                    bm, cap_ends=True, cap_tris=True, segments=8,
                    radius1=0.0060 if i == 1 else 0.0042, radius2=0.0008, depth=dv.length,
                    matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ q.to_matrix().to_4x4()
                )
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m = bpy.data.meshes.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}_Mesh")
        bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}", m)
        link_to_collection(o, col); set_smooth(o)
        return o

    teeth_up = make_teeth(True)
    teeth_lo = make_teeth(False)

    # 3. BLAZING ORGANIC SPECTRAL SOUL-HEART + INTERNAL VEIN ROOTS (Deep INSIDE the Hollow Ribcage!)
    sc_soul = BMeshSculptor()
    # Multi-lobed organic blazing Soul Heart + twisting spectral arteries contained inside the ribcage!
    sc_soul.add_ellipsoid(Vector((0.0, 0.01, 1.56)), (0.088, 0.082, 0.138), (0.14, 0, 0))
    sc_soul.add_ellipsoid(Vector((0.042, -0.01, 1.62)), (0.050, 0.048, 0.078), (0.1, 0.25, 0), sym=True)
    sc_soul.add_ellipsoid(Vector((-0.02, 0.02, 1.46)), (0.052, 0.048, 0.068), (-0.2, 0, 0.1))
    # Subtle inner spectral flame tendrils curling strictly inside the chest cavity & spine (no blocking white sticks!)
    inner_wisps = [
        [Vector((0.02, 0.01, 1.66)), Vector((0.05, 0.04, 1.74)), Vector((0.03, 0.02, 1.81))],
        [Vector((0.05, 0.00, 1.55)), Vector((0.12, 0.03, 1.58)), Vector((0.14, 0.06, 1.66))],
        [Vector((0.03, 0.02, 1.46)), Vector((0.08, 0.05, 1.40)), Vector((0.05, 0.08, 1.33))],
    ]
    for wp in inner_wisps:
        sc_soul.add_loft(wp, [0.018, 0.011, 0.004], segs=8, subdiv=2, sym=True)
    m_soul = bpy.data.meshes.new(f"{NAME}_SoulHeart_Mesh")
    bmesh.ops.recalc_face_normals(sc_soul.bm, faces=sc_soul.bm.faces)
    sc_soul.bm.to_mesh(m_soul); sc_soul.bm.free()
    heart = bpy.data.objects.new(f"{NAME}_SoulHeart", m_soul)
    link_to_collection(heart, col); set_smooth(heart)

    # 2 Piercing Spectral Soul-Fire Eyes recessed deep inside the carved SDF sockets!
    bm_e = bmesh.new()
    for sx in (-0.060, 0.060):
        bmesh.ops.create_uvsphere(bm_e, u_segments=18, v_segments=12, radius=1.0,
                                  matrix=Matrix.Translation(Vector((sx, -0.244, 1.988))) @ Matrix.Scale(0.019, 4))
    me = bpy.data.meshes.new(f"{NAME}_SoulEyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_SoulEyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    # 4. TATTERED DARK FUNERARY SHROUD / BURIAL CLOTH STRIPS (10 Ragged Layered Ribbons!)
    strips_spec = [
        # Shoulder-draped tattered cape ribbons (left & right -> 4 strips)
        {"top": Vector((0.28,  0.10, 1.78)), "bot": Vector((0.36,  0.34, 0.74)), "width_top": 0.16, "width_bot": 0.24,
         "side_dir": Vector((1, -0.2, 0)), "out_dir": Vector((0.2, 1, 0)), "arch": 0.08, "bone": "Chest", "sym": True},
        {"top": Vector((0.14,  0.18, 1.80)), "bot": Vector((0.18,  0.40, 0.56)), "width_top": 0.18, "width_bot": 0.26,
         "side_dir": Vector((1, 0, 0)), "out_dir": Vector((0, 1, 0)), "arch": 0.09, "bone": "Chest", "sym": True},
        # Center back ragged burial banner (1 strip)
        {"top": Vector((0.0,   0.20, 1.76)), "bot": Vector((0.0,   0.42, 0.44)), "width_top": 0.20, "width_bot": 0.30,
         "side_dir": Vector((1, 0, 0)), "out_dir": Vector((0, 1, 0)), "arch": 0.10, "bone": "Spine", "sym": False},
        # Hip/Pelvis tattered dark loincloth strips hanging between & beside the skeletal legs!
        {"top": Vector((0.0,  -0.09, 1.04)), "bot": Vector((0.0,  -0.18, 0.36)), "width_top": 0.14, "width_bot": 0.18,
         "side_dir": Vector((1, 0, 0)), "out_dir": Vector((0, -1, 0)), "arch": 0.05, "bone": "Pelvis", "sym": False},
        {"top": Vector((0.20, -0.04, 1.08)), "bot": Vector((0.34, -0.08, 0.42)), "width_top": 0.13, "width_bot": 0.17,
         "side_dir": Vector((0.2, 1, 0)), "out_dir": Vector((1, -0.2, 0)), "arch": 0.06, "bone": "Pelvis", "sym": True},
        {"top": Vector((0.12,  0.11, 1.06)), "bot": Vector((0.18,  0.26, 0.38)), "width_top": 0.15, "width_bot": 0.20,
         "side_dir": Vector((1, -0.2, 0)), "out_dir": Vector((0.2, 1, 0)), "arch": 0.06, "bone": "Pelvis", "sym": True},
    ]
    shroud, shroud_vbones = create_tattered_shroud_strips(strips_spec, f"{NAME}_Shroud", col, seed=77)

    # 5. CURVED BLACKENED KERATIN DEMON TALONS (8 Wicked Razor Claws digging into the wet floor!)
    sc_cl = BMeshSculptor()
    ft = J["foot_L"]
    claw_roots = [
        (Vector((ft.x - 0.046 - 0.145 * 0.90, ft.y - 0.045 - 0.255 * 0.90, 0.022)), Vector((-0.045, -0.078, -0.018)), 0.017),
        (Vector((ft.x + 0.002 + 0.005 * 0.90, ft.y - 0.045 - 0.310 * 0.90, 0.024)), Vector(( 0.002, -0.102, -0.020)), 0.019),
        (Vector((ft.x + 0.050 + 0.155 * 0.90, ft.y - 0.045 - 0.245 * 0.90, 0.022)), Vector(( 0.048, -0.074, -0.018)), 0.016),
        # Rear hallux curved razor dewclaw!
        (Vector((ft.x - 0.022, ft.y + 0.175, 0.024)),                               Vector((-0.012,  0.072, -0.020)), 0.015),
    ]
    for c0, cdir, cr in claw_roots:
        c1 = c0 + cdir * 0.55 + Vector((0, 0, 0.016))  # Hooked raptor curve!
        c2 = Vector((c0.x + cdir.x, c0.y + cdir.y, 0.003))
        sc_cl.add_loft([c0, c1, c2], [(cr * 0.72, cr * 1.15), (cr * 0.45, cr * 0.78), (0.002, 0.003)], segs=10, subdiv=2, sym=True)
    m_cl = bpy.data.meshes.new(f"{NAME}_Talons_Mesh")
    bmesh.ops.recalc_face_normals(sc_cl.bm, faces=sc_cl.bm.faces)
    sc_cl.bm.to_mesh(m_cl); sc_cl.bm.free()
    talons = bpy.data.objects.new(f"{NAME}_Talons", m_cl)
    link_to_collection(talons, col); set_smooth(talons)

    # 6. BROKEN RUSTED-IRON ANKLE SHACKLES & DANGLING CHAIN LINKS (Dark Souls Boss Storytelling!)
    sc_shk = BMeshSculptor()
    hk = J["hock_L"]
    cuff_c = hk.lerp(ft, 0.36) + Vector((0.0, 0.0, 0.01))
    # Thick iron cuff ring wrapping each ankle + iron rivets
    ring_pts = []
    for k in range(13):
        ang = (k / 12.0) * 2.0 * math.pi
        ring_pts.append(cuff_c + Vector((math.cos(ang) * 0.062, math.sin(ang) * 0.068, 0.008 * math.sin(ang))))
    sc_shk.add_loft(ring_pts, [0.015] * len(ring_pts), segs=8, subdiv=1, sym=True, cap_ends=False)
    for ang_deg in (0, 90, 180, 270):
        a = math.radians(ang_deg)
        rv = cuff_c + Vector((math.cos(a) * 0.072, math.sin(a) * 0.078, 0.0))
        sc_shk.add_ellipsoid(rv, (0.012, 0.012, 0.012), sym=True, u_seg=8, v_seg=6)
    # 3 Broken Dangling Iron Chain Links trailing behind each ankle!
    for li in range(3):
        l_ctr = cuff_c + Vector((0.025 + li * 0.012, 0.095 + li * 0.055, -0.025 - li * 0.050))
        lk_pts = []
        for k in range(11):
            ang = (k / 10.0) * 2.0 * math.pi
            if li % 2 == 0:
                lk_pts.append(l_ctr + Vector((math.cos(ang) * 0.018, math.sin(ang) * 0.032, math.sin(ang) * 0.018)))
            else:
                lk_pts.append(l_ctr + Vector((math.cos(ang) * 0.026, math.cos(ang) * 0.020, math.sin(ang) * 0.028)))
        sc_shk.add_loft(lk_pts, [0.0075] * len(lk_pts), segs=6, subdiv=1, sym=True, cap_ends=False)
    m_shk = bpy.data.meshes.new(f"{NAME}_Shackles_Mesh")
    bmesh.ops.recalc_face_normals(sc_shk.bm, faces=sc_shk.bm.faces)
    sc_shk.bm.to_mesh(m_shk); sc_shk.bm.free()
    shackles = bpy.data.objects.new(f"{NAME}_Shackles", m_shk)
    link_to_collection(shackles, col); set_smooth(shackles)

    return sinews, teeth_up, teeth_lo, heart, eyes, shroud, shroud_vbones, talons, shackles


# ==============================================================================
# FILM-VFX MULTI-LAYER SHADERS (2K BAKE + BROKEN SPECULAR + MICRO-GRAIN + SHROUD)
# ==============================================================================
def build_materials(lp_obj, sinews, teeth_up, teeth_lo, heart, eyes, shroud, talons, shackles, ao_img, norm_img):
    # ---- 1. AGED SOOT-CHARRED, BLOOD-STAINED ANCIENT IVORY BONE SHADER ----
    mat = bpy.data.materials.new(f"{NAME}_BoneMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1650, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1280, 320)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Base AO -> Charred black sockets -> dried grime/ash -> dry ancient weathered ivory bone!
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-920, 380)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.24; cr.elements[0].color = (0.008, 0.006, 0.007, 1.0)    # Soot-black deep hollows
    cr.elements[1].position = 0.92; cr.elements[1].color = (0.40,  0.34,  0.25,  1.0)    # Dry aged parchment-ivory ridges!
    e1 = cr.elements.new(0.48); e1.color = (0.075, 0.052, 0.042, 1.0)                    # Dried grime / soot-brown
    e2 = cr.elements.new(0.72); e2.color = (0.20,  0.165, 0.125, 1.0)                    # Weathered ancient bone
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])

    # Organic Mottling (dried bloodstains, grave dirt & marrow yellowing across the skeleton!)
    mottle = nt.nodes.new('ShaderNodeTexNoise'); mottle.noise_type = 'FBM'
    mottle.inputs['Scale'].default_value = 7.5; mottle.inputs['Detail'].default_value = 10.0
    mottle.inputs['Roughness'].default_value = 0.70; mottle.location = (-1280, 620)
    nt.links.new(tc.outputs['Object'], mottle.inputs['Vector'])

    mr = nt.nodes.new('ShaderNodeValToRGB'); mr.location = (-920, 640)
    mr.color_ramp.elements[0].position = 0.28; mr.color_ramp.elements[0].color = (0.28, 0.11, 0.08, 1.0)  # Dried dark blood/soot patches
    mr.color_ramp.elements[1].position = 0.72; mr.color_ramp.elements[1].color = (0.98, 0.92, 0.78, 1.0)  # Aged bone ivory
    nt.links.new(mottle.outputs['Fac'], mr.inputs['Fac'])

    _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.68, loc=(-520, 440))
    nt.links.new(ramp.outputs['Color'], c1a)
    nt.links.new(mr.outputs['Color'], c1b)
    nt.links.new(c1out, bsdf.inputs['Base Color'])

    # CHALKY ANCIENT BONE WITH SUBTLE WORN-EDGE SHEEN (Dry bone vs wet blood-slick sinews!)
    wet_n = nt.nodes.new('ShaderNodeTexNoise')
    wet_n.inputs['Scale'].default_value = 16.0; wet_n.inputs['Detail'].default_value = 9.0
    wet_n.location = (-1280, 60)
    nt.links.new(tc.outputs['Object'], wet_n.inputs['Vector'])

    _, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.55, loc=(-920, 120))
    nt.links.new(ao.outputs['Color'], r1)
    nt.links.new(wet_n.outputs['Fac'], r2)

    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 140)
    rr.color_ramp.elements[0].position = 0.18; rr.color_ramp.elements[0].color = (0.34, 0.34, 0.34, 1.0)
    rr.color_ramp.elements[1].position = 0.68; rr.color_ramp.elements[1].color = (0.82, 0.82, 0.82, 1.0)
    nt.links.new(rout, rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    coat_r = nt.nodes.new('ShaderNodeValToRGB'); coat_r.location = (-560, -80)
    coat_r.color_ramp.elements[0].position = 0.32; coat_r.color_ramp.elements[0].color = (0.26, 0.26, 0.26, 1.0)
    coat_r.color_ramp.elements[1].position = 0.70; coat_r.color_ramp.elements[1].color = (0.00, 0.00, 0.00, 1.0)
    nt.links.new(wet_n.outputs['Fac'], coat_r.inputs['Fac'])
    nt.links.new(coat_r.outputs['Color'], bsdf.inputs['Coat Weight'])
    bsdf.inputs['Coat Roughness'].default_value = 0.22
    bsdf.inputs['Specular IOR Level'].default_value = 0.44
    bsdf.inputs['Subsurface Weight'].default_value = 0.12
    bsdf.inputs['Subsurface Scale'].default_value = 0.012
    bsdf.inputs['Subsurface Radius'].default_value = (0.85, 0.50, 0.22)

    # Pulsing Spectral Soul-Rune Glow seeping through deep bone cracks!
    ao_gl = nt.nodes.new('ShaderNodeValToRGB'); ao_gl.location = (-920, -240)
    ao_gl.color_ramp.elements[0].position = 0.06; ao_gl.color_ramp.elements[0].color = (0.80, 0.80, 0.80, 1)
    ao_gl.color_ramp.elements[1].position = 0.22; ao_gl.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(ao.outputs['Color'], ao_gl.inputs['Fac'])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "SoulPulse"; pulse.outputs[0].default_value = 2.6
    pulse.location = (-660, -360)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (-360, -260)
    nt.links.new(ao_gl.outputs['Color'], mul.inputs[0])
    nt.links.new(pulse.outputs[0], mul.inputs[1])
    bsdf.inputs['Emission Color'].default_value = (0.06, 1.0, 0.72, 1.0)
    nt.links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    # 2048px Normal Map + High-Frequency RIDGED_MULTIFRACTAL Micro-Bone Fibrous Grain!
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1280, -540)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.40; nmap.location = (-920, -540)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])

    ridged = nt.nodes.new('ShaderNodeTexNoise'); ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 82.0; ridged.inputs['Detail'].default_value = 9.0
    ridged.inputs['Roughness'].default_value = 0.65; ridged.location = (-920, -760)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])

    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.36; bump.inputs['Distance'].default_value = 0.004
    bump.location = (-460, -600)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(nmap.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # ---- 2. GLOSSY DESICCATED DARK CRIMSON-BLACK SINEWS / TENDONS ----
    sin_mat = bpy.data.materials.new(f"{NAME}_SinewMat")
    snt, sbsdf, _ = get_bsdf(sin_mat)
    stc = snt.nodes.new('ShaderNodeTexCoord')
    sn = snt.nodes.new('ShaderNodeTexNoise'); sn.noise_type = 'RIDGED_MULTIFRACTAL'
    sn.inputs['Scale'].default_value = 45.0; sn.inputs['Detail'].default_value = 8.0
    snt.links.new(stc.outputs['Object'], sn.inputs['Vector'])
    sb = snt.nodes.new('ShaderNodeBump'); sb.inputs['Strength'].default_value = 0.45; sb.inputs['Distance'].default_value = 0.006
    snt.links.new(sn.outputs['Fac'], sb.inputs['Height'])
    snt.links.new(sb.outputs['Normal'], sbsdf.inputs['Normal'])
    sbsdf.inputs['Base Color'].default_value = (0.055, 0.010, 0.010, 1.0)
    sbsdf.inputs['Roughness'].default_value = 0.14
    sbsdf.inputs['Coat Weight'].default_value = 0.90
    sbsdf.inputs['Coat Roughness'].default_value = 0.04
    sbsdf.inputs['Subsurface Weight'].default_value = 0.30
    sbsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.10, 0.05)
    sinews.data.materials.clear(); sinews.data.materials.append(sin_mat)

    # ---- 3. TATTERED DARK FUNERARY SHROUD CLOTH (Deep Charred Obsidian-Crimson Woven Rags!) ----
    cmat = bpy.data.materials.new(f"{NAME}_ShroudMat")
    cnt, cbsdf, _ = get_bsdf(cmat)
    ctc = cnt.nodes.new('ShaderNodeTexCoord')
    cmot = cnt.nodes.new('ShaderNodeTexNoise'); cmot.noise_type = 'FBM'
    cmot.inputs['Scale'].default_value = 5.5; cmot.inputs['Detail'].default_value = 9.0
    cnt.links.new(ctc.outputs['Object'], cmot.inputs['Vector'])
    cramp = cnt.nodes.new('ShaderNodeValToRGB')
    cramp.color_ramp.elements[0].position = 0.25; cramp.color_ramp.elements[0].color = (0.004, 0.003, 0.005, 1.0)
    cramp.color_ramp.elements[1].position = 0.78; cramp.color_ramp.elements[1].color = (0.024, 0.012, 0.014, 1.0)
    cnt.links.new(cmot.outputs['Fac'], cramp.inputs['Fac'])
    cnt.links.new(cramp.outputs['Color'], cbsdf.inputs['Base Color'])

    weave = cnt.nodes.new('ShaderNodeTexNoise'); weave.noise_type = 'RIDGED_MULTIFRACTAL'
    weave.inputs['Scale'].default_value = 110.0; weave.inputs['Detail'].default_value = 10.0
    cnt.links.new(ctc.outputs['Object'], weave.inputs['Vector'])
    cbump = cnt.nodes.new('ShaderNodeBump'); cbump.inputs['Strength'].default_value = 0.65; cbump.inputs['Distance'].default_value = 0.008
    cnt.links.new(weave.outputs['Fac'], cbump.inputs['Height'])
    cnt.links.new(cbump.outputs['Normal'], cbsdf.inputs['Normal'])
    cbsdf.inputs['Roughness'].default_value = 0.94
    cbsdf.inputs['Sheen Weight'].default_value = 0.16
    cbsdf.inputs['Sheen Roughness'].default_value = 0.65
    shroud.data.materials.clear(); shroud.data.materials.append(cmat)

    # ---- 4. STAINED JAGGED BONE TEETH ----
    tmat = bpy.data.materials.new(f"{NAME}_TeethMat")
    _, tbsdf, _ = get_bsdf(tmat)
    tbsdf.inputs['Base Color'].default_value = (0.72, 0.64, 0.46, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.16
    tbsdf.inputs['Coat Weight'].default_value = 0.70
    tbsdf.inputs['Subsurface Weight'].default_value = 0.25
    for o in (teeth_up, teeth_lo):
        o.data.materials.clear(); o.data.materials.append(tmat)

    # ---- 5. BLAZING SPECTRAL SOUL-FIRE (Heart + Swirling Wisps + Piercing Eyes) ----
    fmat = bpy.data.materials.new(f"{NAME}_SoulFireMat")
    _, fbsdf, _ = get_bsdf(fmat)
    fbsdf.inputs['Base Color'].default_value = (0.08, 1.0, 0.76, 1.0)
    fbsdf.inputs['Emission Color'].default_value = (0.08, 1.0, 0.76, 1.0)
    fbsdf.inputs['Emission Strength'].default_value = 20.0
    for o in (heart, eyes):
        o.data.materials.clear(); o.data.materials.append(fmat)

    # ---- 6. DARKENED KERATIN / OBSIDIAN BLOOD-STAINED DEMON TALONS ----
    clmat = bpy.data.materials.new(f"{NAME}_TalonMat")
    clnt, clbsdf, _ = get_bsdf(clmat)
    cltc = clnt.nodes.new('ShaderNodeTexCoord')
    cln = clnt.nodes.new('ShaderNodeTexNoise'); cln.noise_type = 'RIDGED_MULTIFRACTAL'
    cln.inputs['Scale'].default_value = 55.0; cln.inputs['Detail'].default_value = 8.0
    clnt.links.new(cltc.outputs['Object'], cln.inputs['Vector'])
    clb = clnt.nodes.new('ShaderNodeBump'); clb.inputs['Strength'].default_value = 0.35; clb.inputs['Distance'].default_value = 0.004
    clnt.links.new(cln.outputs['Fac'], clb.inputs['Height'])
    clnt.links.new(clb.outputs['Normal'], clbsdf.inputs['Normal'])
    clbsdf.inputs['Base Color'].default_value = (0.028, 0.018, 0.015, 1.0)
    clbsdf.inputs['Roughness'].default_value = 0.18
    clbsdf.inputs['Coat Weight'].default_value = 0.85
    clbsdf.inputs['Coat Roughness'].default_value = 0.06
    talons.data.materials.clear(); talons.data.materials.append(clmat)

    # ---- 7. ANCIENT RUSTED DARK IRON ANKLE SHACKLES & CHAINS ----
    imat = bpy.data.materials.new(f"{NAME}_IronShackleMat")
    intree, ibsdf, _ = get_bsdf(imat)
    itc = intree.nodes.new('ShaderNodeTexCoord')
    irust = intree.nodes.new('ShaderNodeTexNoise'); irust.noise_type = 'FBM'
    irust.inputs['Scale'].default_value = 26.0; irust.inputs['Detail'].default_value = 9.0
    intree.links.new(itc.outputs['Object'], irust.inputs['Vector'])
    iramp = intree.nodes.new('ShaderNodeValToRGB')
    iramp.color_ramp.elements[0].position = 0.30; iramp.color_ramp.elements[0].color = (0.025, 0.022, 0.024, 1.0)  # Forged dark iron
    iramp.color_ramp.elements[1].position = 0.70; iramp.color_ramp.elements[1].color = (0.140, 0.048, 0.020, 1.0)  # Deep iron rust
    intree.links.new(irust.outputs['Fac'], iramp.inputs['Fac'])
    intree.links.new(iramp.outputs['Color'], ibsdf.inputs['Base Color'])
    ibump = intree.nodes.new('ShaderNodeBump'); ibump.inputs['Strength'].default_value = 0.45; ibump.inputs['Distance'].default_value = 0.005
    intree.links.new(irust.outputs['Fac'], ibump.inputs['Height'])
    intree.links.new(ibump.outputs['Normal'], ibsdf.inputs['Normal'])
    ibsdf.inputs['Metallic'].default_value = 0.82
    ibsdf.inputs['Roughness'].default_value = 0.48
    shackles.data.materials.clear(); shackles.data.materials.append(imat)


# ==============================================================================
# ARMATURE, PROXIMITY SKINNING, INTERNAL SOUL LIGHT & 'Boss_Reaper_CrossSlash'
# ==============================================================================
def build_rig_and_animate(lp_obj, sinews, teeth_up, teeth_lo, heart, eyes, shroud, shroud_vbones, talons, shackles, J, col):
    log(NAME, "Building AAA Bone Reaper Armature (with Jaw & Shroud) & baking 'Boss_Reaper_CrossSlash'...")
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

    b_pel = add_bone("Pelvis", J["pelvis"],    J["waist"])
    b_sp  = add_bone("Spine",  J["waist"],     J["chest"],     b_pel, True)
    b_ch  = add_bone("Chest",  J["chest"],     J["neck_base"], b_sp,  True)
    b_nk  = add_bone("Neck",   J["neck_base"], J["head_base"], b_ch,  True)
    b_hd  = add_bone("Head",   J["head_base"], J["snout_tip"], b_nk,  True)
    add_bone("Jaw",            J["jaw_hinge"], J["jaw_tip"],   b_hd,  False)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        bu = add_bone(f"UpperArm.{side}", M(J["sh_L"]),       M(J["el_L"]),       b_ch, False)
        bf = add_bone(f"Forearm.{side}",  M(J["el_L"]),       M(J["wr_L"]),       bu,   True)
        bs = add_bone(f"Scythe1.{side}",  M(J["wr_L"]),       M(J["scythe_mid"]), bf,   True)
        add_bone(f"Scythe2.{side}",       M(J["scythe_mid"]), M(J["scythe_tip"]), bs,   True)

        bt = add_bone(f"Thigh.{side}", M(J["hip_L"]),  M(J["knee_L"]), b_pel, False)
        bsh = add_bone(f"Shin.{side}", M(J["knee_L"]), M(J["hock_L"]), bt,    True)
        bh = add_bone(f"Hock.{side}",  M(J["hock_L"]), M(J["foot_L"]), bsh,   True)
        add_bone(f"Foot.{side}",       M(J["foot_L"]), M(J["toe_L"]),  bh,    True)

    bpy.ops.object.mode_set(mode='OBJECT')

    # Parent main body + sinews with automatic weights
    for obj in (lp_obj, sinews):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True); arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        select_only(obj)
        amod = next((m for m in obj.modifiers if m.type == 'ARMATURE'), None)
        if amod:
            bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)

    # Rigidly bind Heart, Eyes, Upper/Lower Teeth
    bind_rigid_object(heart,    arm_obj, "Chest")
    bind_rigid_object(eyes,     arm_obj, "Head")
    bind_rigid_object(teeth_up, arm_obj, "Head")
    bind_rigid_object(teeth_lo, arm_obj, "Jaw")

    # Left/Right side-aware rigid skinning for Demon Talons (Foot.L/R) & Rusted Shackles (Hock.L/R)!
    for obj_s, base_bone in ((talons, "Foot"), (shackles, "Hock")):
        select_only(obj_s)
        obj_s.vertex_groups.clear()
        vgL = obj_s.vertex_groups.new(name=f"{base_bone}.L")
        vgR = obj_s.vertex_groups.new(name=f"{base_bone}.R")
        for v in obj_s.data.vertices:
            (vgL if v.co.x >= 0.0 else vgR).add([v.index], 1.0, 'REPLACE')
        am_s = obj_s.modifiers.new("Armature", 'ARMATURE')
        am_s.object = arm_obj
        obj_s.parent = arm_obj

    # Skin Tattered Shroud cleanly to its anchor bones (Chest / Spine / Pelvis)
    select_only(shroud)
    shroud.vertex_groups.clear()
    for bname in ("Chest", "Spine", "Pelvis"):
        shroud.vertex_groups.new(name=bname)
    for vi, (bname, _v_eff) in enumerate(shroud_vbones):
        if vi < len(shroud.data.vertices):
            shroud.vertex_groups[bname].add([vi], 1.0, 'REPLACE')
    am_sh = shroud.modifiers.new("Armature", 'ARMATURE')
    am_sh.object = arm_obj
    bpy.ops.object.modifier_move_to_index(modifier=am_sh.name, index=0)
    shroud.parent = arm_obj

    # Add a Shape Key on Shroud for dramatic Cloth Wind & Attack Billow!
    shroud.shape_key_add(name="Basis", from_mix=False)
    sk_wind = shroud.shape_key_add(name="Shroud_Billow", from_mix=False)
    for vi, (bname, v_eff) in enumerate(shroud_vbones):
        if vi < len(sk_wind.data):
            co = sk_wind.data[vi].co
            billow = (v_eff ** 1.4)
            # Sweeps backward & flares outward dramatically on slash!
            sk_wind.data[vi].co = Vector((
                co.x + math.copysign(0.14 * billow, co.x if abs(co.x) > 0.02 else 0.0),
                co.y + 0.24 * billow,
                co.z + 0.12 * billow
            ))

    # Add REAL Internal Cyan Spectral Point Light inside the Hollow Ribcage!
    pl_data = bpy.data.lights.new("SoulHeart_InternalLight", type='POINT')
    pl_data.color = (0.08, 1.0, 0.78)
    pl_data.energy = 85.0
    pl_data.shadow_soft_size = 0.08
    pl_obj = bpy.data.objects.new("SoulHeart_InternalLight", pl_data)
    pl_obj.location = Vector((0.0, -0.02, 1.56))
    link_to_collection(pl_obj, col)
    pl_obj.parent = arm_obj
    pl_obj.parent_type = 'BONE'
    pl_obj.parent_bone = "Chest"
    # Compensate bone parent offset cleanly
    pl_obj.location = Vector((0.0, 0.0, 0.0))

    # ---- ANIMATE 'Boss_Reaper_CrossSlash' ----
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

    mat = bpy.data.materials.get(f"{NAME}_BoneMat")
    pulse_node = mat.node_tree.nodes.get("SoulPulse") if mat else None

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        wind  = smooth_pulse(t, center=0.45, width=0.18)
        slash = smooth_pulse(t, center=0.63, width=0.14)

        if pulse_node:
            pulse_node.outputs[0].default_value = 2.0 + 2.4 * br + 11.0 * slash
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        pl_data.energy = 65.0 + 35.0 * br + 120.0 * slash
        pl_data.keyframe_insert(data_path="energy", frame=f)

        # Animate tattered shroud billowing in spectral wind + explosive lunge flare!
        sk_wind.value = 0.25 + 0.18 * math.sin(2.0 * th - 0.6) + 0.72 * slash + 0.20 * wind
        sk_wind.keyframe_insert(data_path="value", frame=f)

        drop = 0.025 * br + 0.10 * slash
        set_loc("Pelvis", 0.02 * math.sin(th), -0.07 * slash, -drop, f)
        set_rot("Pelvis",  4.0 * br - 10.0 * wind + 14.0 * slash, 0.0, 4.0 * math.sin(th), f)
        set_rot("Spine",   6.0 * br - 12.0 * wind + 18.0 * slash, 0.0, 3.0 * math.sin(th - 0.3), f)
        set_rot("Chest",   6.0 * br - 14.0 * wind + 20.0 * slash, 0.0, 3.0 * math.sin(th - 0.6), f)
        set_rot("Neck",   -6.0 * br + 10.0 * wind - 12.0 * slash, 0.0, -6.0 * math.sin(th), f)
        set_rot("Head",   -4.0 * br +  8.0 * wind - 10.0 * slash, 6.0 * math.sin(th), -9.0 * math.sin(th - 0.4), f)
        # Skeletal jaw snaps wide open in an eerie silent shriek during the windup & cross-slash!
        set_rot("Jaw",     4.0 + 4.0 * br + 22.0 * wind + 34.0 * slash, 0.0, 0.0, f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            lag = 0.0 if side == "L" else 0.03
            sl = smooth_pulse(t, center=0.62 + lag, width=0.14)
            set_rot(f"UpperArm.{side}", -52.0 * wind + 44.0 * sl + 5.0 * br, 0.0, sgn * (46.0 * wind - 22.0 * sl), f)
            set_rot(f"Forearm.{side}",  -26.0 * wind - 22.0 * sl,            0.0, sgn * (-14.0 * sl), f)
            set_rot(f"Scythe1.{side}",  -16.0 * wind + 24.0 * sl,            0.0, 0.0, f)

            kf = 4.0 * br + 13.0 * slash
            set_rot(f"Thigh.{side}", -kf,       0.0, 0.0, f)
            set_rot(f"Shin.{side}",   kf * 1.4, 0.0, 0.0, f)
            set_rot(f"Hock.{side}",  -kf * 0.4, 0.0, 0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Boss_Reaper_CrossSlash"
    return arm_obj


def main():
    t0 = time.time()
    reset_scene(exposure=0.22)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_reaper_mesh(J, col_c)
    sinews, teeth_up, teeth_lo, heart, eyes, shroud, shroud_vbones, talons, shackles = create_boss_vfx_accessories(J, col_c)

    # 2048px High-Detail Cycles AO+Normal Bake on a crisp ~85k-quad cage!
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0110, bake_res=2048, ao_samples=24, norm_samples=12)
    build_materials(lp, sinews, teeth_up, teeth_lo, heart, eyes, shroud, talons, shackles, ao, norm)
    arm = build_rig_and_animate(lp, sinews, teeth_up, teeth_lo, heart, eyes, shroud, shroud_vbones, talons, shackles, J, col_c)

    # Grounded Wet Dark Basalt Arena Floor + Dramatic Dark-Fantasy Cinema Lighting!
    create_dark_arena_floor(col_s, radius=7.5, tint=(0.012, 0.016, 0.020), puddle_wetness=0.72)
    setup_boss_lights(
        col_s, target=(0, -0.08, 1.38),
        key_col=(1.0, 0.94, 0.86),
        rim1_col=(0.08, 1.0, 0.78),   # Spectral cyan-emerald rim light!
        rim2_col=(0.95, 0.32, 0.14),  # Distant ember/blood rim contrast!
        bg_col=(0.004, 0.006, 0.010),
        dist_scale=1.35
    )

    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, sinews, teeth_up, teeth_lo, heart, eyes, shroud, talons, shackles], OUT_DIR, col_s,
        cam_target=(0.0, -0.10, 1.32), cam_dist=4.55, cam_z=1.56, cam_base_ang=18.0, cam_lens=44.0,
        hero_frame=75,
        closeup_cam=((0.42, -1.68, 1.92), (0.0, -0.10, 1.80), 58.0, 12),
        still_samples=44, still_res=960
    )

    # Also render a dedicated Cycles Close-Up of the NEW AAA Demon Feet, Talons & Rusted Shackles!
    scene = bpy.context.scene
    sub_mod = lp.modifiers.get("RenderSubsurf")
    if sub_mod:
        sub_mod.render_levels = 0
    scene.render.use_motion_blur = False
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    fcam_d = bpy.data.cameras.new("FeetCloseUpCam"); fcam_d.lens = 55.0
    fcam = bpy.data.objects.new("FeetCloseUpCam", fcam_d)
    fcam.location = Vector((0.68, -1.18, 0.42))
    fcam.rotation_euler = (Vector((0.0, -0.06, 0.16)) - fcam.location).to_track_quat('-Z', 'Y').to_euler()
    link_to_collection(fcam, col_s)
    scene.camera = fcam
    scene.frame_set(12)
    fp_feet = os.path.join(OUT_DIR, f"{NAME}_preview_03_feet.png")
    scene.render.filepath = fp_feet
    bpy.ops.render.render(write_still=True)
    log(NAME, f"Rendered Cycles FEET CLOSE-UP -> {fp_feet}")
    log(NAME, f"AAA EDITION COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
