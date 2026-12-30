"""
Action-RPG Mini-Boss #1: Abyssal Broodmother Arachnid ('Boss01_AbyssalArachnid')
- 8 articulated armored spider legs + 2 scythe pedipalps + venomous chelicerae fangs
- Massive bulbous abdomen with pulsing toxic-violet/emerald bioluminescent venom sac
- 8 glowing arachnid eyes in a predatory cluster
- Animation ('Boss_Arachnid_Threat', 120f @ 24fps): Rears up lifting front legs & scythe
  pedipalps menacingly while 6 rear legs stay firmly planted, venom sac pulses & fangs snap!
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
    retopo_and_bake, bind_rigid_object, setup_boss_lights, smooth_pulse, bio_breath,
    render_boss_pack_outputs
)

NAME = "Boss01_AbyssalArachnid"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    J = {
        "ceph":      Vector((0.0, -0.22, 0.72)),
        "head":      Vector((0.0, -0.58, 0.70)),
        "pedicel":   Vector((0.0,  0.14, 0.74)),
        "abdomen_1": Vector((0.0,  0.56, 0.88)),
        "abdomen_2": Vector((0.0,  1.10, 0.96)),
        "spinneret": Vector((0.0,  1.42, 0.86)),
        # Scythe pedipalps (L side, mirrored to R)
        "pedi_0":    Vector((0.20, -0.58, 0.68)),
        "pedi_1":    Vector((0.40, -0.82, 0.74)),
        "pedi_2":    Vector((0.28, -1.04, 0.50)),
        # Chelicerae venom fangs
        "chel_0":    Vector((0.10, -0.68, 0.62)),
        "chel_1":    Vector((0.08, -0.78, 0.44)),
    }
    # 4 pairs of long armored arachnid legs (Leg1=front threatening pair, Leg2..4=grounded support)
    # Each leg: (coxa, femur_knee_high, tibia_mid, tarsus_tip_on_floor)
    J["legs_L"] = [
        (Vector((0.26, -0.44, 0.72)), Vector((0.88, -0.92, 1.24)), Vector((1.22, -1.16, 0.64)), Vector((1.16, -1.24, 0.03))),
        (Vector((0.30, -0.24, 0.72)), Vector((0.98, -0.34, 1.26)), Vector((1.38, -0.38, 0.62)), Vector((1.34, -0.36, 0.03))),
        (Vector((0.30, -0.04, 0.72)), Vector((0.96,  0.22, 1.22)), Vector((1.36,  0.34, 0.60)), Vector((1.32,  0.42, 0.03))),
        (Vector((0.26,  0.14, 0.72)), Vector((0.82,  0.76, 1.20)), Vector((1.18,  1.06, 0.58)), Vector((1.14,  1.20, 0.03))),
    ]
    # 8 glowing eyes (4 on +X, mirrored to -X)
    J["eyes_L"] = [
        (Vector((0.065, -0.705, 0.785)), 0.034),  # Large forward hunting eye
        (Vector((0.135, -0.675, 0.775)), 0.026),  # Mid eye
        (Vector((0.185, -0.625, 0.760)), 0.020),  # Outer eye
        (Vector((0.095, -0.680, 0.842)), 0.018),  # Upper crown eye
    ]
    return J


def build_arachnid_mesh(J, col):
    log(NAME, "Sculpting armored 8-legged Broodmother Arachnid...")
    sc = BMeshSculptor()

    # Armored Cephalothorax + Dorsal Carapace Plates
    sc.add_ellipsoid(J["ceph"], (0.36, 0.44, 0.24), (0.08, 0, 0), u_seg=22, v_seg=14)
    sc.add_ellipsoid(J["head"], (0.25, 0.22, 0.18), (0.14, 0, 0), u_seg=18, v_seg=12)
    # Armored brow crest & dorsal carapace spikes
    sc.add_loft([Vector((0, -0.68, 0.82)), Vector((0, -0.35, 0.96)), Vector((0, 0.06, 0.92))],
                [(0.06, 0.16), (0.10, 0.26), (0.08, 0.20)], segs=14, subdiv=2)
    for k in range(3):
        y_s = -0.38 + k * 0.22
        sc.add_loft([Vector((0.14, y_s, 0.88)), Vector((0.22, y_s + 0.12, 1.06))], [0.038, 0.010], segs=8, subdiv=2, sym=True)

    # Pedicel waist + MASSIVE Bulbous Venom Abdomen with armored chitin ribs & rear spines!
    sc.add_loft(
        [J["ceph"], J["pedicel"], J["abdomen_1"], J["abdomen_2"], J["spinneret"]],
        [(0.20, 0.26), (0.14, 0.15), (0.44, 0.52), (0.48, 0.56), (0.14, 0.16)],
        segs=22, subdiv=3, up_hint=Vector((0, 0, 1))
    )
    # Armored segmented dorsal plates arching over the glowing venom abdomen!
    for i in range(5):
        u = i / 4.0
        yc = 0.36 + u * 0.84
        zc = 1.15 + 0.16 * math.sin(u * math.pi)
        w  = 0.34 + 0.20 * math.sin(u * math.pi)
        sc.add_loft(
            [Vector((-w, yc + 0.06, zc - 0.16)), Vector((0.0, yc, zc + 0.12)), Vector((w, yc + 0.06, zc - 0.16))],
            [0.034, 0.056, 0.034], segs=10, subdiv=2
        )
        # Dorsal chitin spikes along abdomen spine
        sc.add_loft([Vector((0, yc, zc + 0.10)), Vector((0, yc + 0.14, zc + 0.28))], [0.036, 0.010], segs=8, subdiv=2)
    # Twin venom sacs bulging on sides of abdomen
    sc.add_ellipsoid(Vector((0.36, 0.86, 0.86)), (0.24, 0.38, 0.24), (0.1, 0, -0.2), sym=True)

    # 8 Articulated Armored Spider Legs (Femur, Patella knee spike, Tibia, Sharp Tarsus Spear!)
    for idx, (p0, p1, p2, p3) in enumerate(J["legs_L"]):
        # Coxa armored hip socket
        sc.add_ellipsoid(p0, (0.095, 0.095, 0.085), sym=True)
        # Muscular femur rising high to dramatic spider knee!
        sc.add_loft([p0, p0.lerp(p1, 0.45), p1], [0.072, 0.082, 0.056], segs=14, subdiv=2, sym=True)
        # Wicked armored knee spike pointing up!
        sc.add_loft([p1, p1 + Vector((0.04, 0.0, 0.16))], [0.034, 0.009], segs=8, subdiv=2, sym=True)
        # Armored tibia descending sharply
        sc.add_loft([p1, p1.lerp(p2, 0.50), p2], [0.058, 0.052, 0.038], segs=12, subdiv=2, sym=True)
        # Tibia armor spurs
        sc.add_loft([p1.lerp(p2, 0.55), p1.lerp(p2, 0.55) + Vector((0.10, 0.0, 0.06))], [0.022, 0.008], segs=8, subdiv=1, sym=True)
        # Razor armored tarsus spear planting cleanly on ground Z=0.03!
        sc.add_loft([p2, p2.lerp(p3, 0.55), p3], [0.038, 0.026, 0.011], segs=10, subdiv=2, sym=True)

    # 2 Scythe Pedipalps (front grappling pincers!)
    sc.add_loft([J["pedi_0"], J["pedi_1"], J["pedi_2"]], [0.054, 0.044, 0.012], segs=12, subdiv=2, sym=True)
    # 2 Large Armored Chelicerae (upper fang bases)
    sc.add_loft([J["chel_0"], J["chel_0"].lerp(J["chel_1"], 0.6), J["chel_1"]], [0.058, 0.042, 0.012], segs=10, subdiv=2, sym=True)

    hp = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0072, smooth_iters=3)
    sculpt_highpoly_numpy(hp, style="chitin", crease_str=0.0062, detail_str=0.0042, sym=True)
    log(NAME, f"HighPoly sculpted: {len(hp.data.vertices):,} verts")
    return hp


def create_arachnid_eyes(J, col):
    bm = bmesh.new()
    for side in (1.0, -1.0):
        for pos, r in J["eyes_L"]:
            p = Vector((pos.x * side, pos.y, pos.z))
            bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=1.0, matrix=Matrix.Translation(p) @ Matrix.Scale(r, 4))
    m = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh")
    bm.to_mesh(m); bm.free()
    obj = bpy.data.objects.new(f"{NAME}_Eyes", m)
    link_to_collection(obj, col); set_smooth(obj)
    return obj


def build_materials(lp_obj, eyes_obj, ao_img, norm_img):
    # 1. Iridescent Obsidian Chitin + Glowing Pulsing Toxic-Green/Violet Venom Abdomen!
    mat = bpy.data.materials.new(f"{NAME}_ChitinMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1400, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1080, 260)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Deep Obsidian-Violet Armored Hide
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-740, 320)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.005, 0.003, 0.010, 1.0)
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.065, 0.035, 0.095, 1.0)
    e1 = cr.elements.new(0.55); e1.color = (0.022, 0.012, 0.036, 1.0)
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Wet glossy chitin roughness from AO
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-460, 140)
    rr.color_ramp.elements[0].position = 0.25; rr.color_ramp.elements[0].color = (0.09, 0.09, 0.09, 1.0)
    rr.color_ramp.elements[1].position = 0.85; rr.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1.0)
    nt.links.new(ao.outputs['Color'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Metallic'].default_value = 0.32
    bsdf.inputs['Coat Weight'].default_value = 0.90
    bsdf.inputs['Coat Roughness'].default_value = 0.06
    bsdf.inputs['Coat Tint'].default_value = (0.75, 0.55, 1.0, 1.0)

    # Pulsing Toxic Bioluminescent Venom Sac on Abdomen (Y > 0.30!) + Crevice Veins!
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1200, -140)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    abd_mask = nt.nodes.new('ShaderNodeMapRange'); abd_mask.clamp = True; abd_mask.location = (-940, -120)
    abd_mask.inputs['From Min'].default_value = 0.25
    abd_mask.inputs['From Max'].default_value = 0.65

    nt.links.new(sep.outputs['Y'], abd_mask.inputs['Value'])

    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 6.5; vor.location = (-1040, -320)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    vmask = nt.nodes.new('ShaderNodeValToRGB'); vmask.location = (-780, -320)
    vmask.color_ramp.elements[0].position = 0.0; vmask.color_ramp.elements[0].color = (1, 1, 1, 1)
    vmask.color_ramp.elements[1].position = 0.08; vmask.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], vmask.inputs['Fac'])

    mul_a = nt.nodes.new('ShaderNodeMath'); mul_a.operation = 'MULTIPLY'; mul_a.location = (-520, -200)
    nt.links.new(abd_mask.outputs['Result'], mul_a.inputs[0])
    nt.links.new(vmask.outputs['Color'], mul_a.inputs[1])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "VenomPulse"; pulse.outputs[0].default_value = 7.0
    pulse.location = (-520, -360)
    mul_p = nt.nodes.new('ShaderNodeMath'); mul_p.operation = 'MULTIPLY'; mul_p.location = (-280, -240)
    nt.links.new(mul_a.outputs['Value'], mul_p.inputs[0])
    nt.links.new(pulse.outputs[0], mul_p.inputs[1])

    bsdf.inputs['Emission Color'].default_value = (0.28, 1.0, 0.14, 1.0)  # Toxic Venom Acid-Green!
    nt.links.new(mul_p.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Normal + Ridged micro-bump
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1080, -560)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.30; nmap.location = (-740, -560)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(mat)

    # 2. Blazing Toxic-Acid / Violet Arachnid Eyes
    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    ent, ebsdf, _ = get_bsdf(emat)
    ebsdf.inputs['Base Color'].default_value = (0.02, 0.01, 0.03, 1.0)
    ebsdf.inputs['Roughness'].default_value = 0.01
    ebsdf.inputs['Coat Weight'].default_value = 1.0
    ebsdf.inputs['Emission Color'].default_value = (0.65, 1.0, 0.10, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 8.5
    eyes_obj.data.materials.clear()
    eyes_obj.data.materials.append(emat)


def build_rig_and_animate(lp_obj, eyes_obj, J, col):
    log(NAME, "Building 8-leg Arachnid Armature & baking 'Boss_Arachnid_Threat' animation...")
    arm_data = bpy.data.armatures.new(f"{NAME}_Armature")
    arm_obj = bpy.data.objects.new(f"{NAME}_Rig", arm_data)
    arm_obj.show_in_front = True
    link_to_collection(arm_obj, col)

    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head = head
        b.tail = tail if (tail - head).length > 1e-4 else head + Vector((0, -0.08, 0))
        if parent:
            b.parent = parent
            b.use_connect = connect
        return b

    b_root = add_bone("Cephalothorax", J["ceph"], J["head"])
    b_abd1 = add_bone("Abdomen_01",    J["pedicel"], J["abdomen_1"], b_root, False)
    add_bone("Abdomen_02",             J["abdomen_1"], J["spinneret"], b_abd1, True)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        # Scythe Pedipalps & Chelicerae
        bp1 = add_bone(f"Pedipalp_01.{side}", M(J["pedi_0"]), M(J["pedi_1"]), b_root, False)
        add_bone(f"Pedipalp_02.{side}",       M(J["pedi_1"]), M(J["pedi_2"]), bp1,    True)
        add_bone(f"Chelicera.{side}",         M(J["chel_0"]), M(J["chel_1"]), b_root, False)

        # All 4 pairs of legs (8 legs!)
        for idx, (p0, p1, p2, p3) in enumerate(J["legs_L"], start=1):
            bf = add_bone(f"Leg{idx}_Femur.{side}",  M(p0), M(p1), b_root, False)
            bt = add_bone(f"Leg{idx}_Tibia.{side}",  M(p1), M(p2), bf,     True)
            add_bone(f"Leg{idx}_Tarsus.{side}",      M(p2), M(p3), bt,     True)

    bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)
    bind_rigid_object(eyes_obj, arm_obj, "Cephalothorax")

    # ---- ANIMATE: 'Boss_Arachnid_Threat' (120f @ 24fps seamless loop!) ----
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
        # Dramatic Spider Threat Rear-Up peaking around t=0.60!
        rear = smooth_pulse(t, center=0.60, width=0.26)
        snap = smooth_pulse(t, center=0.62, width=0.14)

        if pulse_node:
            pulse_node.outputs[0].default_value = 3.5 + 4.5 * br + 11.0 * rear
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        # Body lowers then rears up slightly while abdomen throbs heavily!
        set_loc("Cephalothorax", 0.02 * math.sin(th), -0.02 * br, -0.03 * br + 0.08 * rear, f)
        set_rot("Cephalothorax", -14.0 * rear + 3.0 * br, 2.5 * math.sin(th), 4.0 * math.sin(th), f)
        set_rot("Abdomen_01",     16.0 * rear - 6.0 * br, 0.0, 5.0 * math.sin(th - 0.5), f)
        set_rot("Abdomen_02",      8.0 * rear - 5.0 * br, 0.0, 4.0 * math.sin(th - 0.9), f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            # Front Pair (Leg 1) rears HIGH into the air menacingly (asymmetric L/R lag!)
            lag = 0.0 if side == "L" else 0.05
            r_leg = smooth_pulse(t, center=0.58 + lag, width=0.25)
            set_rot(f"Leg1_Femur.{side}",  -32.0 * r_leg + 4.0 * br, 0.0, sgn * (12.0 * r_leg), f)
            set_rot(f"Leg1_Tibia.{side}",   24.0 * r_leg,            0.0, 0.0, f)
            set_rot(f"Leg1_Tarsus.{side}",  22.0 * r_leg,            0.0, 0.0, f)

            # Scythe Pedipalps slash open & snap!
            set_rot(f"Pedipalp_01.{side}", -28.0 * rear - 12.0 * snap, 0.0, sgn * (18.0 * rear - 14.0 * snap), f)
            set_rot(f"Pedipalp_02.{side}",  30.0 * rear + 22.0 * snap, 0.0, 0.0, f)
            set_rot(f"Chelicera.{side}",   -14.0 * rear + 18.0 * snap, 0.0, sgn * (12.0 * rear - 16.0 * snap), f)

            # Rear 6 Legs (Leg 2, 3, 4) absorb the rear-up while staying solidly planted on the floor!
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
    eyes = create_arachnid_eyes(J, col_c)
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0125, bake_res=1024)
    build_materials(lp, eyes, ao, norm)
    arm = build_rig_and_animate(lp, eyes, J, col_c)

    setup_boss_lights(col_s, target=(0, 0.10, 0.85), rim1_col=(0.45, 1.0, 0.25), rim2_col=(0.75, 0.30, 1.0), dist_scale=1.15)
    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes], OUT_DIR, col_s,
        cam_target=(0.0, 0.05, 0.78), cam_dist=3.65, cam_z=1.55, cam_base_ang=26.0, cam_lens=42.0, hero_frame=72
    )
    log(NAME, f"COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
