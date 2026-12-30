"""
Action-RPG Mini-Boss #3: Ashbone Wyvern Drake ('Boss03_AshboneWyvern')
- Bipedal dark-fantasy Wyvern with 3.5m wingspan solid membranes + wing claws + 4 wing fingers
- S-curved armored dragon neck, swept horns, articulated open jaw with 32 fangs & barbed whip tail
- Charred ash-obsidian scales + translucent crimson-ember SSS wing membranes + fiery eyes
- Animation ('Boss_Wyvern_WingRoar', 120f @ 24fps): Heavy majestic wingbeats + skyward dragon
  roar opening jaws wide + sinuous tail sweep with real Motion Blur!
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

NAME = "Boss03_AshboneWyvern"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", NAME)


def build_joints():
    J = {
        "pelvis":    Vector((0.0,  0.18, 0.92)),
        "chest":     Vector((0.0, -0.14, 1.24)),
        "neck_1":    Vector((0.0, -0.34, 1.56)),
        "neck_2":    Vector((0.0, -0.36, 1.88)),
        "head_base": Vector((0.0, -0.50, 2.02)),
        "snout_tip": Vector((0.0, -0.88, 1.94)),
        "jaw_hinge": Vector((0.0, -0.54, 1.92)),
        "jaw_tip":   Vector((0.0, -0.84, 1.76)),
        # Wings (L side = +X, mirrored to -X) -> huge 3.5m wingspan!
        "w_sh":      Vector((0.26, -0.16, 1.32)),
        "w_el":      Vector((0.76,  0.04, 1.52)),
        "w_wr":      Vector((1.22, -0.18, 1.98)),
        "w_tip1":    Vector((1.88,  0.12, 2.18)),  # Leading edge primary wingtip
        "w_tip2":    Vector((1.62,  0.24, 1.54)),  # Mid wing finger
        "w_tip3":    Vector((1.16,  0.22, 1.12)),  # Inner wing finger
        "w_anchor":  Vector((0.18,  0.16, 0.96)),  # Wing membrane hip anchor
        # Raptor Hind Legs
        "hip_L":     Vector((0.22,  0.16, 0.92)),
        "knee_L":    Vector((0.28, -0.06, 0.56)),
        "hock_L":    Vector((0.26,  0.22, 0.28)),
        "foot_L":    Vector((0.26,  0.06, 0.05)),
        "toe_L":     Vector((0.26, -0.16, 0.02)),
        # Long Dragon Tail
        "tail": [
            Vector((0.0, 0.26, 0.88)),
            Vector((0.0, 0.68, 0.72)),
            Vector((0.0, 1.12, 0.64)),
            Vector((0.0, 1.56, 0.72)),
            Vector((0.0, 1.96, 0.92)),
            Vector((0.0, 2.28, 1.12)),
        ],
        "eyes_L": [
            (Vector((0.104, -0.64, 2.04)), 0.029),
        ],
    }
    return J


def build_wyvern_mesh(J, col):
    log(NAME, "Sculpting Ashbone Wyvern Drake with 3.5m wingspan & membranes...")
    sc = BMeshSculptor()

    # Muscular Avian-Dragon Torso, Keel Chest & S-Curved Armored Neck
    sc.add_loft(
        [J["pelvis"], Vector((0, 0.02, 1.08)), J["chest"], J["neck_1"], J["neck_2"], J["head_base"]],
        [(0.18, 0.22), (0.24, 0.25), (0.28, 0.28), (0.14, 0.14), (0.11, 0.11), (0.10, 0.10)],
        segs=20, subdiv=3
    )
    # Sleek Avian-Dragon Sternum Keel (sharp central drake breastbone, no round pec blobs!)
    sc.add_loft(
        [Vector((0, 0.06, 0.96)), Vector((0, -0.24, 1.12)), Vector((0, -0.32, 1.28)), Vector((0, -0.34, 1.46))],
        [(0.10, 0.14), (0.14, 0.22), (0.11, 0.19), (0.08, 0.12)],
        segs=16, subdiv=2
    )
    # Armored Shoulder Deltoid Ridges seamlessly merging into the wings
    sc.add_ellipsoid(Vector((0.20, -0.15, 1.30)), (0.14, 0.13, 0.11), (0.0, 0.35, 0.1), sym=True)

    # Armored Dragon Head, Swept Horns, Nasal Horn & Articulated Open Jaw!
    sc.add_loft(
        [J["head_base"], Vector((0, -0.64, 2.03)), Vector((0, -0.78, 1.98)), J["snout_tip"]],
        [(0.11, 0.13), (0.095, 0.115), (0.070, 0.082), (0.044, 0.052)],
        segs=16, subdiv=3, up_hint=Vector((0, 0, 1))
    )
    # Twin Swept Curved Dragon Horns + Nasal Horn + Cheek Spikes
    sc.add_loft([Vector((0.07, -0.52, 2.08)), Vector((0.18, -0.32, 2.26)), Vector((0.24, -0.12, 2.38))],
                [0.040, 0.028, 0.010], segs=10, subdiv=2, sym=True)
    sc.add_loft([Vector((0.0, -0.84, 1.99)), Vector((0.0, -0.92, 2.09))], [0.024, 0.008], segs=8, subdiv=2)
    sc.add_loft([Vector((0.09, -0.54, 1.96)), Vector((0.17, -0.44, 1.98))], [0.026, 0.009], segs=8, subdiv=2, sym=True)
    # Articulated Open Lower Jaw
    sc.add_loft([Vector((0.075, -0.52, 1.92)), Vector((0.058, -0.68, 1.83)), Vector((0.022, -0.84, 1.76))],
                [0.032, 0.025, 0.020], segs=10, subdiv=2, sym=True)
    sc.add_loft([Vector((0, -0.83, 1.755)), Vector((0, -0.68, 1.80)), Vector((0, -0.48, 1.88))],
                [(0.022, 0.034), (0.028, 0.054), (0.044, 0.068)], segs=12, subdiv=2)

    # Dorsal Spines running down neck, back & long tail!
    spine_path = [J["neck_2"], J["neck_1"], J["chest"], J["pelvis"]] + J["tail"][:4]
    for i, p in enumerate(spine_path):
        sc.add_loft([p + Vector((0, 0.08, 0.06)), p + Vector((0, 0.22, 0.20))], [0.024, 0.008], segs=8, subdiv=2)

    # ---- MASSIVE 3.5m WYVERN WINGS (Arm Bones + Wing Claws + 3 Wing Fingers + Solid Membranes!) ----
    sh, el, wr = J["w_sh"], J["w_el"], J["w_wr"]
    t1, t2, t3, anc = J["w_tip1"], J["w_tip2"], J["w_tip3"], J["w_anchor"]

    # Wing arm bone & musculature
    sc.add_loft([sh, sh.lerp(el, 0.5), el, el.lerp(wr, 0.5), wr], [0.10, 0.085, 0.072, 0.062, 0.058], segs=14, subdiv=2, sym=True)
    # Wicked curved Wing-Thumb Claw at the wrist apex!
    sc.add_loft([wr, wr + Vector((0.02, -0.14, 0.12)), wr + Vector((-0.04, -0.24, 0.06))], [0.030, 0.020, 0.008], segs=8, subdiv=2, sym=True)
    # 3 Long Wing Fingers fanning out!
    sc.add_loft([wr, wr.lerp(t1, 0.5) + Vector((0, -0.04, 0.04)), t1], [0.042, 0.026, 0.011], segs=10, subdiv=2, sym=True)
    sc.add_loft([wr, wr.lerp(t2, 0.5), t2],                           [0.034, 0.022, 0.010], segs=10, subdiv=2, sym=True)
    sc.add_loft([wr, wr.lerp(t3, 0.5), t3],                           [0.030, 0.020, 0.010], segs=10, subdiv=2, sym=True)

    # Solid Thickened Wing Membranes spanning cleanly across all wing panels (watertight, zero holes!)
    # Panel 1: Inner wing (shoulder -> elbow -> wrist  TO  hip anchor -> inner trailing edge -> tip3)
    inner_mid_trail = anc.lerp(t3, 0.52) + Vector((0.0, 0.06, -0.06))
    sc.add_thick_membrane([sh, el, wr], [anc, inner_mid_trail, t3], thickness=0.028, sym=True)
    # Panel 2: Mid wing (wr -> wr..t2 -> t2  TO  wr -> wr..t3 -> t3)
    sc.add_thick_membrane([wr, wr.lerp(t2, 0.5), t2], [wr, wr.lerp(t3, 0.5), t3], thickness=0.026, sym=True)
    # Panel 3: Outer wing (wr -> wr..t1 -> t1  TO  wr -> wr..t2 -> t2)
    sc.add_thick_membrane([wr, wr.lerp(t1, 0.5), t1], [wr, wr.lerp(t2, 0.5), t2], thickness=0.026, sym=True)

    # ---- RAPTOR HIND LEGS & TALONS ----
    hp, kn, hk, ft = J["hip_L"], J["knee_L"], J["hock_L"], J["foot_L"]
    sc.add_loft([hp, hp.lerp(kn, 0.45), kn, kn.lerp(hk, 0.45), hk, ft],
                [0.14, 0.125, 0.088, 0.072, 0.052, 0.056], segs=14, subdiv=2, sym=True)
    sc.add_ellipsoid(hp.lerp(kn, 0.4) + Vector((0.03, -0.04, 0)), (0.095, 0.115, 0.16), (0.2, 0, 0), sym=True)
    for tx, ty in ((-0.07, -0.20), (0.0, -0.24), (0.07, -0.19)):
        sc.add_loft([ft, ft + Vector((tx*0.5, ty*0.5, 0.01)), ft + Vector((tx, ty, -0.035))], [0.026, 0.020, 0.009], segs=8, subdiv=2, sym=True)
    # Rear raptor dewclaw talon
    sc.add_loft([ft, ft + Vector((0, 0.13, -0.025))], [0.026, 0.009], segs=8, subdiv=2, sym=True)

    # ---- LONG DRAGON WHIP TAIL + CAUDAL SPADE FIN ----
    tpts = J["tail"]
    sc.add_loft(tpts, [0.15, 0.105, 0.076, 0.054, 0.036, 0.015], segs=14, subdiv=3, up_hint=Vector((0, 0, 1)))
    sc.add_loft([tpts[-2], tpts[-2].lerp(tpts[-1], 0.5), tpts[-1] + Vector((0, 0.16, 0.10))],
                [(0.028, 0.034), (0.034, 0.115), (0.010, 0.012)], segs=10, subdiv=2)

    hp_obj = sc.to_highpoly(f"{NAME}_HighPoly", col, voxel_size=0.0080, smooth_iters=3)
    sculpt_highpoly_numpy(hp_obj, style="dragon", crease_str=0.0062, detail_str=0.0040, sym=True)
    log(NAME, f"HighPoly sculpted: {len(hp_obj.data.vertices):,} verts")
    return hp_obj


def create_wyvern_eyes_and_teeth(J, col):
    bm_e = bmesh.new()
    for side in (1.0, -1.0):
        pos, r = J["eyes_L"][0]
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=1.0,
                                  matrix=Matrix.Translation(Vector((pos.x*side, pos.y, pos.z))) @ Matrix.Scale(r, 4))
    me = bpy.data.meshes.new(f"{NAME}_Eyes_Mesh"); bm_e.to_mesh(me); bm_e.free()
    eyes = bpy.data.objects.new(f"{NAME}_Eyes", me); link_to_collection(eyes, col); set_smooth(eyes)

    def make_teeth_row(is_upper):
        bm = bmesh.new()
        for side in (1.0, -1.0):
            for i in range(8):
                t = i / 7.0
                if is_upper:
                    p0 = Vector(((0.030 + t*0.052)*side, -0.84 + t*0.24, 1.93 + t*0.04))
                    flen = 0.052 if i == 1 else (0.032 - t*0.010)
                    p1 = p0 + Vector((0, 0.012, -flen))
                else:
                    p0 = Vector(((0.024 + t*0.044)*side, -0.81 + t*0.22, 1.77 + t*0.11))
                    flen = 0.040 if i == 1 else (0.026 - t*0.008)
                    p1 = p0 + Vector((0, 0.010, flen))
                dv = p1 - p0
                q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
                bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=8,
                                      radius1=0.0085 if i == 1 else 0.0055, radius2=0.001, depth=dv.length,
                                      matrix=Matrix.Translation(p0.lerp(p1, 0.5)) @ q.to_matrix().to_4x4())
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        m = bpy.data.meshes.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}_Mesh"); bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new(f"{NAME}_Teeth{'Up' if is_upper else 'Lo'}", m); link_to_collection(o, col); set_smooth(o)
        return o

    return eyes, make_teeth_row(True), make_teeth_row(False)


def build_materials(lp_obj, eyes, teeth_up, teeth_lo, ao_img, norm_img):
    # Charred Ash-Obsidian Scales blending into Translucent Dark Crimson Wing Membranes (|X| > 0.42!)
    mat = bpy.data.materials.new(f"{NAME}_WyvernMat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1450, 0)
    ao = nt.nodes.new('ShaderNodeTexImage'); ao.image = ao_img; ao.location = (-1100, 260)
    nt.links.new(tc.outputs['UV'], ao.inputs['Vector'])

    # Body Ash-Obsidian Dragon Hide (darker charred obsidian contrast vs crimson wings!)
    body_r = nt.nodes.new('ShaderNodeValToRGB'); body_r.location = (-760, 340)
    body_r.color_ramp.elements[0].position = 0.22; body_r.color_ramp.elements[0].color = (0.008, 0.007, 0.008, 1.0)
    body_r.color_ramp.elements[1].position = 0.90; body_r.color_ramp.elements[1].color = (0.085, 0.072, 0.068, 1.0)
    nt.links.new(ao.outputs['Color'], body_r.inputs['Fac'])

    # Wing Membrane Crimson-Leathery Color (blended automatically where |X| > 0.40!)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-1260, 560)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    abs_x = nt.nodes.new('ShaderNodeMath'); abs_x.operation = 'ABSOLUTE'; abs_x.location = (-1060, 560)
    nt.links.new(sep.outputs['X'], abs_x.inputs[0])
    w_mask = nt.nodes.new('ShaderNodeMapRange'); w_mask.clamp = True; w_mask.location = (-860, 560)
    w_mask.inputs['From Min'].default_value = 0.42; w_mask.inputs['From Max'].default_value = 0.85
    nt.links.new(abs_x.outputs['Value'], w_mask.inputs['Value'])

    wing_r = nt.nodes.new('ShaderNodeValToRGB'); wing_r.location = (-760, 120)
    wing_r.color_ramp.elements[0].position = 0.20; wing_r.color_ramp.elements[0].color = (0.04, 0.006, 0.005, 1.0)
    wing_r.color_ramp.elements[1].position = 0.90; wing_r.color_ramp.elements[1].color = (0.28, 0.045, 0.025, 1.0)
    nt.links.new(ao.outputs['Color'], wing_r.inputs['Fac'])

    _, mfac, ca, cb, cout = new_mix_rgb(nt, 'MIX', factor=0.5, loc=(-420, 360))
    nt.links.new(w_mask.outputs['Result'], mfac)
    nt.links.new(body_r.outputs['Color'], ca)
    nt.links.new(wing_r.outputs['Color'], cb)
    nt.links.new(cout, bsdf.inputs['Base Color'])

    # Wet Crevice Roughness + Crimson Wing SSS!
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-440, 120)
    rr.color_ramp.elements[0].position = 0.25; rr.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1.0)
    rr.color_ramp.elements[1].position = 0.85; rr.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1.0)
    nt.links.new(ao.outputs['Color'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Coat Weight'].default_value = 0.42
    bsdf.inputs['Coat Roughness'].default_value = 0.14
    bsdf.inputs['Subsurface Weight'].default_value = 0.35
    bsdf.inputs['Subsurface Scale'].default_value = 0.028
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.16, 0.05)

    ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = norm_img; ntex.location = (-1080, -320)
    nt.links.new(tc.outputs['UV'], ntex.inputs['Vector'])
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = 1.35; nmap.location = (-740, -320)
    nt.links.new(ntex.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(mat)

    # Fiery Orange-Amber Dragon Eyes
    emat = bpy.data.materials.new(f"{NAME}_EyesMat")
    _, ebsdf, _ = get_bsdf(emat)
    ebsdf.inputs['Base Color'].default_value = (0.04, 0.01, 0.0, 1.0)
    ebsdf.inputs['Emission Color'].default_value = (1.0, 0.38, 0.02, 1.0)
    ebsdf.inputs['Emission Strength'].default_value = 9.0
    eyes.data.materials.clear(); eyes.data.materials.append(emat)

    tmat = bpy.data.materials.new(f"{NAME}_TeethMat")
    _, tbsdf, _ = get_bsdf(tmat)
    tbsdf.inputs['Base Color'].default_value = (0.82, 0.78, 0.66, 1.0)
    tbsdf.inputs['Roughness'].default_value = 0.16
    for o in (teeth_up, teeth_lo):
        o.data.materials.clear(); o.data.materials.append(tmat)


def build_rig_and_animate(lp_obj, eyes, teeth_up, teeth_lo, J, col):
    log(NAME, "Building Wyvern Armature & baking 'Boss_Wyvern_WingRoar' animation...")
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

    b_pel = add_bone("Pelvis",  J["pelvis"],    J["chest"])
    b_ch  = add_bone("Chest",   J["chest"],     J["neck_1"],    b_pel, True)
    b_n1  = add_bone("Neck_01", J["neck_1"],    J["neck_2"],    b_ch,  True)
    b_n2  = add_bone("Neck_02", J["neck_2"],    J["head_base"], b_n1,  True)
    b_hd  = add_bone("Head",    J["head_base"], J["snout_tip"], b_n2,  True)
    add_bone("Jaw",             J["jaw_hinge"], J["jaw_tip"],   b_hd,  False)

    # 5-Bone Tail
    prev = b_pel
    for i in range(len(J["tail"]) - 1):
        prev = add_bone(f"Tail_0{i+1}", J["tail"][i], J["tail"][i+1], prev, connect=(i > 0))

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        def M(v): return Vector((v.x * sgn, v.y, v.z))
        # Huge Articulated Wings (Upper -> Forearm -> Primary Tip + Mid Finger)
        bw1 = add_bone(f"Wing_Upper.{side}", M(J["w_sh"]), M(J["w_el"]),   b_ch, False)
        bw2 = add_bone(f"Wing_Fore.{side}",  M(J["w_el"]), M(J["w_wr"]),   bw1,  True)
        add_bone(f"Wing_Tip1.{side}",        M(J["w_wr"]), M(J["w_tip1"]), bw2,  True)
        add_bone(f"Wing_Tip2.{side}",        M(J["w_wr"]), M(J["w_tip2"]), bw2,  False)
        add_bone(f"Wing_Tip3.{side}",        M(J["w_wr"]), M(J["w_tip3"]), bw2,  False)
        # Raptor Legs
        bt = add_bone(f"Thigh.{side}", M(J["hip_L"]),  M(J["knee_L"]), b_pel, False)
        bs = add_bone(f"Shin.{side}",  M(J["knee_L"]), M(J["hock_L"]), bt,    True)
        bh = add_bone(f"Hock.{side}",  M(J["hock_L"]), M(J["foot_L"]), bs,    True)
        add_bone(f"Talons.{side}",     M(J["foot_L"]), M(J["toe_L"]),  bh,    True)

    bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.select_all(action='DESELECT')
    lp_obj.select_set(True); arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

    select_only(lp_obj)
    amod = next((m for m in lp_obj.modifiers if m.type == 'ARMATURE'), None)
    if amod:
        bpy.ops.object.modifier_move_to_index(modifier=amod.name, index=0)
    bind_rigid_object(eyes,     arm_obj, "Head")
    bind_rigid_object(teeth_up, arm_obj, "Head")
    bind_rigid_object(teeth_lo, arm_obj, "Jaw")

    # ---- ANIMATE: 'Boss_Wyvern_WingRoar' (Majestic Wingbeat + Skyward Dragon Roar + Tail Lash!) ----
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

    frames = list(range(1, 121, 2)) + [121]
    for f in frames:
        t = ((f - 1) % 120) / 120.0
        th = 2.0 * math.pi * t
        br = bio_breath(2.0 * th)
        roar = smooth_pulse(t, center=0.60, width=0.25)
        flap = math.sin(2.0 * th)

        set_loc("Pelvis", 0.02 * math.sin(th), -0.02 * roar, -0.03 * br + 0.06 * roar, f)
        set_rot("Pelvis",  4.0 * br - 10.0 * roar, 0.0, 4.0 * math.sin(th), f)
        set_rot("Chest",   5.0 * br - 12.0 * roar, 0.0, 5.0 * math.sin(th - 0.4), f)

        # Skyward Roar Neck S-arch + Wide Jaw Opening!
        set_rot("Neck_01",  6.0 * br - 14.0 * roar, 0.0, -7.0 * math.sin(th - 0.4), f)
        set_rot("Neck_02", -5.0 * br - 12.0 * roar, 0.0, -6.0 * math.sin(th - 0.8), f)
        set_rot("Head",     4.0 * br - 16.0 * roar, 4.0 * math.sin(th), -8.0 * math.sin(th - 1.1), f)
        set_rot("Jaw",      3.0 + 5.0 * br + 32.0 * roar, 0.0, 0.0, f)

        # Massive Wingbeats + Wide Dramatic Threat Spread during Roar!
        for side, sgn in (("L", 1.0), ("R", -1.0)):
            w_lift = 14.0 * flap + 18.0 * roar
            w_lag  = 16.0 * math.sin(2.0 * th - 0.55) + 14.0 * roar
            w_tip  = 16.0 * math.sin(2.0 * th - 1.05) + 10.0 * roar
            set_rot(f"Wing_Upper.{side}", -6.0 * roar,  sgn * (-w_lift * 0.55), -sgn * (14.0 * roar + 8.0 * flap), f)
            set_rot(f"Wing_Fore.{side}",   0.0,         sgn * (-w_lag * 0.45),  -sgn * (12.0 * roar + 6.0 * flap), f)
            set_rot(f"Wing_Tip1.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.55), f)
            set_rot(f"Wing_Tip2.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.45), f)
            set_rot(f"Wing_Tip3.{side}",   0.0,         0.0,                    -sgn * (w_tip * 0.35), f)

            # Grounded Raptor Legs compensate Pelvis heave!
            kf = 5.0 * br - 8.0 * roar
            set_rot(f"Thigh.{side}", -kf,       0.0, 0.0, f)
            set_rot(f"Shin.{side}",   kf * 1.4, 0.0, 0.0, f)
            set_rot(f"Hock.{side}",  -kf * 0.4, 0.0, 0.0, f)

        # Dragon Tail sinuous wave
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
    eyes, t_up, t_lo = create_wyvern_eyes_and_teeth(J, col_c)
    lp, ao, norm = retopo_and_bake(hp, NAME, col_c, OUT_DIR, lowpoly_voxel=0.0135, bake_res=1024)
    build_materials(lp, eyes, t_up, t_lo, ao, norm)
    arm = build_rig_and_animate(lp, eyes, t_up, t_lo, J, col_c)

    # Strong warm ember backlight so translucent crimson wing membranes GLOW!
    setup_boss_lights(col_s, target=(0, 0, 1.35), rim1_col=(1.0, 0.30, 0.08), rim2_col=(0.65, 0.80, 1.0), dist_scale=1.5)
    render_boss_pack_outputs(
        NAME, lp, arm, [arm, lp, eyes, t_up, t_lo], OUT_DIR, col_s,
        cam_target=(0.0, 0.0, 1.25), cam_dist=5.35, cam_z=1.75, cam_base_ang=22.0, cam_lens=40.0, hero_frame=72
    )
    log(NAME, f"COMPLETE in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
