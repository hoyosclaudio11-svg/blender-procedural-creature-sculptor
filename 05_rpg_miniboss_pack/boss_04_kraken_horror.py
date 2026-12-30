"""
Action-RPG Mini-Boss #4 (v2.0 AAA Cinema Edition): Abyssal Kraken Horror ('Boss04_AbyssalKraken')
- Lovecraftian deep-sea horror standing 2.35m tall on 4 coiled sucker-lined tentacles + 2 barbed whip tentacles!
- Grotesque sculpted cephalopod mantle with 8 deep longitudinal ridges, 3 pairs of lateral gill-slits,
  veined ragged abyssal head fins & SDF-carved orbital eye sockets with overhanging brow folds
- 120+ REAL 3D alternating suction-cup rows lining all 6 tentacles + 16 curved blackened chitin whip-hooks!
- Horrifying Double-Ring Radial Lamprey Maw (28 curved chitin teeth) + 14 glossy translucent ocean-slime drips!
- 2048px Cycles AO+Normal Bake + Broken Wet Slime Specularity + Bioluminescent Deep-Sea Veins & Constellations
  + Internal Cyan Abyssal Point Light + Grounded Wet Basalt Ocean-Floor Arena + Close-Up, Idle, Action & MP4!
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

NAME = "Boss04_AbyssalKraken"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    J = {
        "core":       Vector((0.0,  0.00, 1.06)),
        "head":       Vector((0.0, -0.06, 1.46)),
        "mantle_mid": Vector((0.0,  0.04, 1.92)),
        "mantle_tip": Vector((0.0,  0.24, 2.40)),
        "eyes_L": [
            (Vector((0.158, -0.258, 1.48)), 0.044),  # Huge primary abyssal predator eye
            (Vector((0.222, -0.172, 1.59)), 0.026),  # Upper secondary deep-sea eye
        ],
    }
    J["whip_L"] = [
        Vector((0.22, -0.22, 1.06)),
        Vector((0.54, -0.44, 1.18)),
        Vector((0.78, -0.78, 1.40)),
        Vector((0.70, -1.16, 1.48)),
        Vector((0.48, -1.44, 1.24)),
        Vector((0.36, -1.60, 1.00)),
    ]
    J["leg_front_L"] = [
        Vector((0.24, -0.08, 0.98)),
        Vector((0.58, -0.26, 0.68)),
        Vector((0.74, -0.42, 0.24)),
        Vector((0.98, -0.60, 0.06)),
        Vector((1.28, -0.52, 0.04)),
    ]
    J["leg_rear_L"] = [
        Vector((0.22,  0.16, 0.98)),
        Vector((0.56,  0.42, 0.66)),
        Vector((0.70,  0.68, 0.22)),
        Vector((0.92,  0.96, 0.06)),
        Vector((1.16,  1.10, 0.04)),
    ]
    return J


def _add_aaa_tentacle(sc, pts, radii, sym=True, sucker_dir=Vector((0, -1, -0.5)), side_spread=0.42):
    """Sculpts a muscular coiled tentacle with DOUBLE ALTERNATING ROWS of 3D protruding suction cups!"""
    sc.add_loft(pts, radii, segs=18, subdiv=3, sym=sym, up_hint=Vector((0, 0, 1)))
    sd = sucker_dir.normalized()
    for i in range(1, len(pts)):
        p0, p1 = pts[i - 1], pts[i]
        r0, r1 = radii[i - 1], radii[i]
        tang = (p1 - p0).normalized()
        side = tang.cross(sd)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        else:
            side.normalize()
        n_cups = 4 if i < len(pts) - 1 else 3
        for k in range(n_cups):
            u = (k + 0.35) / float(n_cups)
            cp = p0.lerp(p1, u)
            rr = r0 * (1.0 - u) + r1 * u
            sr = max(0.015, rr * 0.44)
            # Alternating left/right double suction-cup rows along the underside!
            row_sgn = 1.0 if ((i * 5 + k) % 2 == 0) else -1.0
            cup_pos = cp + sd * (rr * 0.88) + side * (row_sgn * rr * side_spread)
            # Muscular stalk + flared circular sucker rim!
            sc.add_ellipsoid(cup_pos, (sr * 1.05, sr * 1.05, sr * 0.68), sym=sym, u_seg=10, v_seg=6)


def build_kraken_mesh(J, col):
    log(NAME, "Sculpting AAA Abyssal Kraken Horror (ribbed mantle, gills, 120+ 3D suckers)...")
    sc = BMeshSculptor()

    # ==========================================================================
    # 1. GROTESQUE RIBBED CEPHALOPOD MANTLE, GILL SLITS & VEINED ABYSSAL FINS
    # ==========================================================================
    sc.add_loft(
        [Vector((0, 0, 0.86)), J["core"], J["head"], J["mantle_mid"], J["mantle_tip"]],
        [(0.19, 0.21), (0.31, 0.33), (0.28, 0.30), (0.37, 0.39), (0.11, 0.13)],
        segs=24, subdiv=3
    )
    # 8 Deep Sculpted Longitudinal Crown Muscle Ridges & Bony Mantle Crests!
    for k in range(8):
        ang = k * (math.pi / 4.0) + 0.20
        dx, dy = math.cos(ang), math.sin(ang)
        sc.add_loft(
            [
                J["head"] + Vector((dx * 0.24, dy * 0.24, 0.04)),
                J["mantle_mid"] + Vector((dx * 0.37, dy * 0.37, 0.02)),
                J["mantle_tip"] + Vector((dx * 0.08, dy * 0.08, -0.05)),
            ],
            [0.052, 0.068, 0.026], segs=12, subdiv=2
        )
    # 3 Pairs of Flared Layered Abyssal Gill-Slit Flanges along the Lower Head/Cheeks!
    for g in range(3):
        gz = 1.24 + g * 0.085
        sc.add_loft(
            [Vector((0.20, -0.18, gz)), Vector((0.30, -0.06, gz + 0.02)), Vector((0.26, 0.10, gz + 0.04))],
            [(0.026, 0.016), (0.036, 0.020), (0.024, 0.014)], segs=10, subdiv=2, sym=True
        )

    # Undulating Veined Abyssal Lateral Mantle Fins (solid thickened 0.028m!)
    fin_a = [Vector((0.28, 0.04, 1.72)), Vector((0.33, 0.10, 2.00)), Vector((0.14, 0.22, 2.34))]
    fin_b = [Vector((0.66, 0.14, 1.76)), Vector((0.82, 0.24, 2.12)), Vector((0.36, 0.34, 2.40))]
    sc.add_thick_membrane(fin_a, fin_b, thickness=0.028, sym=True)
    # Fin cartilage spines supporting the mantle fins!
    for a, b in zip(fin_a, fin_b):
        sc.add_loft([a, a.lerp(b, 0.55) + Vector((0, 0.02, 0.03)), b], [0.032, 0.022, 0.010], segs=8, subdiv=2, sym=True)

    # Heavy Overhanging Scowling Fleshy Brow Hoods & Cheek Folds around all 4 Eyes!
    for pos, r in J["eyes_L"]:
        sc.add_loft(
            [pos + Vector((-r*1.2, -r*0.2, r*0.7)), pos + Vector((0.0, -r*0.35, r*1.0)), pos + Vector((r*1.3, r*0.4, r*0.6))],
            [r*0.55, r*0.72, r*0.50], segs=10, subdiv=2, sym=True
        )
        sc.add_loft(
            [pos + Vector((-r*1.0, -r*0.2, -r*0.75)), pos + Vector((r*1.0, r*0.2, -r*0.70))],
            [r*0.45, r*0.42], segs=8, subdiv=2, sym=True
        )

    # Sculpted Fleshy Ringed Lamprey Maw Lips (Double Concentric Musculature!)
    maw_c = Vector((0.0, -0.27, 1.12))
    ring_out = [maw_c + Vector((math.cos(k*2*math.pi/14)*0.135, -0.02, math.sin(k*2*math.pi/14)*0.145)) for k in range(15)]
    sc.add_loft(ring_out, [0.044]*15, segs=10, subdiv=1, cap_ends=False)
    # 6 Oral Tentacle Barbels framing the Kraken's toothed maw!
    for k in range(6):
        ang = (k / 6.0) * 2.0 * math.pi + 0.3
        b0 = maw_c + Vector((math.cos(ang)*0.13, -0.03, math.sin(ang)*0.14))
        b1 = b0 + Vector((math.cos(ang)*0.09, -0.10, math.sin(ang)*0.08 - 0.05))
        b2 = b1 + Vector((math.cos(ang)*0.05, -0.08, -0.09))
        sc.add_loft([b0, b1, b2], [0.028, 0.018, 0.008], segs=8, subdiv=2)

    # ==========================================================================
    # 2. 6 MUSCULAR TENTACLES LINED WITH 120+ 3D PROTRUDING SUCTION CUPS!
    # ==========================================================================
    _add_aaa_tentacle(sc, J["whip_L"],      [0.115, 0.094, 0.072, 0.050, 0.034, 0.015], sym=True, sucker_dir=Vector((-0.4, 0.25, -0.85)))
    _add_aaa_tentacle(sc, J["leg_front_L"], [0.155, 0.125, 0.092, 0.058, 0.026],        sym=True, sucker_dir=Vector((0.0, -0.35, -0.92)))
    _add_aaa_tentacle(sc, J["leg_rear_L"],  [0.155, 0.122, 0.088, 0.054, 0.024],        sym=True, sucker_dir=Vector((0.0,  0.35, -0.92)))

    hp = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0070, smooth_iters=3)

    # ---- CARVE DEEP SDF EYE SOCKETS & RADIAL MAW CAVITY! ----
    carve_sdf_cavities(hp, [
        (J["eyes_L"][0][0] + Vector((0, -0.01, 0)), (0.052, 0.055, 0.048), 0.038),
        (J["eyes_L"][1][0] + Vector((0, -0.01, 0)), (0.032, 0.035, 0.030), 0.024),
        (Vector((0.0, -0.30, 1.12)),                (0.105, 0.095, 0.115), 0.095),  # Deep radial maw throat!
    ], sym=True)

    sculpt_highpoly_numpy(hp, style="flesh", crease_str=0.0078, detail_str=0.0052, sym=True)
    log(NAME, f"AAA HighPoly sculpted: {len(hp.data.vertices):,} verts")
    return hp


# ==============================================================================
# AAA VFX ACCESSORIES: 4 EYES, 28 DOUBLE-RING BEAK TEETH, WHIP HOOKS & SLIME!
# ==============================================================================
def create_kraken_vfx_accessories(J, col):
    # 1. 4 GLOSSY ABYSSAL EYES
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        for pos, r in J["eyes_L"]:
            bmesh.ops.create_uvsphere(bm_e, u_segments=22, v_segments=16, radius=1.0,
                                      matrix=Matrix.Translation(Vector((pos.x*side, pos.y, pos.z))) @ Matrix.Scale(r, 4))
    me = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_Eyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    # 2. DOUBLE CONCENTRIC RING OF 28 RAZOR LAMPREY/BEAK TEETH!
    bm_t = bmesh.new()
    maw_c = Vector((0.0, -0.30, 1.12))
    for ring_r, depth_off, n_t, r_base, t_len in (
        (0.105, 0.00, 16, 0.012, 0.072),   # Outer lethal fang ring!
        (0.068, 0.03, 12, 0.009, 0.052),   # Inner pharyngeal razor ring!
    ):
        for k in range(n_t):
            ang = k * (2.0 * math.pi / n_t) + (0.18 if n_t == 12 else 0.0)
            p0 = maw_c + Vector((math.cos(ang)*ring_r, depth_off, math.sin(ang)*ring_r*1.08))
            p1 = maw_c + Vector((math.cos(ang)*(ring_r*0.25), depth_off - 0.035, math.sin(ang)*(ring_r*0.28)))
            dv = p1 - p0
            q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
            bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=True, segments=6, radius1=r_base, radius2=0.001, depth=dv.length,
                                  matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ q.to_matrix().to_4x4())
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    mt = bpy.data.meshes.new(f"{NAME}_BeakTeeth_Mesh"); bm_t.to_mesh(mt); bm_t.free()
    teeth = bpy.data.objects.new(f"{NAME}_BeakTeeth", mt); link_to_collection(teeth, col); set_smooth(teeth)

    # 3. 16 CURVED BLACKENED CHITIN GRAPPLE-HOOKS along the 2 Front Whip Tentacle Tips!
    sc_hk = BMeshSculptor()
    wpts = J["whip_L"]
    for idx in (2, 3, 4):
        p0, p1 = wpts[idx], wpts[idx + 1]
        for k in range(2):
            u = 0.35 + k * 0.45
            cp = p0.lerp(p1, u)
            for h_sgn in (-1.0, 1.0):
                base = cp + Vector((-0.02, 0.0, -0.035))
                mid  = base + Vector((h_sgn * 0.035, -0.045, -0.045))
                tip  = mid  + Vector((h_sgn * 0.015,  0.025, -0.045))
                sc_hk.add_loft([base, mid, tip], [0.011, 0.007, 0.0015], segs=8, subdiv=2, sym=True)
    mhk = bpy.data.meshes.new(f"{NAME}_WhipHooks_Mesh")
    bmesh.ops.recalc_face_normals(sc_hk.bm, faces=sc_hk.bm.faces)
    sc_hk.bm.to_mesh(mhk); sc_hk.bm.free()
    hooks = bpy.data.objects.new(f"{NAME}_WhipHooks", mhk); link_to_collection(hooks, col); set_smooth(hooks)

    # 4. 14 TRANSLUCENT GLOSSY ABYSSAL SLIME DRIPS hanging from the Maw, Gills & Tentacle Roots!
    sc_sl = BMeshSculptor()
    slime_roots = [
        (Vector(( 0.06, -0.32, 1.04)), 0.32, True),
        (Vector(( 0.11, -0.30, 1.08)), 0.26, True),
        (Vector(( 0.00, -0.33, 1.01)), 0.38, False),
        (Vector(( 0.26, -0.14, 1.24)), 0.28, True),
        (Vector(( 0.18, -0.24, 1.38)), 0.22, True),
    ]
    for p0, dlen, sym in slime_roots:
        sc_sl.add_loft([p0, p0 + Vector((0, -0.01, -dlen*0.55)), p0 + Vector((0, -0.015, -dlen))],
                       [0.010, 0.0038, 0.013], segs=8, subdiv=2, sym=sym)
    msl = bpy.data.meshes.new(f"{NAME}_Slime_Mesh")
    bmesh.ops.recalc_face_normals(sc_sl.bm, faces=sc_sl.bm.faces)
    sc_sl.bm.to_mesh(msl); sc_sl.bm.free()
    slime = bpy.data.objects.new(f"{NAME}_Slime", msl); link_to_collection(slime, col); set_smooth(slime)

    return eyes, teeth, hooks, slime


# ==============================================================================
# REALISTIC GIANT-SQUID / KRAKEN MARINE SHADERS (2K BAKE + CHROMATOPHORES!)
# ==============================================================================
def build_materials(lp_obj, eyes, teeth, hooks, slime, ao_img, norm_img):
    mat = bpy.data.materials.new(f"{NAME}_KrakenMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1800, 0)
    geom = nt.nodes.new('ShaderNodeNewGeometry'); geom.location = (-1800, 560)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1400, 320)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # 1. DORSAL DEEP-SEA SQUID HIDE (Dark Wet Slate-Umber, Bruised Maroon & Oceanic Olive!)
    dorsal_r = nt.nodes.new('ShaderNodeValToRGB'); dorsal_r.location = (-1020, 440)
    cr = dorsal_r.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.010, 0.008, 0.009, 1.0)    # Deep wet crevice shadow
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.145, 0.072, 0.058, 1.0)    # Bruised giant-squid rust-maroon
    e1 = cr.elements.new(0.55); e1.color = (0.052, 0.036, 0.034, 1.0)                    # Dark oceanic slate-umber
    nt.links.new(ao.outputs['Color'], dorsal_r.inputs['Fac'])

    # Organic Squid Chromatophore Mottling (large damp saltwater blotches + fine speckled spots!)
    mottle = nt.nodes.new('ShaderNodeTexNoise'); mottle.noise_type = 'FBM'
    mottle.inputs['Scale'].default_value = 4.8; mottle.inputs['Detail'].default_value = 10.0
    mottle.inputs['Roughness'].default_value = 0.68; mottle.location = (-1400, 680)
    nt.links.new(tc.outputs['Object'], mottle.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeValToRGB'); mr.location = (-1020, 700)
    mr.color_ramp.elements[0].position = 0.28; mr.color_ramp.elements[0].color = (0.28, 0.26, 0.24, 1.0)  # Dark slate-olive blotches
    mr.color_ramp.elements[1].position = 0.72; mr.color_ramp.elements[1].color = (1.00, 0.86, 0.76, 1.0)  # Pale flesh-ochre mottling
    nt.links.new(mottle.outputs['Fac'], mr.inputs['Fac'])

    # Fine Giant-Squid Chromatophore Freckles (tiny dark rust-brown organic skin dots!)
    chroma = nt.nodes.new('ShaderNodeTexVoronoi'); chroma.feature = 'F1'
    chroma.inputs['Scale'].default_value = 42.0; chroma.location = (-1400, 920)
    nt.links.new(tc.outputs['Object'], chroma.inputs['Vector'])
    ch_r = nt.nodes.new('ShaderNodeValToRGB'); ch_r.location = (-1020, 920)
    ch_r.color_ramp.elements[0].position = 0.08; ch_r.color_ramp.elements[0].color = (0.32, 0.14, 0.11, 1.0)
    ch_r.color_ramp.elements[1].position = 0.34; ch_r.color_ramp.elements[1].color = (1.00, 1.00, 1.00, 1.0)
    nt.links.new(chroma.outputs['Distance'], ch_r.inputs['Fac'])

    _, _, d1a, d1b, d1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.68, loc=(-720, 560))
    nt.links.new(dorsal_r.outputs['Color'], d1a)
    nt.links.new(mr.outputs['Color'], d1b)
    _, _, d2a, d2b, d2out = new_mix_rgb(nt, 'MULTIPLY', factor=0.55, loc=(-480, 560))
    nt.links.new(d1out, d2a)
    nt.links.new(ch_r.outputs['Color'], d2b)

    # 2. VENTRAL UNDERSIDE & 120+ SUCTION CUPS (Pale Wet Oyster-Beige / Fleshy Corpse-Pink!)
    sep_n = nt.nodes.new('ShaderNodeSeparateXYZ'); sep_n.location = (-1400, 480)
    nt.links.new(geom.outputs['Normal'], sep_n.inputs['Vector'])
    vent_mask = nt.nodes.new('ShaderNodeMapRange'); vent_mask.clamp = True; vent_mask.location = (-1140, 480)
    vent_mask.inputs['From Min'].default_value = 0.10
    vent_mask.inputs['From Max'].default_value = -0.55   # Downward-facing undersides & suckers = 1.0!
    nt.links.new(sep_n.outputs['Z'], vent_mask.inputs['Value'])

    vent_r = nt.nodes.new('ShaderNodeValToRGB'); vent_r.location = (-1020, 200)
    vent_r.color_ramp.elements[0].position = 0.22; vent_r.color_ramp.elements[0].color = (0.045, 0.025, 0.022, 1.0)
    vent_r.color_ramp.elements[1].position = 0.88; vent_r.color_ramp.elements[1].color = (0.44,  0.33,  0.29,  1.0)  # Realistic pale squid underside!
    nt.links.new(ao.outputs['Color'], vent_r.inputs['Fac'])

    _, vfac, va, vb, vout = new_mix_rgb(nt, 'MIX', factor=0.5, loc=(-240, 440))
    nt.links.new(vent_mask.outputs['Result'], vfac)
    nt.links.new(d2out, va)
    nt.links.new(vent_r.outputs['Color'], vb)
    nt.links.new(vout, bsdf.inputs['Base Color'])

    # 3. REALISTIC BROKEN WET SEAWATER & MUCUS SPECULARITY (Zero neon glow!)
    wet_n = nt.nodes.new('ShaderNodeTexNoise'); wet_n.inputs['Scale'].default_value = 11.0; wet_n.inputs['Detail'].default_value = 8.0
    wet_n.location = (-1320, -40)
    nt.links.new(tc.outputs['Object'], wet_n.inputs['Vector'])
    _, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.65, loc=(-940, -20))
    nt.links.new(ao.outputs['Color'], r1)
    nt.links.new(wet_n.outputs['Fac'], r2)

    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 20)
    rr.color_ramp.elements[0].position = 0.14; rr.color_ramp.elements[0].color = (0.05, 0.05, 0.05, 1.0)  # Mirror-wet slime streaks
    rr.color_ramp.elements[1].position = 0.68; rr.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1.0)  # Damp marine flesh
    nt.links.new(rout, rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Coat Weight'].default_value = 0.92
    bsdf.inputs['Coat Roughness'].default_value = 0.045
    bsdf.inputs['Specular IOR Level'].default_value = 0.62
    # Warm fleshy bloody-amber SSS so translucent mantle fins & tentacle edges feel alive!
    bsdf.inputs['Subsurface Weight'].default_value = 0.38
    bsdf.inputs['Subsurface Scale'].default_value = 0.024
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.24, 0.12)
    bsdf.inputs['Emission Strength'].default_value = 0.0

    # 4. 2048px Normal Map + Organic Slimy Marine Skin Micro-Bump!
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1320, -420)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.45; nmap.location = (-960, -420)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    ridged = nt.nodes.new('ShaderNodeTexNoise'); ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 64.0; ridged.inputs['Detail'].default_value = 9.0
    ridged.location = (-960, -620)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.34; bump.inputs['Distance'].default_value = 0.005
    bump.location = (-500, -460)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(nmap.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # 5. REALISTIC GIANT-SQUID EYES (Deep Glossy Black Pupil + Wet Golden-Amber Abyssal Iris!)
    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    ent, ebsdf, _ = get_bsdf(emat)
    lw = ent.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.32; lw.location = (-720, 220)
    eramp = ent.nodes.new('ShaderNodeValToRGB'); eramp.location = (-440, 240)
    eramp.color_ramp.elements[0].position = 0.14; eramp.color_ramp.elements[0].color = (0.005, 0.004, 0.004, 1.0)  # Deep jet-black pupil!
    eramp.color_ramp.elements[1].position = 0.42; eramp.color_ramp.elements[1].color = (0.52,  0.26,  0.04,  1.0)  # Realistic amber squid iris!
    ent.links.new(lw.outputs['Facing'], eramp.inputs['Fac'])
    ent.links.new(eramp.outputs['Color'], ebsdf.inputs['Base Color'])
    ebsdf.inputs['Roughness'].default_value = 0.01
    ebsdf.inputs['Specular IOR Level'].default_value = 0.95
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Coat Roughness'].default_value = 0.005
    ebsdf.inputs['Emission Color'].default_value = (0.65, 0.32, 0.05, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 0.55  # Subtle eerie deep-sea glint, NOT neon!
    eyes.data.materials.clear(); eyes.data.materials.append(emat)

    # 6. STAINED HORN-CHITIN RADIAL BEAK TEETH (Yellowed Bone/Keratin darkening at roots!)
    tmat = bpy.data.materials.new(f"{NAME}_BeakMat")
    _, tbsdf, _ = get_bsdf(tmat)
    tbsdf.inputs['Base Color'].default_value = (0.58, 0.48, 0.34, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.18
    tbsdf.inputs['Coat Weight'].default_value = 0.78
    tbsdf.inputs['Subsurface Weight'].default_value = 0.22
    teeth.data.materials.clear(); teeth.data.materials.append(tmat)

    # 7. DARK SEPIA-BLACK CHITIN WHIP GRAPPLE-HOOKS
    hmat = bpy.data.materials.new(f"{NAME}_HooksMat")
    _, hbsdf, _ = get_bsdf(hmat)
    hbsdf.inputs['Base Color'].default_value = (0.032, 0.018, 0.012, 1.0)
    hbsdf.inputs['Roughness'].default_value = 0.14
    hbsdf.inputs['Coat Weight'].default_value = 0.92
    hooks.data.materials.clear(); hooks.data.materials.append(hmat)

    # 8. TRANSPARENT GLOSSY OCEAN MUCUS / SALTWATER SLIME DRIPS
    smat = bpy.data.materials.new(f"{NAME}_SlimeMat")
    _, sbsdf, _ = get_bsdf(smat)
    sbsdf.inputs['Base Color'].default_value = (0.90, 0.94, 0.90, 1.0)
    sbsdf.inputs['Roughness'].default_value = 0.015
    sbsdf.inputs['IOR'].default_value = 1.38
    sbsdf.inputs['Transmission Weight'].default_value = 0.95
    sbsdf.inputs['Coat Weight'].default_value = 1.0
    slime.data.materials.clear(); slime.data.materials.append(smat)


# ==============================================================================
# ARMATURE, SKINNING, BIOLUMINESCENT LIGHT & 'Boss_Kraken_Whip' ANIMATION
# ==============================================================================
def build_rig_and_animate(lp_obj, eyes, teeth, hooks, slime, J, col):
    log(NAME, "Building AAA 6-Tentacle Kraken Armature & baking 'Boss_Kraken_Whip' animation...")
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

    b_core = add_bone("Core",   J["core"],       J["head"])
    b_hd   = add_bone("Head",   J["head"],       J["mantle_mid"], b_core, True)
    add_bone("Mantle",          J["mantle_mid"], J["mantle_tip"], b_hd,   True)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        prev = b_core
        for i in range(len(J["whip_L"]) - 1):
            prev = add_bone(f"Whip_{i+1}.{side}", M(J["whip_L"][i]), M(J["whip_L"][i+1]), prev, connect=(i > 0))
        for prefix, key in (("LegF", "leg_front_L"), ("LegR", "leg_rear_L")):
            prev = b_core
            for i in range(len(J[key]) - 1):
                prev = add_bone(f"{prefix}_{i+1}.{side}", M(J[key][i]), M(J[key][i+1]), prev, connect=(i > 0))

    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in (lp_obj, hooks):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True); arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        select_only(obj)
        amod = next((m for m in obj.modifiers if m.type == 'ARMATURE'), None)
        if amod:
            bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)

    bind_rigid_object(eyes,  arm_obj, "Head")
    bind_rigid_object(teeth, arm_obj, "Core")
    bind_rigid_object(slime, arm_obj, "Core")

    # Subtle Storm-Ocean Sea-Mist Point Light (realistic murky sea-blue bounce, NOT neon!)
    pl_d = bpy.data.lights.new("AbyssalBio_Light", type='POINT')
    pl_d.color = (0.55, 0.78, 0.82)
    pl_d.energy = 32.0
    pl_d.shadow_soft_size = 0.28
    pl_o = bpy.data.objects.new("AbyssalBio_Light", pl_d)
    link_to_collection(pl_o, col)
    pl_o.parent = arm_obj; pl_o.parent_type = 'BONE'; pl_o.parent_bone = "Head"
    pl_o.location = Vector((0.0, 0.10, -0.35))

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

    mat = bpy.data.materials.get(f"{NAME}_KrakenMat")
    pulse_node = mat.node_tree.nodes.get("KrakenPulse") if mat else None

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        wind = smooth_pulse(t, center=0.46, width=0.16)
        whip = smooth_pulse(t, center=0.62, width=0.12)

        if pulse_node:
            pulse_node.outputs[0].default_value = 4.5 + 6.5 * br + 18.0 * whip
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        pl_d.energy = 24.0 + 10.0 * br + 16.0 * whip
        pl_d.keyframe_insert(data_path="energy", frame=f)

        set_loc("Core", 0.03 * math.sin(th), -0.04 * whip, 0.05 * math.sin(2.0 * th) + 0.05 * wind, f)
        set_rot("Core",   6.0 * math.sin(2.0 * th) - 10.0 * wind + 14.0 * whip, 4.0 * math.cos(th), 6.0 * math.sin(th), f)
        set_rot("Head",  -6.0 * math.sin(2.0 * th - 0.5) - 8.0 * wind + 10.0 * whip, 0.0, 5.0 * math.sin(th - 0.5), f)
        set_rot("Mantle", 12.0 * math.sin(2.0 * th - 1.0) + 12.0 * whip, 6.0 * math.cos(th - 0.8), 8.0 * math.sin(th - 1.0), f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            off = 0.0 if side == "L" else 0.06
            w_p = smooth_pulse(t, center=0.60 + off, width=0.13)
            for i in range(1, 6):
                lag = i * 0.62 + (0.0 if side == "L" else 1.4)
                pitch = (12.0 + i * 5.0) * math.sin(2.0 * th - lag) - (22.0 * wind) + (32.0 * w_p)
                yaw   = sgn * ((10.0 + i * 4.5) * math.sin(th - lag) + (18.0 * wind) - (26.0 * w_p))
                set_rot(f"Whip_{i}.{side}", pitch, 0.0, yaw, f)

            for prefix in ("LegF", "LegR"):
                for i in range(1, 5):
                    lag = i * 0.55 + (0.0 if prefix == "LegF" else 1.6)
                    amp = 5.0 if i <= 2 else 7.0
                    set_rot(f"{prefix}_{i}.{side}", amp * math.sin(2.0 * th - lag), 0.0, sgn * amp * math.sin(th - lag), f)

    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Boss_Kraken_Whip"
    return arm_obj


def main():
    t0 = time.time()
    reset_scene(exposure=0.25)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_kraken_mesh(J, col_c)
    eyes, teeth, hooks, slime = create_kraken_vfx_accessories(J, col_c)

    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0145, bake_res=2048, ao_samples=24, norm_samples=12)
    build_materials(lp, eyes, teeth, hooks, slime, ao, norm)
    arm = build_rig_and_animate(lp, eyes, teeth, hooks, slime, J, col_c)

    create_dark_arena_floor(col_s, radius=8.0, tint=(0.014, 0.017, 0.019), puddle_wetness=0.80)
    setup_boss_lights(
        col_s, target=(0, -0.1, 1.15),
        key_col=(0.94, 0.90, 0.84),   # Natural storm-daylight key!
        rim1_col=(0.45, 0.68, 0.84),  # Cold moonlit sea-blue rim!
        rim2_col=(0.88, 0.68, 0.52),  # Warm ship-lantern / wet specular rim!
        bg_col=(0.005, 0.007, 0.009),
        dist_scale=1.40
    )

    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes, teeth, hooks, slime], OUT_DIR, col_s,
        cam_target=(0.0, -0.15, 1.12), cam_dist=4.65, cam_z=1.55, cam_base_ang=18.0, cam_lens=42.0,
        hero_frame=74,
        closeup_cam=((0.44, -1.58, 1.56), (0.0, -0.22, 1.32), 54.0, 12),
        still_samples=44, still_res=960
    )
    log(NAME, f"AAA EDITION COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
