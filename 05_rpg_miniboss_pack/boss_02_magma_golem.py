"""
Action-RPG Mini-Boss #2: Volcanic Obsidian Magma Golem ('Boss02_ObsidianGolem')
- Towering 2.75m monolithic rock titan with asymmetric colossal magma-hammer right arm & clawed left arm
- Fractured jagged basalt shoulder crags, sunken glowing lava visor head & burning magma chest core
- Matte craggy volcanic stone shader with pulsing molten-orange/gold Voronoi lava fissures!
- Animation ('Boss_Golem_Slam', 120f @ 24fps): Seismic breathing pulsing magma core -> raises
  colossal hammer arm overhead -> delivers a devastating GROUND SLAM with real Motion Blur!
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

NAME = "Boss02_ObsidianGolem"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    return {
        "pelvis":      Vector((0.0,  0.02, 1.12)),
        "waist":       Vector((0.0,  0.04, 1.42)),
        "chest":       Vector((0.0,  0.00, 1.88)),
        "neck":        Vector((0.0, -0.06, 2.26)),
        "head_top":    Vector((0.0, -0.10, 2.66)),
        # Right Giant Magma Hammer Arm (-X side = massive asymmetric siege club!)
        "sh_R":        Vector((-0.64,  0.00, 2.18)),
        "el_R":        Vector((-0.92,  0.08, 1.54)),
        "wr_R":        Vector((-0.98, -0.22, 0.90)),
        "hammer_tip":  Vector((-1.02, -0.36, 0.56)),
        # Left Massive Basalt Claw Arm (+X side)
        "sh_L":        Vector(( 0.62,  0.00, 2.14)),
        "el_L":        Vector(( 0.86,  0.08, 1.54)),
        "wr_L":        Vector(( 0.82, -0.20, 0.98)),
        "hand_L":      Vector(( 0.78, -0.28, 0.80)),
        # Pillar Legs
        "hip_L":       Vector(( 0.30,  0.02, 1.08)),
        "knee_L":      Vector(( 0.36, -0.08, 0.58)),
        "ankle_L":     Vector(( 0.38,  0.02, 0.14)),
        "foot_L":      Vector(( 0.38, -0.18, 0.05)),
    }


def build_golem_mesh(J, col):
    log(NAME, "Sculpting towering Volcanic Obsidian Magma Golem...")
    sc = BMeshSculptor()

    # Monolithic Torso Core + Massive Fractured Basalt Chest & Back Crags
    sc.add_loft(
        [Vector((0, 0.02, 1.02)), J["pelvis"], J["waist"], J["chest"], J["neck"]],
        [(0.28, 0.38), (0.30, 0.42), (0.26, 0.34), (0.44, 0.58), (0.30, 0.38)],
        segs=18, subdiv=2
    )
    # Huge angular rocky chest plates framing the burning central magma cavity!
    sc.add_rock_block(Vector((0.28, -0.32, 1.94)), (0.32, 0.24, 0.34), (0.12, -0.15, 0.22), sym=True, seed=11)
    sc.add_rock_block(Vector((0.24, -0.24, 1.56)), (0.26, 0.20, 0.24), (0.05, -0.10, 0.15), sym=True, seed=12)
    # Towering Jagged Basalt Shoulder Spires & Volcanic Dorsal Spikes!
    sc.add_rock_block(Vector((0.52, 0.06, 2.38)), (0.34, 0.30, 0.38), (-0.15, 0.28, -0.15), sym=True, seed=13)
    sc.add_loft([Vector((0.46, 0.10, 2.36)), Vector((0.72, 0.22, 2.86))], [0.14, 0.025], segs=8, subdiv=2, sym=True)
    sc.add_loft([Vector((0.18, 0.26, 2.15)), Vector((0.26, 0.48, 2.74))], [0.12, 0.022], segs=8, subdiv=2, sym=True)
    sc.add_loft([Vector((0.0,  0.34, 1.75)), Vector((0.0,  0.62, 2.26))], [0.13, 0.024], segs=8, subdiv=2)

    # Sunken Angular Volcanic Helm Head (with sharp jaw crags & horn crown!)
    sc.add_rock_block(Vector((0.0, -0.14, 2.40)), (0.24, 0.28, 0.28), (0.15, 0, 0), seed=21)
    sc.add_loft([Vector((0.14, -0.16, 2.54)), Vector((0.28, -0.10, 2.84))], [0.065, 0.016], segs=8, subdiv=2, sym=True)

    # ---- RIGHT ARM: COLOSSAL VOLCANIC HAMMER / SIEGE FIST (Asymmetric Boss Weapon!) ----
    sc.add_rock_block(J["sh_R"], (0.30, 0.30, 0.32), (0, -0.2, 0), seed=31)
    sc.add_loft([J["sh_R"], J["el_R"], J["wr_R"]], [0.22, 0.20, 0.28], segs=14, subdiv=2)
    # Giant Monolithic Obsidian Siege Hammer-Fist!
    sc.add_rock_block(J["wr_R"].lerp(J["hammer_tip"], 0.55), (0.34, 0.36, 0.42), (0.18, -0.12, 0.15), seed=32, jitter=0.18)
    sc.add_rock_block(J["hammer_tip"] + Vector((-0.04, -0.06, 0.04)), (0.30, 0.32, 0.26), (0.1, 0.2, -0.1), seed=33, jitter=0.18)
    # Jagged lava crystal spikes jutting from the hammer forearm!
    sc.add_loft([J["el_R"] + Vector((-0.14, 0.06, 0.04)), J["el_R"] + Vector((-0.44, 0.18, 0.26))], [0.09, 0.018], segs=8, subdiv=2)

    # ---- LEFT ARM: HEAVY CRAGGY BASALT CLAW ARM ----
    sc.add_rock_block(J["sh_L"], (0.28, 0.28, 0.28), (0, 0.2, 0), seed=41)
    sc.add_loft([J["sh_L"], J["el_L"], J["wr_L"], J["hand_L"]], [0.20, 0.16, 0.17, 0.18], segs=14, subdiv=2)
    sc.add_rock_block(J["el_L"].lerp(J["wr_L"], 0.45), (0.20, 0.22, 0.28), (0.1, 0.1, 0), seed=42)
    # 3 Massive Rocky Claw Fingers
    for off_m, off_t in [
        (Vector((0.06, -0.16, -0.16)), Vector((-0.04, -0.22, -0.34))),
        (Vector((-0.02, -0.12, -0.18)), Vector((-0.10, -0.18, -0.38))),
        (Vector((-0.10, -0.04, -0.14)), Vector((-0.16, -0.10, -0.32))),
    ]:
        sc.add_loft([J["hand_L"], J["hand_L"] + off_m, J["hand_L"] + off_t], [0.065, 0.046, 0.014], segs=8, subdiv=2)

    # ---- MASSIVE PILLAR LEGS (Rooted firmly at Z=0!) ----
    hp, kn, an, ft = J["hip_L"], J["knee_L"], J["ankle_L"], J["foot_L"]
    sc.add_loft([hp, kn, an], [0.24, 0.20, 0.19], segs=14, subdiv=2, sym=True)
    sc.add_rock_block(hp.lerp(kn, 0.42), (0.24, 0.26, 0.30), (0.1, 0, 0), sym=True, seed=51)
    sc.add_rock_block(kn.lerp(an, 0.48), (0.21, 0.24, 0.28), (-0.1, 0, 0), sym=True, seed=52)
    sc.add_rock_block(Vector((ft.x, ft.y + 0.06, 0.10)), (0.24, 0.32, 0.12), (0, 0, 0), sym=True, seed=53)

    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0085, smooth_iters=1, smooth_factor=0.35)
    sculpt_highpoly_numpy(hp_obj, style="rock", crease_str=0.0090, detail_str=0.0075, sym=False)
    log(NAME, f"HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


def create_magma_core_and_visor(J, col):
    """Creates the burning molten lava visor & glowing chest core shards."""
    bm_h = bmesh.new()
    # Blazing visor slit eyes across sunken rock helm
    for sx in (-0.08, 0.08):
        bmesh.ops.create_uvsphere(bm_h, u_segments=14, v_segments=10, radius=1.0,
                                  matrix=Matrix.Translation(Vector((sx, -0.35, 2.42))) @ Matrix.Diagonal((0.065, 0.035, 0.025, 1.0)))
    m_h = bpy.data.meshes.new(f"{NAME}_Visor_Mesh"); bm_h.to_mesh(m_h); bm_h.free()
    visor_obj = bpy.data.objects.new(f"{NAME}_Visor", m_h)
    link_to_collection(visor_obj, col); set_smooth(visor_obj)

    bm_c = bmesh.new()
    # Molten magma heart core glowing between chest slabs
    bmesh.ops.create_icosphere(bm_c, subdivisions=2, radius=1.0,
                               matrix=Matrix.Translation(Vector((0.0, -0.32, 1.88))) @ Matrix.Diagonal((0.18, 0.12, 0.22, 1.0)))
    m_c = bpy.data.meshes.new(f"{NAME}_Core_Mesh"); bm_c.to_mesh(m_c); bm_c.free()
    core_obj = bpy.data.objects.new(f"{NAME}_Core", m_c)
    link_to_collection(core_obj, col); set_smooth(core_obj)
    return visor_obj, core_obj


def build_materials(lp_obj, visor_obj, core_obj, ao_img, norm_img):
    # 1. Charred Volcanic Basalt Rock with Pulsing Molten-Magma Voronoi Cracks!
    mat = bpy.data.materials.new(f"{NAME}_MagmaRockMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1400, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1080, 280)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Dark Charred Basalt Stone
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-740, 320)
    ramp.color_ramp.elements[0].position = 0.20; ramp.color_ramp.elements[0].color = (0.012, 0.010, 0.010, 1.0)
    ramp.color_ramp.elements[1].position = 0.90; ramp.color_ramp.elements[1].color = (0.068, 0.062, 0.060, 1.0)
    nt.links.new(ao.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    bsdf.inputs['Roughness'].default_value = 0.72  # Matte rough volcanic basalt!
    bsdf.inputs['Metallic'].default_value = 0.08
    bsdf.inputs['Specular IOR Level'].default_value = 0.35

    # Incandescent Magma Fissures (Voronoi Crackle + Deep AO Cavities -> Fiery Orange-Gold Emission!)
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 3.8; vor.location = (-1120, -140)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])

    crack = nt.nodes.new('ShaderNodeValToRGB'); crack.location = (-840, -140)
    crack.color_ramp.elements[0].position = 0.00; crack.color_ramp.elements[0].color = (1, 1, 1, 1)
    crack.color_ramp.elements[1].position = 0.048; crack.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], crack.inputs['Fac'])

    # Deep crevice glow inside chest & shoulder fractures
    ao_lava = nt.nodes.new('ShaderNodeValToRGB'); ao_lava.location = (-840, -340)
    ao_lava.color_ramp.elements[0].position = 0.12; ao_lava.color_ramp.elements[0].color = (0.85, 0.85, 0.85, 1)
    ao_lava.color_ramp.elements[1].position = 0.36; ao_lava.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(ao.outputs['Color'], ao_lava.inputs['Fac'])

    add_l = nt.nodes.new('ShaderNodeMath'); add_l.operation = 'ADD'; add_l.use_clamp = True; add_l.location = (-540, -220)
    nt.links.new(crack.outputs['Color'], add_l.inputs[0])
    nt.links.new(ao_lava.outputs['Color'], add_l.inputs[1])

    pulse = nt.nodes.new('ShaderNodeValue'); pulse.name = "MagmaPulse"; pulse.outputs[0].default_value = 11.0
    pulse.location = (-540, -380)
    mul_l = nt.nodes.new('ShaderNodeMath'); mul_l.operation = 'MULTIPLY'; mul_l.location = (-280, -260)
    nt.links.new(add_l.outputs['Value'], mul_l.inputs[0])
    nt.links.new(pulse.outputs[0], mul_l.inputs[1])

    bsdf.inputs['Emission Color'].default_value = (1.0, 0.24, 0.02, 1.0)
    nt.links.new(mul_l.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Normal Map + Heavy Rough Rock Bump
    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1080, -580)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.40; nmap.location = (-740, -580)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(mat)

    # 2. Blazing White-Hot Molten Core & Visor Material
    lmat = bpy.data.materials.new(f"{NAME}_MoltenCoreMat")
    lnt, lbsdf, _ = get_bsdf(lmat)
    lbsdf.inputs['Base Color'].default_value = (1.0, 0.35, 0.02, 1.0)
    lbsdf.inputs['Emission Color'].default_value = (1.0, 0.42, 0.04, 1.0)
    lbsdf.inputs['Emission Strength'].default_value = 18.0
    for o in (visor_obj, core_obj):
        o.data.materials.clear()
        o.data.materials.append(lmat)


def build_rig_and_animate(lp_obj, visor_obj, core_obj, J, col):
    log(NAME, "Building Golem Armature & baking 'Boss_Golem_Slam' animation...")
    arm_data = bpy.data.armatures.new(f"{NAME}_Armature")
    arm_obj = bpy.data.objects.new(f"{NAME}_Rig", arm_data)
    arm_obj.show_in_front = True
    link_to_collection(arm_obj, col)

    select_only(arm_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head = head; b.tail = tail
        if parent:
            b.parent = parent; b.use_connect = connect
        return b

    b_pel = add_bone("Pelvis", J["pelvis"], J["waist"])
    b_ch  = add_bone("Chest",  J["waist"],  J["neck"],     b_pel, True)
    b_hd  = add_bone("Head",   J["neck"],   J["head_top"], b_ch,  True)

    # Right Siege Hammer Arm
    b_uR = add_bone("UpperArm.R", J["sh_R"], J["el_R"],       b_ch, False)
    b_fR = add_bone("Forearm.R",  J["el_R"], J["wr_R"],       b_uR, True)
    add_bone("Hammer.R",          J["wr_R"], J["hammer_tip"], b_fR, True)

    # Left Basalt Claw Arm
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
    bind_rigid_object(visor_obj, arm_obj, "Head")
    bind_rigid_object(core_obj,  arm_obj, "Chest")

    # ---- ANIMATE: 'Boss_Golem_Slam' (Heavy Breath -> Overhead Hammer Windup -> SEISMIC GROUND SLAM!) ----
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
        # Windup raises hammer high overhead (t=0.45) -> Explosive Forward Ground Slam (t=0.64) -> Seismic recoil!
        wind = smooth_pulse(t, center=0.45, width=0.20)
        slam = smooth_pulse(t, center=0.64, width=0.16)
        shake = math.sin(24.0 * th) * smooth_pulse(t, center=0.66, width=0.07)

        if pulse_node:
            pulse_node.outputs[0].default_value = 6.0 + 4.0 * br + 12.0 * wind + 26.0 * slam
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        # Heavy titan stance drop during slam!
        drop = 0.03 * br + 0.14 * slam
        set_loc("Pelvis", 0.02 * math.sin(th) + 0.015 * shake, -0.06 * slam, -drop, f)
        set_rot("Pelvis", 4.0 * br - 8.0 * wind + 14.0 * slam, 0.0, -10.0 * wind + 12.0 * slam, f)
        set_rot("Chest",  5.0 * br - 14.0 * wind + 24.0 * slam, 0.0, -14.0 * wind + 18.0 * slam, f)
        set_rot("Head",  -4.0 * br - 8.0 * wind + 10.0 * slam, 0.0,  10.0 * wind - 12.0 * slam, f)

        # Right Giant Magma Hammer Arm:
        # Negative X raises forward/overhead (-112 deg), and -36 deg + Chest(+24) smashes straight down IN FRONT!
        set_rot("UpperArm.R", -112.0 * wind - 36.0 * slam + 5.0 * br, 0.0, -18.0 * wind + 14.0 * slam, f)
        set_rot("Forearm.R",   -24.0 * wind - 12.0 * slam,            0.0, 0.0, f)
        set_rot("Hammer.R",    -12.0 * wind -  6.0 * slam,            0.0, 0.0, f)

        # Left Basalt Claw Arm: Counter-balances wide outward!
        set_rot("UpperArm.L", 12.0 * wind - 16.0 * slam + 5.0 * br, 0.0, 18.0 * wind + 22.0 * slam, f)
        set_rot("Forearm.L", -16.0 - 12.0 * wind - 10.0 * slam,     0.0, 0.0, f)
        set_rot("Hand.L",    -10.0 * slam,                          0.0, 0.0, f)

        # Grounded Pillar Legs absorb the seismic drop!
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
    reset_scene(exposure=0.20)
    col_c = ensure_collection("Creature")
    col_s = ensure_collection("Studio")
    J = build_joints()

    hp = build_golem_mesh(J, col_c)
    visor, core = create_magma_core_and_visor(J, col_c)
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0160, bake_res=1024)
    build_materials(lp, visor, core, ao, norm)
    arm = build_rig_and_animate(lp, visor, core, J, col_c)

    setup_boss_lights(col_s, target=(0, 0, 1.45), rim1_col=(1.0, 0.35, 0.06), rim2_col=(0.55, 0.72, 1.0), dist_scale=1.35)
    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, visor, core], OUT_DIR, col_s,
        cam_target=(0.0, -0.05, 1.52), cam_dist=5.35, cam_z=1.82, cam_base_ang=-18.0, cam_lens=40.0, hero_frame=76
    )
    log(NAME, f"COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
