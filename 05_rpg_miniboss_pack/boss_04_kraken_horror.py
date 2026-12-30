"""
Action-RPG Mini-Boss #4: Abyssal Kraken Cephalopod Horror ('Boss04_AbyssalKraken')
- Lovecraftian horror standing ~2.25m tall on 4 coiled sucker-lined tentacles + 2 front whip tentacles!
- Ribbed bulbous cephalopod mantle with undulating abyssal fins, 4 turquoise eyes & toothed radial beak
- Deep slimy wet indigo-purple skin with pulsing cyan-magenta bioluminescent spots & pale suckers
- Animation ('Boss_Kraken_Whip', 120f @ 24fps): Hypnotic traveling sine waves across all 6 tentacles
  + explosive double front-tentacle whip lash with real Motion Blur & pulsing mantle bioluminescence!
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

NAME = "Boss04_AbyssalKraken"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    J = {
        "core":       Vector((0.0,  0.00, 1.05)),
        "head":       Vector((0.0, -0.06, 1.44)),
        "mantle_mid": Vector((0.0,  0.04, 1.88)),
        "mantle_tip": Vector((0.0,  0.22, 2.34)),
        "eyes_L": [
            (Vector((0.155, -0.255, 1.46)), 0.044),  # Huge glowing abyssal primary eye
            (Vector((0.215, -0.175, 1.56)), 0.026),  # Secondary deep-sea eye
        ],
    }

    # 2 Long Front Whip-Lash Tentacles (elevated menacingly in front, +X mirrored to -X!)
    J["whip_L"] = [
        Vector((0.22, -0.22, 1.06)),
        Vector((0.52, -0.44, 1.18)),
        Vector((0.76, -0.76, 1.38)),
        Vector((0.68, -1.14, 1.46)),
        Vector((0.46, -1.42, 1.24)),
        Vector((0.36, -1.56, 1.02)),
    ]

    # 4 Massive Ground-Supporting Tentacles (2 Front-Side, 2 Rear-Side -> arched gracefully to Z=0.05!)
    J["leg_front_L"] = [
        Vector((0.24, -0.08, 0.98)),
        Vector((0.56, -0.24, 0.68)),
        Vector((0.72, -0.40, 0.24)),
        Vector((0.96, -0.58, 0.06)),
        Vector((1.22, -0.52, 0.05)),
    ]
    J["leg_rear_L"] = [
        Vector((0.22,  0.16, 0.98)),
        Vector((0.54,  0.42, 0.66)),
        Vector((0.68,  0.66, 0.22)),
        Vector((0.88,  0.94, 0.06)),
        Vector((1.10,  1.06, 0.05)),
    ]
    return J


def _add_tentacle_with_suckers(sc, pts, radii, sym=True, sucker_dir=Vector((0, -1, -0.5))):
    sc.add_loft(pts, radii, segs=16, subdiv=3, sym=sym, up_hint=Vector((0, 0, 1)))
    sd = sucker_dir.normalized()
    # Sculpt organic suction cups lining the underside/inner curve of the tentacle!
    for i in range(1, len(pts) - 1):
        p0, p1 = pts[i - 1], pts[i]
        r0, r1 = radii[i - 1], radii[i]
        for k in range(3):
            u = (k + 0.5) / 3.0
            cp = p0.lerp(p1, u)
            rr = r0 * (1 - u) + r1 * u
            sr = max(0.014, rr * 0.42)
            sc.add_ellipsoid(cp + sd * (rr * 0.85), (sr, sr, sr * 0.72), sym=sym, u_seg=10, v_seg=6)


def build_kraken_mesh(J, col):
    log(NAME, "Sculpting Abyssal Kraken Cephalopod Horror with 6 sucker-lined tentacles...")
    sc = BMeshSculptor()

    # Bulbous Ribbed Cephalopod Mantle & Deep-Sea Head!
    sc.add_loft(
        [Vector((0, 0, 0.86)), J["core"], J["head"], J["mantle_mid"], J["mantle_tip"]],
        [(0.18, 0.20), (0.30, 0.32), (0.28, 0.30), (0.36, 0.38), (0.12, 0.14)],
        segs=22, subdiv=3
    )
    # 6 Deep Longitudinal Mantle Muscle Ridges sweeping up the crown!
    for k in range(6):
        ang = k * (math.pi / 3.0) + 0.25
        dx, dy = math.cos(ang), math.sin(ang)
        sc.add_loft(
            [
                J["head"] + Vector((dx*0.24, dy*0.24, 0.04)),
                J["mantle_mid"] + Vector((dx*0.36, dy*0.36, 0.02)),
                J["mantle_tip"] + Vector((dx*0.09, dy*0.09, -0.04)),
            ],
            [0.055, 0.072, 0.032], segs=10, subdiv=2
        )
    # Flared Abyssal Lateral Mantle Fins (sweeping out left & right from upper crown!)
    fin_a = [Vector((0.28, 0.04, 1.72)), Vector((0.32, 0.10, 1.98)), Vector((0.14, 0.20, 2.28))]
    fin_b = [Vector((0.58, 0.12, 1.78)), Vector((0.72, 0.22, 2.08)), Vector((0.32, 0.30, 2.34))]
    sc.add_thick_membrane(fin_a, fin_b, thickness=0.022, sym=True)

    # Fleshy Orbital Brow Hoods over the 4 Glowing Eyes
    for pos, r in J["eyes_L"]:
        sc.add_ellipsoid(pos + Vector((-0.02, 0.02, r*0.75)), (r*1.5, r*1.4, r*0.85), (0.1, 0, -0.2), sym=True)

    # Fleshy Ringed Maw / Tentacular Beak Lip on lower front of core!
    maw_c = Vector((0.0, -0.26, 1.12))
    ring_pts = [maw_c + Vector((math.cos(k*2*math.pi/12)*0.11, -0.03, math.sin(k*2*math.pi/12)*0.12)) for k in range(13)]
    sc.add_loft(ring_pts, [0.042]*13, segs=10, subdiv=1, cap_ends=False)

    # 2 Front Whip-Lash Tentacles (with visible rows of suckers!)
    _add_tentacle_with_suckers(sc, J["whip_L"], [0.105, 0.088, 0.068, 0.048, 0.032, 0.014], sym=True, sucker_dir=Vector((-0.5, 0.3, -0.8)))
    # 4 Massive Ground-Supporting Coiled Tentacles!
    _add_tentacle_with_suckers(sc, J["leg_front_L"], [0.145, 0.118, 0.088, 0.056, 0.024], sym=True, sucker_dir=Vector((0.0, 0.0, -1.0)))
    _add_tentacle_with_suckers(sc, J["leg_rear_L"],  [0.145, 0.115, 0.084, 0.052, 0.022], sym=True, sucker_dir=Vector((0.0, 0.0, -1.0)))

    hp = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0080, smooth_iters=4)
    sculpt_highpoly_numpy(hp, style="flesh", crease_str=0.0062, detail_str=0.0044, sym=True)
    log(NAME, f"HighPoly sculpted: {len(hp.data.vertices):,} verts")
    return hp


def create_kraken_eyes_and_beak(J, col):
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        for pos, r in J["eyes_L"]:
            bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=1.0,
                                      matrix=Matrix.Translation(Vector((pos.x*side, pos.y, pos.z))) @ Matrix.Scale(r, 4))
    me = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_Eyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    # Ring of 14 razor inward-pointing abyssal beak teeth inside the front maw!
    bm_t = bmesh.new()
    maw_c = Vector((0.0, -0.29, 1.12))
    for k in range(14):
        ang = k * (2.0 * math.pi / 14.0)
        p0 = maw_c + Vector((math.cos(ang)*0.088, 0.0, math.sin(ang)*0.095))
        p1 = maw_c + Vector((math.cos(ang)*0.025, -0.025, math.sin(ang)*0.028))
        dv = p1 - p0
        q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
        bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=True, segments=6, radius1=0.011, radius2=0.001, depth=dv.length,
                              matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ q.to_matrix().to_4x4())
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    mt = bpy.data.meshes.new(f"{NAME}_BeakTeeth_Mesh"); bm_t.to_mesh(mt); bm_t.free()
    teeth = bpy.data.objects.new(f"{NAME}_BeakTeeth", mt); link_to_collection(teeth, col); set_smooth(teeth)
    return eyes, teeth


def build_materials(lp_obj, eyes, teeth, ao_img, norm_img):
    # Slimy Wet Deep Indigo-Purple Cephalopod Skin + Pulsing Magenta-Cyan Bioluminescent Spots!
    mat = bpy.data.materials.new(f"{NAME}_KrakenMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1450, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1100, 260)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-740, 320)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.012, 0.004, 0.026, 1.0)
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.165, 0.068, 0.225, 1.0)
    e1 = cr.elements.new(0.55); e1.color = (0.060, 0.022, 0.115, 1.0)
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Ultra-wet slimy abyssal skin!
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-460, 140)
    rr.color_ramp.elements[0].position = 0.22; rr.color_ramp.elements[0].color = (0.05, 0.05, 0.05, 1.0)
    rr.color_ramp.elements[1].position = 0.85; rr.color_ramp.elements[1].color = (0.24, 0.24, 0.24, 1.0)
    nt.links.new(ao.outputs['Color'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Coat Weight'].default_value = 0.95
    bsdf.inputs['Coat Roughness'].default_value = 0.04
    bsdf.inputs['Subsurface Weight'].default_value = 0.42
    bsdf.inputs['Subsurface Scale'].default_value = 0.025
    bsdf.inputs['Subsurface Radius'].default_value = (0.45, 0.18, 0.95)

    # Pulsing Bioluminescent Deep-Sea Spots (Voronoi F1 dots!)
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'F1'
    vor.inputs['Scale'].default_value = 11.5; vor.location = (-1080, -140)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    dots = nt.nodes.new('ShaderNodeValToRGB'); dots.location = (-800, -140)
    dots.color_ramp.elements[0].position = 0.00; dots.color_ramp.elements[0].color = (1, 1, 1, 1)
    dots.color_ramp.elements[1].position = 0.16; dots.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], dots.inputs['Fac'])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "KrakenPulse"; pulse.outputs[0].default_value = 8.0
    pulse.location = (-540, -280)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (-280, -180)
    nt.links.new(dots.outputs['Color'], mul.inputs[0])
    nt.links.new(pulse.outputs[0], mul.inputs[1])

    bsdf.inputs['Emission Color'].default_value = (0.12, 0.72, 1.0, 1.0)
    nt.links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1080, -480)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.30; nmap.location = (-740, -480)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    _, ebsdf, _ = get_bsdf(emat)
    ebsdf.inputs['Base Color'].default_value = (0.01, 0.04, 0.06, 1.0)
    ebsdf.inputs['Emission Color'].default_value = (0.10, 0.96, 1.0, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 9.0
    eyes.data.materials.clear(); eyes.data.materials.append(emat)

    tmat = bpy.data.materials.new(f"{NAME}_BeakMat")
    _, tbsdf, _ = get_bsdf(tmat)
    tbsdf.inputs['Base Color'].default_value = (0.80, 0.76, 0.68, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.14
    teeth.data.materials.clear(); teeth.data.materials.append(tmat)


def build_rig_and_animate(lp_obj, eyes, teeth, J, col):
    log(NAME, "Building 6-Tentacle Kraken Armature & baking 'Boss_Kraken_Whip' animation...")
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
        # 5-Bone Front Whip Tentacles
        prev = b_core
        for i in range(len(J["whip_L"]) - 1):
            prev = add_bone(f"Whip_{i+1}.{side}", M(J["whip_L"][i]), M(J["whip_L"][i+1]), prev, connect=(i > 0))
        # 4-Bone Support Tentacles (Front & Rear)
        for prefix, key in (("LegF", "leg_front_L"), ("LegR", "leg_rear_L")):
            prev = b_core
            for i in range(len(J[key]) - 1):
                prev = add_bone(f"{prefix}_{i+1}.{side}", M(J[key][i]), M(J[key][i+1]), prev, connect=(i > 0))

    bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)
    bind_rigid_object(eyes,  arm_obj, "Head")
    bind_rigid_object(teeth, arm_obj, "Core")

    # ---- ANIMATE: 'Boss_Kraken_Whip' (Hypnotic Waves + Explosive Double Front Tentacle Whip!) ----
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
            pulse_node.outputs[0].default_value = 3.5 + 5.5 * br + 16.0 * whip
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        # Floating / undulating body core & pulsing cephalopod mantle!
        set_loc("Core", 0.03 * math.sin(th), -0.04 * whip, 0.05 * math.sin(2.0 * th) + 0.05 * wind, f)
        set_rot("Core",   6.0 * math.sin(2.0 * th) - 10.0 * wind + 14.0 * whip, 4.0 * math.cos(th), 6.0 * math.sin(th), f)
        set_rot("Head",  -6.0 * math.sin(2.0 * th - 0.5) - 8.0 * wind + 10.0 * whip, 0.0, 5.0 * math.sin(th - 0.5), f)
        set_rot("Mantle", 12.0 * math.sin(2.0 * th - 1.0) + 12.0 * whip, 6.0 * math.cos(th - 0.8), 8.0 * math.sin(th - 1.0), f)

        for side, sgn in (("L", 1.0), ("R", -1.0)):
            # 2 Front Whip Tentacles: Sinuous ocean wave + explosive asymmetric whip strike!
            off = 0.0 if side == "L" else 0.06
            w_p = smooth_pulse(t, center=0.60 + off, width=0.13)
            for i in range(1, 6):
                lag = i * 0.62 + (0.0 if side == "L" else 1.4)
                pitch = (12.0 + i * 5.0) * math.sin(2.0 * th - lag) - (22.0 * wind) + (32.0 * w_p)
                yaw   = sgn * ((10.0 + i * 4.5) * math.sin(th - lag) + (18.0 * wind) - (26.0 * w_p))
                set_rot(f"Whip_{i}.{side}", pitch, 0.0, yaw, f)

            # 4 Ground-Supporting Tentacles undulate gently while keeping base planted!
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
    eyes, teeth = create_kraken_eyes_and_beak(J, col_c)
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0150, bake_res=1024)
    build_materials(lp, eyes, teeth, ao, norm)
    arm = build_rig_and_animate(lp, eyes, teeth, J, col_c)

    setup_boss_lights(col_s, target=(0, -0.1, 1.15), rim1_col=(0.15, 0.85, 1.0), rim2_col=(0.85, 0.20, 1.0), dist_scale=1.35)
    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes, teeth], OUT_DIR, col_s,
        cam_target=(0.0, -0.15, 1.12), cam_dist=4.55, cam_z=1.55, cam_base_ang=18.0, cam_lens=42.0, hero_frame=74
    )
    log(NAME, f"COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
