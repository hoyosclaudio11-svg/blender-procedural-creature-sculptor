"""
Action-RPG Mini-Boss #1 (v2.0 AAA Cinema Edition): Abyssal Broodmother Arachnid ('Boss01_AbyssalArachnid')
- Towering dark-fantasy armored demon spider with 8 overlapping-plate segmented legs!
- AAA Spider Legs & Feet: flared coxa armor collars, ridged femur plates, twin patella knee-horns,
  serrated tibia bristles & curved glossy obsidian tarsal spider-claws gripping the wet cavern floor!
- Terrifying Face: 8 multi-sized glossy amber-emerald predator eyes in SDF-carved brow sockets,
  armored chelicerae with curved obsidian venom fangs, serrated mantis-scythe pedipalps & 16 elastic
  translucent toxic-green venom & silk-web strands dripping from the fangs!
- Bulbous Translucent Acid-Green Venom Abdomen framed by overlapping chitin carapace ribs + 4 rear
  spinnerets + REAL Toxic-Green Point Light casting acid reflections on the wet basalt floor!
- 2048px Cycles AO+Normal Bake + Broken Wet Iridescent Chitin Shader + Close-Up, Idle, Action & MP4!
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

NAME = "Boss01_AbyssalArachnid"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    J = {
        "ceph":      Vector((0.0, -0.22, 0.72)),
        "head":      Vector((0.0, -0.60, 0.70)),
        "pedicel":   Vector((0.0,  0.14, 0.74)),
        "abdomen_1": Vector((0.0,  0.56, 0.88)),
        "abdomen_2": Vector((0.0,  1.12, 0.96)),
        "spinneret": Vector((0.0,  1.46, 0.86)),
        # Serrated Scythe Pedipalps
        "pedi_0":    Vector((0.20, -0.58, 0.68)),
        "pedi_1":    Vector((0.42, -0.84, 0.74)),
        "pedi_2":    Vector((0.28, -1.08, 0.48)),
        # Chelicerae venom fang bases
        "chel_0":    Vector((0.10, -0.70, 0.62)),
        "chel_1":    Vector((0.08, -0.80, 0.45)),
    }
    J["legs_L"] = [
        (Vector((0.26, -0.44, 0.72)), Vector((0.90, -0.94, 1.26)), Vector((1.24, -1.18, 0.64)), Vector((1.18, -1.26, 0.04))),
        (Vector((0.30, -0.24, 0.72)), Vector((1.00, -0.34, 1.28)), Vector((1.40, -0.38, 0.62)), Vector((1.36, -0.36, 0.04))),
        (Vector((0.30, -0.04, 0.72)), Vector((0.98,  0.22, 1.24)), Vector((1.38,  0.34, 0.60)), Vector((1.34,  0.42, 0.04))),
        (Vector((0.26,  0.14, 0.72)), Vector((0.84,  0.78, 1.22)), Vector((1.20,  1.08, 0.58)), Vector((1.16,  1.22, 0.04))),
    ]
    # 8 Multi-Sized Glossy Predator Eyes (4 per side)
    J["eyes_L"] = [
        (Vector((0.068, -0.735, 0.790)), 0.038),  # Huge primary hunting eye
        (Vector((0.142, -0.700, 0.778)), 0.028),  # Mid eye
        (Vector((0.195, -0.642, 0.762)), 0.022),  # Lateral sentinel eye
        (Vector((0.100, -0.698, 0.855)), 0.020),  # Upper crown eye
    ]
    return J


def build_arachnid_mesh(J, col):
    log(NAME, "Sculpting AAA 8-Legged Armored Broodmother Arachnid (overlapping plates, claws & sacs)...")
    sc = BMeshSculptor()

    # ==========================================================================
    # 1. OVERLAPPING CARAPACE CEPHALOTHORAX & SCULPTED BROW SHIELD
    # ==========================================================================
    sc.add_ellipsoid(J["ceph"], (0.37, 0.45, 0.24), (0.08, 0, 0), u_seg=24, v_seg=16)
    sc.add_ellipsoid(J["head"], (0.26, 0.24, 0.19), (0.14, 0, 0), u_seg=20, v_seg=14)
    # Armored Layered Dorsal Carapace Plates & Aggressive Crown Crest!
    sc.add_loft([Vector((0, -0.72, 0.84)), Vector((0, -0.40, 0.99)), Vector((0, 0.06, 0.94))],
                [(0.07, 0.18), (0.12, 0.28), (0.09, 0.22)], segs=16, subdiv=2)
    # Overhanging Armored Eye-Brow Visor Ridges!
    sc.add_loft([Vector((0.02, -0.74, 0.85)), Vector((0.14, -0.71, 0.85)), Vector((0.23, -0.62, 0.82))],
                [0.026, 0.032, 0.028], segs=10, subdiv=2, sym=True)
    for k in range(4):
        y_s = -0.44 + k * 0.18
        sc.add_loft([Vector((0.15, y_s, 0.88)), Vector((0.26, y_s + 0.12, 1.10))], [0.038, 0.008], segs=8, subdiv=2, sym=True)

    # ==========================================================================
    # 2. BULBOUS VENOM ABDOMEN WITH OVERLAPPING CHITIN RIBS & 4 SPINNERETS!
    # ==========================================================================
    sc.add_loft(
        [J["ceph"], J["pedicel"], J["abdomen_1"], J["abdomen_2"], J["spinneret"]],
        [(0.20, 0.26), (0.14, 0.15), (0.45, 0.54), (0.50, 0.58), (0.15, 0.17)],
        segs=24, subdiv=3, up_hint=Vector((0, 0, 1))
    )
    # 6 Heavy Armored Overlapping Dorsal Carapace Ribs arching over glowing soft venom sacs!
    for i in range(6):
        u = i / 5.0
        yc = 0.34 + u * 0.92
        zc = 1.14 + 0.19 * math.sin(u * math.pi)
        w  = 0.32 + 0.24 * math.sin(u * math.pi)
        sc.add_loft(
            [Vector((-w, yc + 0.08, zc - 0.18)), Vector((-w*0.5, yc + 0.02, zc + 0.04)),
             Vector((0.0, yc, zc + 0.15)), Vector((w*0.5, yc + 0.02, zc + 0.04)), Vector((w, yc + 0.08, zc - 0.18))],
            [0.032, 0.048, 0.062, 0.048, 0.032], segs=10, subdiv=2
        )
        # Twin dorsal chitin horns & central spine on each carapace rib!
        sc.add_loft([Vector((0, yc, zc + 0.12)), Vector((0, yc + 0.16, zc + 0.34))], [0.038, 0.008], segs=8, subdiv=2)
        if 1 <= i <= 4:
            sc.add_loft([Vector((w*0.65, yc+0.04, zc-0.02)), Vector((w*0.92, yc+0.16, zc+0.16))], [0.028, 0.007], segs=8, subdiv=1, sym=True)
    # Bulging Translucent Venom Sac Lobes protruding between the chitin ribs!
    sc.add_ellipsoid(Vector((0.38, 0.86, 0.86)), (0.26, 0.40, 0.26), (0.1, 0, -0.2), sym=True)
    sc.add_ellipsoid(Vector((0.28, 1.18, 0.94)), (0.20, 0.26, 0.22), (-0.1, 0, -0.15), sym=True)
    # 4 Articulated Rear Spinneret Silk-Glands!
    for sx, sz in ((0.08, 0.04), (0.05, -0.05)):
        sc.add_loft([J["spinneret"] + Vector((sx, 0, sz)), J["spinneret"] + Vector((sx*1.5, 0.18, sz-0.04))], [0.036, 0.012], segs=8, subdiv=1, sym=True)

    # ==========================================================================
    # 3. AAA 8 SEGMENTED ARMORED SPIDER LEGS WITH OVERLAPPING CUFFS & CLAW FEET!
    # ==========================================================================
    for idx, (p0, p1, p2, p3) in enumerate(J["legs_L"]):
        # Armored Coxa-Trochanter Double Hip Collar!
        sc.add_ellipsoid(p0, (0.105, 0.105, 0.095), sym=True)
        sc.add_ellipsoid(p0.lerp(p1, 0.14), (0.092, 0.092, 0.088), sym=True)
        # Sculpted Muscular Femur with Overlapping Chitin Armor Cuffs!
        sc.add_loft([p0, p0.lerp(p1, 0.35), p0.lerp(p1, 0.72), p1], [0.078, 0.092, 0.072, 0.064], segs=16, subdiv=2, sym=True)
        for uf in (0.35, 0.65):
            pf = p0.lerp(p1, uf)
            sc.add_ellipsoid(pf, (0.096, 0.090, 0.092), sym=True, u_seg=10, v_seg=6)
        # Patella Knee Shield + Twin Wicked Curved Knee Horns!
        sc.add_ellipsoid(p1, (0.078, 0.078, 0.082), sym=True)
        sc.add_loft([p1, p1 + Vector((0.05, 0.0, 0.22))], [0.036, 0.008], segs=8, subdiv=2, sym=True)
        sc.add_loft([p1 + Vector((0.02, 0, -0.02)), p1 + Vector((0.14, 0, 0.09))], [0.026, 0.007], segs=8, subdiv=1, sym=True)

        # Armored Serrated Tibia with 3 Outer Chitin Bristle Spurs!
        sc.add_loft([p1, p1.lerp(p2, 0.45), p2], [0.064, 0.056, 0.044], segs=14, subdiv=2, sym=True)
        for ut in (0.28, 0.54, 0.78):
            pt = p1.lerp(p2, ut)
            sc.add_loft([pt, pt + Vector((0.12, 0.0, 0.06))], [0.022, 0.006], segs=8, subdiv=1, sym=True)

        # Articulated Metatarsus Joint + Grounded Spider Foot Knuckle (curved obsidian claw attached separately!)
        sc.add_ellipsoid(p2, (0.052, 0.052, 0.052), sym=True)
        sc.add_loft([p2, p2.lerp(p3, 0.52), p3], [0.044, 0.032, 0.022], segs=12, subdiv=2, sym=True)
        # Tarsal ankle bristle & flared claw-root pad right above the wet floor!
        sc.add_ellipsoid(p3 + Vector((0, 0, 0.01)), (0.034, 0.034, 0.026), sym=True, u_seg=10, v_seg=6)

    # 2 Serrated Mantis-Scythe Pedipalps (with inner saw-teeth!)
    sc.add_loft([J["pedi_0"], J["pedi_1"], J["pedi_2"]], [0.062, 0.050, 0.014], segs=12, subdiv=2, sym=True)
    sc.add_ellipsoid(J["pedi_1"], (0.060, 0.060, 0.060), sym=True)
    for k in range(3):
        u = 0.25 + k * 0.25
        pp = J["pedi_1"].lerp(J["pedi_2"], u)
        sc.add_loft([pp, pp + Vector((-0.07, -0.02, -0.04))], [0.018, 0.005], segs=6, subdiv=1, sym=True)

    # 2 Heavy Armored Chelicerae Bases (curved obsidian venom fangs attached separately!)
    sc.add_loft([J["chel_0"], J["chel_0"].lerp(J["chel_1"], 0.72)], [0.068, 0.052], segs=12, subdiv=2, sym=True)

    hp = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0068, smooth_iters=2)

    # ---- CARVE DEEP SDF EYE SOCKETS FOR ALL 8 EYES! ----
    eye_cavs = [(pos + Vector((0, -0.008, 0)), (r*1.35, r*1.35, r*1.25), r*0.85) for pos, r in J["eyes_L"]]
    carve_sdf_cavities(hp, eye_cavs, sym=True)

    sculpt_highpoly_numpy(hp, style="chitin", crease_str=0.0074, detail_str=0.0046, sym=True)
    log(NAME, f"AAA HighPoly sculpted: {len(hp.data.vertices):,} verts")
    return hp


# ==============================================================================
# AAA VFX ACCESSORIES: 8 GLASSY EYES, OBSIDIAN FANGS & LEG CLAWS, VENOM SLIME!
# ==============================================================================
def create_arachnid_vfx_accessories(J, col):
    # 1. 8 GLOSSY GLASSY PREDATOR EYES
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        for pos, r in J["eyes_L"]:
            p = Vector((pos.x * side, pos.y, pos.z))
            bmesh.ops.create_uvsphere(bm_e, u_segments=22, v_segments=16, radius=1.0, matrix=Matrix.Translation(p) @ Matrix.Scale(r, 4))
    me = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_Eyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    # 2. CURVED GLOSSY OBSIDIAN VENOM FANGS (attached to Chelicerae)
    sc_f = BMeshSculptor()
    c_mid = J["chel_0"].lerp(J["chel_1"], 0.68)
    f1 = c_mid + Vector((0.02, -0.06, -0.10))
    f2 = c_mid + Vector((-0.05, -0.09, -0.22))
    sc_f.add_loft([c_mid, f1, f2], [0.032, 0.018, 0.003], segs=10, subdiv=2, sym=True)
    mf = bpy.data.meshes.new(f"{NAME}_VenomFangs_Mesh")
    bmesh.ops.recalc_face_normals(sc_f.bm, faces=sc_f.bm.faces)
    sc_f.bm.to_mesh(mf); sc_f.bm.free()
    fangs = bpy.data.objects.new(f"{NAME}_VenomFangs", mf); link_to_collection(fangs, col); set_smooth(fangs)

    # 3. 16 HOOKED OBSIDIAN SPIDER LEG CLAWS (2 curved claws gripping the wet floor on every leg!)
    sc_cl = BMeshSculptor()
    for p0, p1, p2, p3 in J["legs_L"]:
        out_dir = Vector((p3.x, p3.y, 0.0)).normalized()
        side_d  = Vector((-out_dir.y, out_dir.x, 0.0))
        for csgn in (-1.0, 1.0):
            c0 = p3 + Vector((0, 0, 0.018)) + side_d * (csgn * 0.018)
            c1 = c0 + out_dir * 0.055 + side_d * (csgn * 0.026) + Vector((0, 0, 0.010))
            c2 = c0 + out_dir * 0.115 + side_d * (csgn * 0.042) + Vector((0, 0, -0.014))
            sc_cl.add_loft([c0, c1, c2], [0.014, 0.009, 0.002], segs=8, subdiv=2, sym=True)
    mcl = bpy.data.meshes.new(f"{NAME}_LegClaws_Mesh")
    bmesh.ops.recalc_face_normals(sc_cl.bm, faces=sc_cl.bm.faces)
    sc_cl.bm.to_mesh(mcl); sc_cl.bm.free()
    leg_claws = bpy.data.objects.new(f"{NAME}_LegClaws", mcl); link_to_collection(leg_claws, col); set_smooth(leg_claws)

    # 4. 16 TRANSLUCENT GLOWING ACID-GREEN VENOM DRIPS & SILK-WEB STRANDS!
    sc_v = BMeshSculptor()
    # Dripping toxic venom strings from both curved fangs & mouth!
    for p0, dlen, sym in [
        (f2 + Vector((0.02, 0.02, 0.05)), 0.24, True),
        (f1 + Vector((0.00, -0.02, 0.0)), 0.20, True),
        (Vector((0.0, -0.76, 0.56)),      0.26, False),
        (J["pedi_2"] + Vector((0, 0, 0.02)), 0.22, True),
    ]:
        sc_v.add_loft([p0, p0 + Vector((0, -0.01, -dlen*0.55)), p0 + Vector((0, -0.015, -dlen))],
                      [0.009, 0.0035, 0.012], segs=8, subdiv=2, sym=sym)
    # Stretched acid-silk bridge strands between chelicerae and pedipalps!
    sc_v.add_loft([f1, f1.lerp(J["pedi_1"], 0.5) + Vector((0, 0, -0.04)), J["pedi_1"]], [0.006, 0.003, 0.006], segs=6, subdiv=2, sym=True)
    mv = bpy.data.meshes.new(f"{NAME}_VenomSlime_Mesh")
    bmesh.ops.recalc_face_normals(sc_v.bm, faces=sc_v.bm.faces)
    sc_v.bm.to_mesh(mv); sc_v.bm.free()
    venom_slime = bpy.data.objects.new(f"{NAME}_VenomSlime", mv); link_to_collection(venom_slime, col); set_smooth(venom_slime)

    return eyes, fangs, leg_claws, venom_slime


# ==============================================================================
# AAA IRIDESCENT OBSIDIAN CHITIN + TRANSLUCENT ACID VENOM SHADERS (2K BAKE!)
# ==============================================================================
def build_materials(lp_obj, eyes, fangs, leg_claws, venom_slime, ao_img, norm_img):
    mat = bpy.data.materials.new(f"{NAME}_ChitinMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1680, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1320, 320)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Deep Iridescent Black-Obsidian & Royal Venom-Violet Carapace Chitin!
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-940, 380)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.20; cr.elements[0].color = (0.004, 0.002, 0.008, 1.0)
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.068, 0.032, 0.105, 1.0)
    e1 = cr.elements.new(0.55); e1.color = (0.020, 0.010, 0.038, 1.0)
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Broken Wet Iridescent Chitin Specularity
    wet_n = nt.nodes.new('ShaderNodeTexNoise'); wet_n.inputs['Scale'].default_value = 14.0; wet_n.inputs['Detail'].default_value = 8.0
    wet_n.location = (-1320, 60)
    nt.links.new(tc.outputs['Object'], wet_n.inputs['Vector'])
    _, _, r1, r2, rout = new_mix_rgb(nt, 'MULTIPLY', factor=0.60, loc=(-940, 80))
    nt.links.new(ao.outputs['Color'], r1)
    nt.links.new(wet_n.outputs['Fac'], r2)

    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 120)
    rr.color_ramp.elements[0].position = 0.16; rr.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
    rr.color_ramp.elements[1].position = 0.68; rr.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1.0)
    nt.links.new(rout, rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Metallic'].default_value = 0.36
    bsdf.inputs['Coat Weight'].default_value = 0.94
    bsdf.inputs['Coat Roughness'].default_value = 0.05
    bsdf.inputs['Coat Tint'].default_value = (0.72, 0.45, 1.0, 1.0)
    bsdf.inputs['Subsurface Weight'].default_value = 0.22
    bsdf.inputs['Subsurface Radius'].default_value = (0.35, 1.0, 0.18)

    # Pulsing Toxic Acid-Green Bioluminescent Venom Veins ONLY on Abdomen Sacs (Y > 0.28) & Deep Grooves!
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1320, -180)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    abd_mask = nt.nodes.new('ShaderNodeMapRange'); abd_mask.clamp = True; abd_mask.location = (-1040, -160)
    abd_mask.inputs['From Min'].default_value = 0.28; abd_mask.inputs['From Max'].default_value = 0.65
    nt.links.new(sep.outputs['Y'], abd_mask.inputs['Value'])

    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 6.2; vor.location = (-1320, -380)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    vein = nt.nodes.new('ShaderNodeValToRGB'); vein.location = (-1040, -380)
    vein.color_ramp.elements[0].position = 0.00; vein.color_ramp.elements[0].color = (1, 1, 1, 1)
    vein.color_ramp.elements[1].position = 0.042; vein.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], vein.inputs['Fac'])

    mul1 = nt.nodes.new('ShaderNodeMath'); mul1.operation = 'MULTIPLY'; mul1.location = (-720, -240)
    nt.links.new(abd_mask.outputs['Result'], mul1.inputs[0])
    nt.links.new(vein.outputs['Color'],      mul1.inputs[1])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "VenomPulse"; pulse.outputs[0].default_value = 8.0
    pulse.location = (-720, -400)
    mul2 = nt.nodes.new('ShaderNodeMath'); mul2.operation = 'MULTIPLY'; mul2.location = (-440, -280)
    nt.links.new(mul1.outputs['Value'], mul2.inputs[0])
    nt.links.new(pulse.outputs[0],      mul2.inputs[1])

    bsdf.inputs['Emission Color'].default_value = (0.30, 1.0, 0.08, 1.0)
    nt.links.new(mul2.outputs['Value'], bsdf.inputs['Emission Strength'])

    # 2048px Normal Map + RIDGED_MULTIFRACTAL Micro-Pitted Chitin Bump!
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1320, -680)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.42; nmap.location = (-960, -680)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    ridged = nt.nodes.new('ShaderNodeTexNoise'); ridged.noise_type = 'RIDGED_MULTIFRACTAL'
    ridged.inputs['Scale'].default_value = 80.0; ridged.inputs['Detail'].default_value = 9.0
    ridged.location = (-960, -880)
    nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.34; bump.inputs['Distance'].default_value = 0.004
    bump.location = (-500, -720)
    nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(nmap.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # 8 Glossy Glassy Acid-Gold Spider Eyes
    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    _, ebsdf, _ = get_bsdf(emat)
    ebsdf.inputs['Base Color'].default_value = (0.02, 0.04, 0.01, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.01
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Emission Color'].default_value = (0.65, 1.0, 0.14, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 7.5
    eyes.data.materials.clear(); eyes.data.materials.append(emat)

    # Mirror-Black Obsidian Venom Fangs & Hooked Spider Claws
    fmat = bpy.data.materials.new(f"{NAME}_ObsidianFangMat")
    _, fbsdf, _ = get_bsdf(fmat)
    fbsdf.inputs['Base Color'].default_value = (0.012, 0.008, 0.016, 1.0)
    fbsdf.inputs['Roughness'].default_value = 0.08
    fbsdf.inputs['Metallic'].default_value = 0.25
    fbsdf.inputs['Coat Weight'].default_value = 1.0
    for o in (fangs, leg_claws):
        o.data.materials.clear(); o.data.materials.append(fmat)

    # Translucent Glowing Toxic-Green Venom & Silk Strands!
    vmat = bpy.data.materials.new(f"{NAME}_VenomSlimeMat")
    _, vbsdf, _ = get_bsdf(vmat)
    vbsdf.inputs['Base Color'].default_value = (0.65, 1.0, 0.35, 1.0)
    vbsdf.inputs['Roughness'].default_value = 0.02
    vbsdf.inputs['IOR'].default_value = 1.38
    vbsdf.inputs['Transmission Weight'].default_value = 0.90
    vbsdf.inputs['Coat Weight'].default_value = 1.0
    vbsdf.inputs['Emission Color'].default_value = (0.35, 1.0, 0.10, 1.0)
    vbsdf.inputs['Emission Strength'].default_value = 2.2
    venom_slime.data.materials.clear(); venom_slime.data.materials.append(vmat)


# ==============================================================================
# ARMATURE, SKINNING, TOXIC ABDOMEN LIGHT & 'Boss_Arachnid_Threat' ANIMATION
# ==============================================================================
def build_rig_and_animate(lp_obj, eyes, fangs, leg_claws, venom_slime, J, col):
    log(NAME, "Building AAA 8-Legged Arachnid Armature & baking 'Boss_Arachnid_Threat' animation...")
    arm_data = bpy.data.armatures.new(f"{NAME}_Armature")
    arm_obj = bpy.data.objects.new(f"{NAME}_Rig", arm_data)
    arm_obj.show_in_front = True
    link_to_collection(arm_obj, col)

    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name); b.head = head
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, -0.08, 0))
        if parent:
            b.parent = parent; b.use_connect = connect
        return b

    b_root = add_bone("Cephalothorax", J["ceph"], J["head"])
    b_abd1 = add_bone("Abdomen_01",    J["pedicel"], J["abdomen_1"], b_root, False)
    add_bone("Abdomen_02",             J["abdomen_1"], J["spinneret"], b_abd1, True)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        bp1 = add_bone(f"Pedipalp_01.{side}", M(J["pedi_0"]), M(J["pedi_1"]), b_root, False)
        add_bone(f"Pedipalp_02.{side}",       M(J["pedi_1"]), M(J["pedi_2"]), bp1,    True)
        add_bone(f"Chelicera.{side}",         M(J["chel_0"]), M(J["chel_1"]), b_root, False)

        for idx, (p0, p1, p2, p3) in enumerate(J["legs_L"], start=1):
            bf = add_bone(f"Leg{idx}_Femur.{side}",  M(p0), M(p1), b_root, False)
            bt = add_bone(f"Leg{idx}_Tibia.{side}",  M(p1), M(p2), bf,     True)
            add_bone(f"Leg{idx}_Tarsus.{side}",      M(p2), M(p3), bt,     True)

    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in (lp_obj, leg_claws):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True); arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        select_only(obj)
        amod = next((m for m in obj.modifiers if m.type == 'ARMATURE'), None)
        if amod:
            bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)

    bind_rigid_object(eyes, arm_obj, "Cephalothorax")

    # Component-aware binding of Venom Slime so drips move WITH Chelicerae & Pedipalps!
    select_only(venom_slime)
    venom_slime.vertex_groups.clear()
    vg_c  = venom_slime.vertex_groups.new(name="Cephalothorax")
    vg_cL = venom_slime.vertex_groups.new(name="Chelicera.L")
    vg_cR = venom_slime.vertex_groups.new(name="Chelicera.R")
    vg_pL = venom_slime.vertex_groups.new(name="Pedipalp_02.L")
    vg_pR = venom_slime.vertex_groups.new(name="Pedipalp_02.R")
    for v in venom_slime.data.vertices:
        ax = abs(v.co.x)
        if ax < 0.04:
            vg_c.add([v.index], 1.0, 'REPLACE')
        elif ax > 0.22:
            (vg_pL if v.co.x > 0 else vg_pR).add([v.index], 1.0, 'REPLACE')
        else:
            (vg_cL if v.co.x > 0 else vg_cR).add([v.index], 1.0, 'REPLACE')
    am_v = venom_slime.modifiers.new("Armature", 'ARMATURE'); am_v.object = arm_obj
    venom_slime.parent = arm_obj

    # Side-aware binding of Venom Fangs to Chelicera.L / Chelicera.R!
    select_only(fangs)
    fangs.vertex_groups.clear()
    vgL = fangs.vertex_groups.new(name="Chelicera.L")
    vgR = fangs.vertex_groups.new(name="Chelicera.R")
    for v in fangs.data.vertices:
        (vgL if v.co.x >= 0.0 else vgR).add([v.index], 1.0, 'REPLACE')
    am_f = fangs.modifiers.new("Armature", 'ARMATURE'); am_f.object = arm_obj
    fangs.parent = arm_obj

    # REAL Toxic Acid-Green Point Light pulsing beneath the Venom Abdomen onto the wet floor!
    pl_d = bpy.data.lights.new("VenomSac_Light", type='POINT')
    pl_d.color = (0.35, 1.0, 0.12)
    pl_d.energy = 85.0
    pl_d.shadow_soft_size = 0.20
    pl_o = bpy.data.objects.new("VenomSac_Light", pl_d)
    link_to_collection(pl_o, col)
    pl_o.parent = arm_obj; pl_o.parent_type = 'BONE'; pl_o.parent_bone = "Abdomen_01"
    pl_o.location = Vector((0.0, 0.15, -0.35))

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

    mat = bpy.data.materials.get(f"{NAME}_ChitinMat")
    pulse_node = mat.node_tree.nodes.get("VenomPulse") if mat else None

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        rear = smooth_pulse(t, center=0.60, width=0.26)
        snap = smooth_pulse(t, center=0.62, width=0.14)

        if pulse_node:
            pulse_node.outputs[0].default_value = 4.0 + 5.0 * br + 13.0 * rear
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)
        pl_d.energy = 65.0 + 35.0 * br + 120.0 * rear
        pl_d.keyframe_insert(data_path="energy", frame=f)

        set_loc("Cephalothorax", 0.02 * math.sin(th), -0.02 * br, -0.03 * br + 0.08 * rear, f)
        set_rot("Cephalothorax", -14.0 * rear + 3.0 * br, 2.5 * math.sin(th), 4.0 * math.sin(th), f)
        set_rot("Abdomen_01",     16.0 * rear - 6.0 * br, 0.0, 5.0 * math.sin(th - 0.5), f)
        set_rot("Abdomen_02",      8.0 * rear - 5.0 * br, 0.0, 4.0 * math.sin(th - 0.9), f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            lag = 0.0 if side == "L" else 0.05
            r_leg = smooth_pulse(t, center=0.58 + lag, width=0.25)
            set_rot(f"Leg1_Femur.{side}",  -32.0 * r_leg + 4.0 * br, 0.0, sgn * (12.0 * r_leg), f)
            set_rot(f"Leg1_Tibia.{side}",   24.0 * r_leg,            0.0, 0.0, f)
            set_rot(f"Leg1_Tarsus.{side}",  22.0 * r_leg,            0.0, 0.0, f)

            set_rot(f"Pedipalp_01.{side}", -28.0 * rear - 12.0 * snap, 0.0, sgn * (18.0 * rear - 14.0 * snap), f)
            set_rot(f"Pedipalp_02.{side}",  30.0 * rear + 22.0 * snap, 0.0, 0.0, f)
            set_rot(f"Chelicera.{side}",   -14.0 * rear + 18.0 * snap, 0.0, sgn * (12.0 * rear - 16.0 * snap), f)

            for idx in (2, 3, 4):
                comp = 10.0 * rear - 3.0 * br
                set_rot(f"Leg{idx}_Femur.{side}",  comp * 0.7, 0.0, sgn * (2.0 * math.sin(th + idx)), f)
                set_rot(f"Leg{idx}_Tibia.{side}", -comp * 1.1, 0.0, 0.0, f)
                set_rot(f"Leg{idx}_Tarsus.{side}", comp * 0.4, 0.0, 0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Boss_Arachnid_Threat"
    return arm_obj


def main():
    t0 = time.time()
    reset_scene(exposure=0.25)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_arachnid_mesh(J, col_c)
    eyes, fangs, leg_claws, venom_slime = create_arachnid_vfx_accessories(J, col_c)

    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0135, bake_res=2048, ao_samples=24, norm_samples=12)
    build_materials(lp, eyes, fangs, leg_claws, venom_slime, ao, norm)
    arm = build_rig_and_animate(lp, eyes, fangs, leg_claws, venom_slime, J, col_c)

    create_dark_arena_floor(col_s, radius=8.0, tint=(0.012, 0.018, 0.014), puddle_wetness=0.78)
    setup_boss_lights(
        col_s, target=(0, 0.10, 0.85),
        key_col=(0.94, 0.96, 1.0),
        rim1_col=(0.42, 1.0, 0.18),   # Toxic emerald rim!
        rim2_col=(0.75, 0.25, 1.0),   # Venom violet rim!
        bg_col=(0.005, 0.007, 0.010),
        dist_scale=1.20
    )

    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes, fangs, leg_claws, venom_slime], OUT_DIR, col_s,
        cam_target=(0.0, 0.05, 0.78), cam_dist=3.85, cam_z=1.55, cam_base_ang=26.0, cam_lens=40.0,
        hero_frame=72,
        closeup_cam=((0.55, -1.78, 0.98), (0.0, -0.62, 0.70), 54.0, 12),
        still_samples=44, still_res=960
    )
    log(NAME, f"AAA EDITION COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
