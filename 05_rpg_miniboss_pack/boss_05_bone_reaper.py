"""
Action-RPG Mini-Boss #5: Hollow Bone Reaper ('Boss05_HollowBoneReaper')
- Towering 2.45m Bloodborne/Souls-style skeletal mantis-demon!
- Antlered demonic stag-skull with glowing spectral soul-fire eyes & jagged mandible
- Exposed dark blackened ribcage housing a blazing spectral cyan-green Soul Heart!
- 2 Long forearms fused into colossal curved BONE SCYTHE BLADES + digitigrade demon legs
- Animation ('Boss_Reaper_CrossSlash', 120f @ 24fps): Eerie hunched breathing -> raises both
  giant bone scythes -> executes a lethal X-CROSS SLASH with real Motion Blur!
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

NAME = "Boss05_HollowBoneReaper"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    return {
        "pelvis":     Vector((0.0,  0.04, 1.06)),
        "waist":      Vector((0.0,  0.10, 1.28)),
        "chest":      Vector((0.0,  0.12, 1.56)),
        "neck_base":  Vector((0.0,  0.02, 1.82)),
        "head_base":  Vector((0.0, -0.14, 1.98)),
        "snout_tip":  Vector((0.0, -0.34, 1.94)),
        # Mantis-Reaper Arms with Colossal Curved Bone Scythes (+X mirrored to -X)
        "sh_L":       Vector((0.34,  0.02, 1.78)),
        "el_L":       Vector((0.60,  0.14, 1.38)),
        "wr_L":       Vector((0.52, -0.22, 1.18)),
        "scythe_mid": Vector((0.32, -0.58, 0.92)),
        "scythe_tip": Vector((0.08, -0.78, 0.56)),
        # Tall Digitigrade Demon Legs
        "hip_L":      Vector((0.18,  0.04, 1.04)),
        "knee_L":     Vector((0.24, -0.14, 0.62)),
        "hock_L":     Vector((0.22,  0.14, 0.30)),
        "foot_L":     Vector((0.22, -0.02, 0.05)),
        "toe_L":      Vector((0.22, -0.20, 0.02)),
    }


def build_reaper_mesh(J, col):
    log(NAME, "Sculpting towering Hollow Bone Reaper with stag antlers & twin bone scythes...")
    sc = BMeshSculptor()

    # Gaunt Skeletal Spine & Hunched Vertebrae Column
    spine = [J["pelvis"], J["waist"], J["chest"], J["neck_base"], J["head_base"]]
    sc.add_loft(spine, [(0.095, 0.13), (0.068, 0.078), (0.082, 0.095), (0.072, 0.082), (0.068, 0.072)], segs=16, subdiv=3)
    for i in range(11):
        u = i / 10.0
        z = 1.08 + u * 0.78
        y = 0.08 + 0.14 * math.sin(u * math.pi * 0.92)
        sc.add_loft([Vector((0, y, z)), Vector((0, y + 0.10, z + 0.05))], [0.024, 0.008], segs=8, subdiv=1)

    # Exposed Curved Ribcage Framing a HOLLOW Chest Cavity (for the glowing Soul Heart!)
    sc.add_loft([Vector((0, -0.14, 1.44)), Vector((0, -0.16, 1.72))], [(0.026, 0.038), (0.032, 0.048)], segs=12, subdiv=2)
    for i in range(6):
        t = i / 5.0
        z_r = 1.36 + t * 0.34
        w_r = 0.18 + 0.095 * math.sin(t * math.pi * 0.85 + 0.3)
        y_f = -0.12 - 0.05 * math.sin(t * math.pi * 0.8 + 0.2)
        sc.add_loft(
            [Vector((0.04, 0.18, z_r+0.02)), Vector((w_r, 0.04, z_r)), Vector((w_r*0.72, y_f*0.8, z_r-0.01)), Vector((0.04, y_f, z_r))],
            [0.022, 0.026, 0.024, 0.020], segs=10, subdiv=2, sym=True
        )
    # Sharp Clavicles & Bony Pelvic Wings
    sc.add_loft([Vector((0.04, -0.14, 1.73)), Vector((0.20, -0.08, 1.80)), J["sh_L"]], [0.028, 0.032, 0.042], segs=10, subdiv=2, sym=True)
    sc.add_loft([Vector((0.05, 0.08, 1.06)), Vector((0.22, 0.02, 1.12)), Vector((0.20, -0.08, 1.04))], [0.048, 0.056, 0.032], segs=12, subdiv=2, sym=True)

    # ---- DEMONIC ANTLERED STAG-SKULL ----
    hb, sn = J["head_base"], J["snout_tip"]
    sc.add_loft([hb + Vector((0, 0.06, 0.02)), hb, hb.lerp(sn, 0.55) + Vector((0, 0, -0.02)), sn],
                [(0.11, 0.10), (0.105, 0.095), (0.072, 0.065), (0.042, 0.038)], segs=16, subdiv=3, up_hint=Vector((0, 0, 1)))
    # Gaunt angular cheekbones & jagged skeletal lower jaw
    sc.add_loft([Vector((0.075, -0.16, 1.94)), Vector((0.068, -0.26, 1.85)), Vector((0.022, -0.33, 1.80))],
                [0.026, 0.022, 0.018], segs=10, subdiv=2, sym=True)
    # Towering Twisted Demon Stag Antlers (Multi-branched bone crown up to Z=2.55m!)
    a0 = Vector((0.07, -0.14, 2.08))
    a1 = Vector((0.22, -0.04, 2.26))
    a2 = Vector((0.34,  0.04, 2.48))
    a3 = Vector((0.28, -0.08, 2.66))
    sc.add_loft([a0, a1, a2, a3], [0.034, 0.026, 0.018, 0.008], segs=10, subdiv=2, sym=True)
    # Antler secondary tines
    sc.add_loft([a1, a1 + Vector((0.10, -0.16, 0.18))], [0.022, 0.008], segs=8, subdiv=2, sym=True)
    sc.add_loft([a2, a2 + Vector((0.16, -0.12, 0.16))], [0.018, 0.008], segs=8, subdiv=2, sym=True)

    # ---- MANTIS-REAPER ARMS FUSED INTO COLOSSAL CURVED BONE SCYTHES! ----
    sh, el, wr, sm, st = J["sh_L"], J["el_L"], J["wr_L"], J["scythe_mid"], J["scythe_tip"]
    # Spiked skeletal shoulder pauldron
    sc.add_ellipsoid(sh + Vector((0.03, 0, 0.03)), (0.095, 0.095, 0.095), sym=True)
    sc.add_loft([sh + Vector((0.04, 0.02, 0.06)), sh + Vector((0.18, 0.10, 0.24))], [0.034, 0.009], segs=8, subdiv=2, sym=True)
    # Gaunt sinewy skeletal upper arm & forearm
    sc.add_loft([sh, sh.lerp(el, 0.5), el, el.lerp(wr, 0.5), wr], [0.068, 0.052, 0.058, 0.054, 0.046], segs=14, subdiv=2, sym=True)
    sc.add_loft([el, el + Vector((0.08, 0.14, 0.04))], [0.030, 0.009], segs=8, subdiv=1, sym=True)
    # COLOSSAL CURVED RAZOR BONE SCYTHE BLADE (~0.85m long!) extending directly from the forearm!
    sc.add_loft(
        [wr + Vector((0.02, 0.04, 0.04)), wr, sm, sm.lerp(st, 0.55) + Vector((0.02, -0.04, 0.04)), st],
        [(0.042, 0.022), (0.052, 0.022), (0.072, 0.018), (0.052, 0.014), (0.012, 0.009)],
        segs=12, subdiv=3, sym=True, up_hint=Vector((0, 0, 1))
    )
    # Serrated bone barb spine along back of scythe!
    sc.add_loft([wr + Vector((0.03, -0.02, 0.04)), wr + Vector((0.06, -0.14, 0.18))], [0.026, 0.008], segs=8, subdiv=1, sym=True)

    # ---- TALL DIGITIGRADE DEMON LEGS & CLOVEN TALONS ----
    hp, kn, hk, ft = J["hip_L"], J["knee_L"], J["hock_L"], J["foot_L"]
    sc.add_loft([hp, hp.lerp(kn, 0.45), kn, kn.lerp(hk, 0.45), hk, ft],
                [0.105, 0.095, 0.066, 0.058, 0.042, 0.044], segs=14, subdiv=2, sym=True)
    for tx, ty in ((-0.05, -0.19), (0.05, -0.19)):
        sc.add_loft([ft, ft + Vector((tx*0.5, ty*0.5, 0.0)), ft + Vector((tx, ty, -0.032))], [0.026, 0.020, 0.009], segs=8, subdiv=2, sym=True)
    sc.add_loft([ft, ft + Vector((0, 0.10, -0.02))], [0.022, 0.009], segs=8, subdiv=1, sym=True)

    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0074, smooth_iters=3)
    sculpt_highpoly_numpy(hp_obj, style="bone", crease_str=0.0068, detail_str=0.0042, sym=True)
    log(NAME, f"HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


def create_soul_heart_and_eyes(J, col):
    # Blazing Spectral Soul-Fire Heart suspended inside the exposed ribcage!
    bm_h = bmesh.new()
    bmesh.ops.create_icosphere(bm_h, subdivisions=3, radius=1.0,
                               matrix=Matrix.Translation(Vector((0.0, -0.02, 1.54))) @ Matrix.Diagonal((0.10, 0.095, 0.145, 1.0)))
    mh = bpy.data.meshes.new(f"{NAME}_SoulHeart_Mesh"); bm_h.to_mesh(mh); bm_h.free()
    heart = bpy.data.objects.new(f"{NAME}_SoulHeart", mh); link_to_collection(heart, col); set_smooth(heart)

    # 2 Piercing Spectral Soul-Fire Eyes inside hollow stag skull sockets!
    bm_e = bmesh.new()
    for sx in (-0.068, 0.068):
        bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=1.0,
                                  matrix=Matrix.Translation(Vector((sx, -0.255, 1.98))) @ Matrix.Scale(0.024, 4))
    me = bpy.data.meshes.new(f"{NAME}_SoulEyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_SoulEyes", me); link_to_collection(eyes, col); set_smooth(eyes)
    return heart, eyes


def build_materials(lp_obj, heart, eyes, ao_img, norm_img):
    # Charred Ancient Bone & Dried Blackened Cartilage + Faint Spectral Edge Glow on Scythes!
    mat = bpy.data.materials.new(f"{NAME}_BoneMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1400, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1080, 260)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-740, 320)
    cr = ramp.color_ramp; cr.interpolation = 'B_SPLINE'
    cr.elements[0].position = 0.22; cr.elements[0].color = (0.012, 0.014, 0.016, 1.0)    # Charred black bone hollows
    cr.elements[1].position = 0.90; cr.elements[1].color = (0.42, 0.39, 0.33, 1.0)       # Weathered ancient ivory bone!
    e1 = cr.elements.new(0.56); e1.color = (0.14, 0.125, 0.105, 1.0)                     # Smoked dark bone
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-460, 140)
    rr.color_ramp.elements[0].position = 0.25; rr.color_ramp.elements[0].color = (0.28, 0.28, 0.28, 1.0)
    rr.color_ramp.elements[1].position = 0.85; rr.color_ramp.elements[1].color = (0.64, 0.64, 0.64, 1.0)
    nt.links.new(ao.outputs['Color'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Subsurface Weight'].default_value = 0.18
    bsdf.inputs['Subsurface Scale'].default_value = 0.015

    # Faint spectral rune glow pulsing along inner bone fissures!
    ao_gl = nt.nodes.new('ShaderNodeValToRGB'); ao_gl.location = (-760, -140)
    ao_gl.color_ramp.elements[0].position = 0.08; ao_gl.color_ramp.elements[0].color = (0.75, 0.75, 0.75, 1)
    ao_gl.color_ramp.elements[1].position = 0.28; ao_gl.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(ao.outputs['Color'], ao_gl.inputs['Fac'])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "SoulPulse"; pulse.outputs[0].default_value = 2.8
    pulse.location = (-520, -280)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (-280, -180)
    nt.links.new(ao_gl.outputs['Color'], mul.inputs[0])
    nt.links.new(pulse.outputs[0], mul.inputs[1])
    bsdf.inputs['Emission Color'].default_value = (0.08, 1.0, 0.72, 1.0)
    nt.links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])

    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1080, -480)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.35; nmap.location = (-740, -480)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear(); lp_obj.data.materials.append(mat)

    # Blazing Spectral Soul-Fire Material (Heart + Eyes)
    smat = bpy.data.materials.new(f"{NAME}_SoulFireMat")
    _, sbsdf, _ = get_bsdf(smat)
    sbsdf.inputs['Base Color'].default_value = (0.10, 1.0, 0.75, 1.0)
    sbsdf.inputs['Emission Color'].default_value = (0.12, 1.0, 0.78, 1.0)
    sbsdf.inputs['Emission Strength'].default_value = 16.0
    for o in (heart, eyes):
        o.data.materials.clear(); o.data.materials.append(smat)


def build_rig_and_animate(lp_obj, heart, eyes, J, col):
    log(NAME, "Building Bone Reaper Armature & baking 'Boss_Reaper_CrossSlash' animation...")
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
    add_bone("Head",           J["head_base"], J["snout_tip"], b_nk,  True)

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

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)
    bind_rigid_object(heart, arm_obj, "Chest")
    bind_rigid_object(eyes,  arm_obj, "Head")

    # ---- ANIMATE: 'Boss_Reaper_CrossSlash' (Hunched Stalk -> Raise Twin Scythes -> LETHAL X-CROSS SLASH!) ----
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
        wind  = smooth_pulse(t, center=0.48, width=0.16)
        slash = smooth_pulse(t, center=0.63, width=0.12)

        if pulse_node:
            pulse_node.outputs[0].default_value = 1.8 + 2.2 * br + 10.0 * slash
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        drop = 0.03 * br + 0.09 * slash
        set_loc("Pelvis", 0.02 * math.sin(th), -0.06 * slash, -drop, f)
        set_rot("Pelvis",  4.0 * br - 10.0 * wind + 14.0 * slash, 0.0, 4.0 * math.sin(th), f)
        set_rot("Spine",   6.0 * br - 12.0 * wind + 18.0 * slash, 0.0, 3.0 * math.sin(th - 0.3), f)
        set_rot("Chest",   6.0 * br - 14.0 * wind + 20.0 * slash, 0.0, 3.0 * math.sin(th - 0.6), f)
        set_rot("Neck",   -6.0 * br + 10.0 * wind - 12.0 * slash, 0.0, -6.0 * math.sin(th), f)
        set_rot("Head",   -4.0 * br +  8.0 * wind - 10.0 * slash, 5.0 * math.sin(th), -9.0 * math.sin(th - 0.4), f)

        # Twin Giant Bone Scythes: Spread wide high overhead -> Explosive X-Cross Slash inward/down!
        for side, sgn in (("L", 1.0), ("R", -1.0)):
            lag = 0.0 if side == "L" else 0.03
            sl = smooth_pulse(t, center=0.62 + lag, width=0.12)
            set_rot(f"UpperArm.{side}", -52.0 * wind + 46.0 * sl + 6.0 * br, 0.0, sgn * (48.0 * wind - 22.0 * sl), f)
            set_rot(f"Forearm.{side}",  -28.0 * wind - 24.0 * sl,            0.0, sgn * (-16.0 * sl), f)
            set_rot(f"Scythe1.{side}",  -18.0 * wind + 26.0 * sl,            0.0, 0.0, f)

            kf = 4.0 * br + 12.0 * slash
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
    heart, eyes = create_soul_heart_and_eyes(J, col_c)
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0140, bake_res=1024)
    build_materials(lp, heart, eyes, ao, norm)
    arm = build_rig_and_animate(lp, heart, eyes, J, col_c)

    setup_boss_lights(col_s, target=(0, -0.1, 1.32), rim1_col=(0.10, 1.0, 0.72), rim2_col=(0.65, 0.75, 1.0), dist_scale=1.30)
    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, heart, eyes], OUT_DIR, col_s,
        cam_target=(0.0, -0.12, 1.30), cam_dist=4.35, cam_z=1.60, cam_base_ang=16.0, cam_lens=44.0, hero_frame=74
    )
    log(NAME, f"COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
