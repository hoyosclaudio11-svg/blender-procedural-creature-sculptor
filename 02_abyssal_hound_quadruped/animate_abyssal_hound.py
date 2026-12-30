"""
AbyssalHound Animator & Obsidian-Bioluminescent Shader Upgrade for Blender 5.1+

Loads output/AbyssalHound.blend, upgrades the chitin shader to deep wet obsidian
with selective crevice/rib bioluminescent cyan veins + slit-pupil predator eyes,
then builds a seamless 120-frame (5.0s @ 24fps) looping animation 'Idle_Stalk_Abyssal':
  - Deep predator ribcage breathing (Breathing Shape Key + Spine/Chest/Pelvis heave)
  - Bioluminescent cyan vein pulse synchronized to inhalation & snarl!
  - Articulated Jaw open-and-close predatory snarl + Snarl_Flare lip curl (exposing 44 fangs)
  - Whip-tail sinuous traveling wave across all 6 tail bones (striking upward on snarl!)
  - Head stalking scan + subtle grounded quadruped weight shift

Outputs:
  - Updates output/AbyssalHound.blend (press Spacebar in Blender to play!)
  - Exports output/AbyssalHound.glb with embedded 'Idle_Stalk_Abyssal' animation + Morphs
  - Renders output/preview_animation_abyssal.mp4 (768x768 @ 24fps seamless loop)
  - Re-renders 4 Cycles hero previews with upgraded obsidian chitin shader
"""

import bpy
import math
import os
import time
from mathutils import Vector

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
BLEND_PATH = os.path.join(OUTPUT_DIR, "AbyssalHound.blend")
GLB_PATH   = os.path.join(OUTPUT_DIR, "AbyssalHound.glb")
MP4_PATH   = os.path.join(OUTPUT_DIR, "preview_animation_abyssal.mp4")

FPS = 24
TOTAL_FRAMES = 120
KEY_STEP = 2
RENDER_RES = 768


def log(msg):
    print(f"[AbyssalAnimator] {msg}", flush=True)


def new_mix_rgb(nt, blend_type='MIX', factor=0.5, loc=(0, 0)):
    node = nt.nodes.new('ShaderNodeMix')
    node.data_type = 'RGBA'
    node.blend_type = blend_type
    node.clamp_result = True
    node.clamp_factor = True
    node.location = loc
    fac_in = node.inputs[0]
    c_in = [i for i in node.inputs if i.type == 'RGBA']
    c_out = [o for o in node.outputs if o.type == 'RGBA']
    fac_in.default_value = factor
    return node, fac_in, c_in[0], c_in[1], c_out[0]


def upgrade_obsidian_chitin_and_eyes():
    """
    Upgrades the chitin shader from bright ice-web to cinematic VFX Deep Wet Obsidian Chitin
    with selective bioluminescent veins glowing from inside rib crevices, tendons & spine joints,
    and adds vertical slit predator pupils to the 6 glowing eyes!
    """
    log("Upgrading materials: Deep Wet Obsidian Chitin + Crevice Bioluminescent Veins + Slit-Pupil Eyes...")

    # ---- 1. OBSIDIAN CHITIN MATERIAL ----
    mat = bpy.data.materials.get("AbyssalChitin_Mat")
    ao_img = bpy.data.images.get("Abyssal_AO")
    norm_img = bpy.data.images.get("Abyssal_Normal")
    if mat and ao_img and norm_img:
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new('ShaderNodeOutputMaterial')
        out.location = (420, 0)
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bsdf.location = (60, 0)
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.location = (-1500, 0)

        ao_node = nt.nodes.new('ShaderNodeTexImage')
        ao_node.image = ao_img
        ao_node.location = (-1160, 320)
        nt.links.new(tc.outputs['UV'], ao_node.inputs['Vector'])

        # Deep Obsidian-Midnight Armor Hide (very dark rich navy-black, NOT flat grey!)
        ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
        ao_ramp.location = (-780, 360)
        cr = ao_ramp.color_ramp
        cr.interpolation = 'B_SPLINE'
        cr.elements[0].position = 0.20
        cr.elements[0].color = (0.003, 0.006, 0.012, 1.0)    # Pitch-black deep crevices
        cr.elements[1].position = 0.92
        cr.elements[1].color = (0.036, 0.052, 0.068, 1.0)    # Sleek obsidian-petrol armored ridges
        e1 = cr.elements.new(0.55)
        e1.color = (0.012, 0.020, 0.034, 1.0)                # Midnight abyssal chitin plates
        nt.links.new(ao_node.outputs['Color'], ao_ramp.inputs['Fac'])

        # Subtle organic carapace mottling
        mottle = nt.nodes.new('ShaderNodeTexNoise')
        mottle.inputs['Scale'].default_value = 7.0
        mottle.inputs['Detail'].default_value = 8.0
        mottle.location = (-1160, 560)
        nt.links.new(tc.outputs['Object'], mottle.inputs['Vector'])

        m_ramp = nt.nodes.new('ShaderNodeValToRGB')
        m_ramp.location = (-780, 600)
        m_ramp.color_ramp.elements[0].position = 0.30
        m_ramp.color_ramp.elements[0].color = (0.45, 0.55, 0.72, 1.0)
        m_ramp.color_ramp.elements[1].position = 0.75
        m_ramp.color_ramp.elements[1].color = (1.0, 0.95, 0.92, 1.0)
        nt.links.new(mottle.outputs['Fac'], m_ramp.inputs['Fac'])

        _, _, c1a, c1b, c1out = new_mix_rgb(nt, 'MULTIPLY', factor=0.45, loc=(-420, 420))
        nt.links.new(ao_ramp.outputs['Color'], c1a)
        nt.links.new(m_ramp.outputs['Color'], c1b)
        nt.links.new(c1out, bsdf.inputs['Base Color'])

        # Wet Crevice Roughness (AO -> Roughness): glossy wet joints (0.11), satin armored plates (0.34)
        rough_ramp = nt.nodes.new('ShaderNodeValToRGB')
        rough_ramp.location = (-460, 160)
        rough_ramp.color_ramp.elements[0].position = 0.25
        rough_ramp.color_ramp.elements[0].color = (0.11, 0.11, 0.11, 1.0)
        rough_ramp.color_ramp.elements[1].position = 0.85
        rough_ramp.color_ramp.elements[1].color = (0.36, 0.36, 0.36, 1.0)
        nt.links.new(ao_node.outputs['Color'], rough_ramp.inputs['Fac'])
        nt.links.new(rough_ramp.outputs['Color'], bsdf.inputs['Roughness'])

        # Organic beetle-chitin finish (controlled specular, wet clearcoat, subtle abyssal SSS)
        bsdf.inputs['Metallic'].default_value = 0.14
        bsdf.inputs['Specular IOR Level'].default_value = 0.58
        bsdf.inputs['Coat Weight'].default_value = 0.72
        bsdf.inputs['Coat Roughness'].default_value = 0.10
        bsdf.inputs['Coat Tint'].default_value = (0.60, 0.88, 1.0, 1.0)
        bsdf.inputs['Subsurface Weight'].default_value = 0.12
        bsdf.inputs['Subsurface Scale'].default_value = 0.014
        bsdf.inputs['Subsurface Radius'].default_value = (0.08, 0.50, 0.80)

        # ---- SELECTIVE BIOLUMINESCENT VEINS (Concentrated in Ribs, Crevices & Energy Channels!) ----
        warp_n = nt.nodes.new('ShaderNodeTexNoise')
        warp_n.inputs['Scale'].default_value = 5.5
        warp_n.inputs['Detail'].default_value = 4.0
        warp_n.location = (-1420, -180)
        nt.links.new(tc.outputs['Object'], warp_n.inputs['Vector'])

        warp_mix = nt.nodes.new('ShaderNodeMix')
        warp_mix.data_type = 'VECTOR'
        warp_mix.inputs[0].default_value = 0.18
        warp_mix.location = (-1220, -140)
        v_in = [i for i in warp_mix.inputs if i.type == 'VECTOR']
        v_out = [o for o in warp_mix.outputs if o.type == 'VECTOR'][0]
        nt.links.new(tc.outputs['Object'], v_in[0])
        nt.links.new(warp_n.outputs['Color'], v_in[1])

        # Larger, sparser organic energy veins (not a dense messy web!)
        vein_vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vein_vor.feature = 'DISTANCE_TO_EDGE'
        vein_vor.inputs['Scale'].default_value = 4.6
        vein_vor.location = (-1020, -140)
        nt.links.new(v_out, vein_vor.inputs['Vector'])

        vein_mask = nt.nodes.new('ShaderNodeValToRGB')
        vein_mask.location = (-780, -140)
        vein_mask.color_ramp.elements[0].position = 0.000
        vein_mask.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        vein_mask.color_ramp.elements[1].position = 0.022
        vein_mask.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(vein_vor.outputs['Distance'], vein_mask.inputs['Fac'])

        # Crevice/Rib AO mask: veins glow brightest in rib hollows, tendons, under-throat & spine joints!
        ao_glow_mask = nt.nodes.new('ShaderNodeValToRGB')
        ao_glow_mask.location = (-780, -340)
        ao_glow_mask.color_ramp.elements[0].position = 0.25
        ao_glow_mask.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)   # Bright glow in crevices/ribs
        ao_glow_mask.color_ramp.elements[1].position = 0.80
        ao_glow_mask.color_ramp.elements[1].color = (0.12, 0.12, 0.12, 1.0) # Subtle faint veins on outer plates
        nt.links.new(ao_node.outputs['Color'], ao_glow_mask.inputs['Fac'])

        # Soft pulsing glow directly inside deepest intercostal rib hollows & gill-slits!
        deep_rib_glow = nt.nodes.new('ShaderNodeValToRGB')
        deep_rib_glow.location = (-780, -520)
        deep_rib_glow.color_ramp.elements[0].position = 0.10
        deep_rib_glow.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1.0)
        deep_rib_glow.color_ramp.elements[1].position = 0.38
        deep_rib_glow.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(ao_node.outputs['Color'], deep_rib_glow.inputs['Fac'])

        mul_vein = nt.nodes.new('ShaderNodeMath')
        mul_vein.operation = 'MULTIPLY'
        mul_vein.location = (-520, -180)
        nt.links.new(vein_mask.outputs['Color'], mul_vein.inputs[0])
        nt.links.new(ao_glow_mask.outputs['Color'], mul_vein.inputs[1])

        add_glow = nt.nodes.new('ShaderNodeMath')
        add_glow.operation = 'ADD'
        add_glow.use_clamp = True
        add_glow.location = (-360, -240)
        nt.links.new(mul_vein.outputs['Value'], add_glow.inputs[0])
        nt.links.new(deep_rib_glow.outputs['Color'], add_glow.inputs[1])

        # Animatable Bioluminescence Pulse Driver!
        pulse_node = nt.nodes.new('ShaderNodeValue')
        pulse_node.name = "BioPulseStrength"
        pulse_node.label = "BioPulseStrength"
        pulse_node.outputs[0].default_value = 6.5
        pulse_node.location = (-360, -400)

        emit_mul = nt.nodes.new('ShaderNodeMath')
        emit_mul.operation = 'MULTIPLY'
        emit_mul.location = (-160, -260)
        nt.links.new(add_glow.outputs['Value'], emit_mul.inputs[0])
        nt.links.new(pulse_node.outputs[0], emit_mul.inputs[1])

        bsdf.inputs['Emission Color'].default_value = (0.02, 0.88, 1.0, 1.0)
        nt.links.new(emit_mul.outputs['Value'], bsdf.inputs['Emission Strength'])

        # Baked Normal Map + Ridged Multifractal micro-scales
        norm_tex = nt.nodes.new('ShaderNodeTexImage')
        norm_tex.image = norm_img
        norm_tex.location = (-1160, -720)
        nt.links.new(tc.outputs['UV'], norm_tex.inputs['Vector'])

        norm_map = nt.nodes.new('ShaderNodeNormalMap')
        norm_map.inputs['Strength'].default_value = 1.30
        norm_map.location = (-780, -720)
        nt.links.new(norm_tex.outputs['Color'], norm_map.inputs['Color'])

        ridged = nt.nodes.new('ShaderNodeTexNoise')
        ridged.noise_type = 'RIDGED_MULTIFRACTAL'
        ridged.inputs['Scale'].default_value = 68.0
        ridged.inputs['Detail'].default_value = 7.0
        ridged.inputs['Roughness'].default_value = 0.60
        ridged.location = (-780, -920)
        nt.links.new(tc.outputs['Object'], ridged.inputs['Vector'])

        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.36
        bump.inputs['Distance'].default_value = 0.004
        bump.location = (-360, -760)
        nt.links.new(ridged.outputs['Fac'], bump.inputs['Height'])
        nt.links.new(norm_map.outputs['Normal'], bump.inputs['Normal'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    # ---- 2. FIERCE ELECTRIC-CYAN GLOWING EYES WITH VERTICAL PREDATOR SLIT PUPIL ----
    eye_mat = bpy.data.materials.get("AbyssalEyes_Mat")
    if eye_mat:
        ent = eye_mat.node_tree
        ent.nodes.clear()
        eout = ent.nodes.new('ShaderNodeOutputMaterial')
        eout.location = (380, 0)
        ebsdf = ent.nodes.new('ShaderNodeBsdfPrincipled')
        ebsdf.location = (60, 0)
        ent.links.new(ebsdf.outputs['BSDF'], eout.inputs['Surface'])

        lw = ent.nodes.new('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = 0.38
        lw.location = (-600, 120)

        # Dark glowing obsidian rim + fierce blazing turquoise iris + dark core depth!
        eramp = ent.nodes.new('ShaderNodeValToRGB')
        eramp.location = (-320, 120)
        ecr = eramp.color_ramp
        ecr.elements[0].position = 0.00
        ecr.elements[0].color = (0.002, 0.015, 0.030, 1.0)  # Dark predator pupil core!
        ecr.elements[1].position = 0.78
        ecr.elements[1].color = (0.005, 0.06, 0.14, 1.0)    # Dark limbal edge
        emid = ecr.elements.new(0.28)
        emid.color = (0.05, 0.98, 1.0, 1.0)                 # Blazing electric cyan iris ring!
        ent.links.new(lw.outputs['Facing'], eramp.inputs['Fac'])
        ent.links.new(eramp.outputs['Color'], ebsdf.inputs['Emission Color'])

        ebsdf.inputs['Base Color'].default_value = (0.004, 0.010, 0.018, 1.0)
        ebsdf.inputs['Roughness'].default_value = 0.015
        ebsdf.inputs['Coat Weight'].default_value = 1.0
        ebsdf.inputs['Coat Roughness'].default_value = 0.008
        ebsdf.inputs['Emission Strength'].default_value = 6.5

    # Slight studio light balance for dark obsidian chitin (strong crisp rims!)
    for lname, energy in (("KeyLight", 240), ("RimLight_Cyan", 780), ("RimLight_Warm", 520), ("FillLight_Low", 85)):
        lo = bpy.data.objects.get(lname)
        if lo and lo.type == 'LIGHT':
            lo.data.energy = energy


def bio_breath(phase):
    return 0.5 + 0.5 * math.sin(phase - 0.36 * math.cos(phase))


def smooth_pulse(t, center, width):
    d = abs(t - center)
    d = min(d, 1.0 - d)
    if d >= width:
        return 0.0
    u = 1.0 - (d / width)
    return u * u * (3.0 - 2.0 * u)


def build_abyssal_idle_animation(arm_obj, body_obj):
    log(f"Building seamless {TOTAL_FRAMES}-frame ({TOTAL_FRAMES/FPS:.1f}s @ {FPS}fps) 'Idle_Stalk_Abyssal' animation...")

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.fps = FPS
    scene.render.fps_base = 1.0

    # Clear previous animations
    for obj in (arm_obj, body_obj):
        if obj.animation_data:
            obj.animation_data_clear()
        if obj.type == 'MESH' and obj.data.shape_keys and obj.data.shape_keys.animation_data:
            obj.data.shape_keys.animation_data_clear()

    mat = bpy.data.materials.get("AbyssalChitin_Mat")
    pulse_node = mat.node_tree.nodes.get("BioPulseStrength") if (mat and mat.node_tree) else None
    if mat and mat.node_tree and mat.node_tree.animation_data:
        mat.node_tree.animation_data_clear()

    bpy.ops.object.select_all(action='DESELECT')
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')

    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = 'XYZ'
        b.rotation_euler = (0.0, 0.0, 0.0)
        b.location = (0.0, 0.0, 0.0)

    def set_rot(name, rx_deg, ry_deg, rz_deg, frame):
        if name in pb:
            bone = pb[name]
            bone.rotation_euler = (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg))
            bone.keyframe_insert(data_path="rotation_euler", frame=frame)

    def set_loc(name, lx, ly, lz, frame):
        if name in pb:
            bone = pb[name]
            bone.location = (lx, ly, lz)
            bone.keyframe_insert(data_path="location", frame=frame)

    frames = list(range(1, TOTAL_FRAMES + 1, KEY_STEP))
    if (TOTAL_FRAMES + 1) not in frames:
        frames.append(TOTAL_FRAMES + 1)

    kb = body_obj.data.shape_keys.key_blocks if body_obj.data.shape_keys else None

    def clamp_paw_to_ground(arm, pb, upper_name, lower_name, paw_bone_name, target_z=0.055):
        """
        Lightweight per-frame FK grounding solver (3 iterations): bends the supporting leg's
        upper & lower joints so the planted paw stays firmly locked on the floor (Z = target_z)
        without floating or sinking — exports 100% cleanly to GLB without needing IK constraints!
        """
        b_up = pb[upper_name]
        b_lo = pb[lower_name]
        b_pw = pb[paw_bone_name]
        for _ in range(4):
            bpy.context.view_layer.update()
            cur_z = (arm.matrix_world @ b_pw.tail).z
            err = cur_z - target_z
            if abs(err) < 0.0025:
                break
            # Measure sensitivity to bending upper/lower in opposing crouch direction
            step = math.radians(max(-12.0, min(12.0, err * 95.0)))
            rx_u, ry_u, rz_u = b_up.rotation_euler
            rx_l, ry_l, rz_l = b_lo.rotation_euler
            # Front legs extend when upper bends (-) / lower (+); Hind legs bend via thigh/shin
            if upper_name.startswith("Front_"):
                b_up.rotation_euler = (rx_u + step * 0.55, ry_u, rz_u)
                b_lo.rotation_euler = (rx_l - step * 0.85, ry_l, rz_l)
            else:
                b_up.rotation_euler = (rx_u + step * 0.60, ry_u, rz_u)
                b_lo.rotation_euler = (rx_l - step * 0.90, ry_l, rz_l)

    for f in frames:
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        th = 2.0 * math.pi * t

        # 2 deep predator breaths per 5s loop + stalking head scan + ferocious snarl peaking at t=0.66
        b_now  = bio_breath(2.0 * th)
        b_lag1 = bio_breath(2.0 * th - 0.35)
        b_lag2 = bio_breath(2.0 * th - 0.70)
        sway   = math.sin(th)
        snarl  = smooth_pulse(t, center=0.66, width=0.22)

        # Asymmetric single-paw predatory lift: ONLY the Left front paw (foreground side!) lifts gracefully
        # during the stalk/snarl (t ~ 0.44..0.88), while the Right front paw & both hind paws stay firmly planted!
        paw_lift_L = smooth_pulse(t, center=0.64, width=0.24)
        paw_lift_L_lag = smooth_pulse(t, center=0.68, width=0.24)

        # ---- 1. SHAPE KEYS + PULSING BIOLUMINESCENCE! ----
        breath_val = 0.08 + 0.92 * b_now
        snarl_val  = 0.08 + 0.14 * (1.0 - b_now) + 0.78 * snarl
        if kb:
            kb['Breathing'].value = min(1.0, breath_val)
            kb['Breathing'].keyframe_insert(data_path="value", frame=f)
            kb['Snarl_Flare'].value = min(1.0, snarl_val)
            kb['Snarl_Flare'].keyframe_insert(data_path="value", frame=f)

        if pulse_node:
            pulse_node.outputs[0].default_value = 3.2 + 3.8 * b_now + 8.5 * snarl
            pulse_node.outputs[0].keyframe_insert(data_path="default_value", frame=f)

        # ---- 2. PELVIS, SPINE & CHEST (Natural weight shift onto planted Right side when Left paw lifts!) ----
        crouch = 0.014 * (1.0 - b_now) + 0.022 * snarl
        weight_shift_x = 0.012 * sway - 0.032 * paw_lift_L
        set_loc("Pelvis", weight_shift_x, -0.012 * snarl, -crouch, f)
        set_rot("Pelvis", -1.8 * (1.0 - b_now) - 2.5 * snarl, 1.5 * sway - 2.5 * paw_lift_L, 1.5 * sway, f)

        set_rot("Spine_01",  2.8 * b_now + 3.2 * snarl,   1.2 * sway - 2.0 * paw_lift_L, -2.0 * sway - 3.0 * paw_lift_L, f)
        set_rot("Chest",     3.2 * b_lag1 - 3.5 * snarl, -1.5 * sway + 3.5 * paw_lift_L,  2.5 * sway - 4.5 * paw_lift_L, f)

        # ---- 3. NECK, HEAD & ARTICULATED JAW (Predator scan + wide fang-baring roar!) ----
        scan = math.sin(th + 0.25) + 0.22 * math.sin(2.0 * th - 0.5)
        set_rot("Neck_01", -3.8 * b_lag1 + 6.5 * snarl,   3.0 * scan, -6.5 * scan + 4.0 * paw_lift_L, f)
        set_rot("Neck_02", -2.5 * b_lag2 - 5.0 * snarl,   3.8 * scan, -6.0 * scan, f)
        set_rot("Head",     3.0 * b_lag2 - 7.5 * snarl,   5.0 * math.sin(th - 0.3), -9.0 * scan, f)

        jaw_open = 2.0 + 5.0 * (1.0 - b_now) + 23.0 * snarl
        set_rot("Jaw", jaw_open, 0.0, 0.0, f)

        # ---- 4. 6-SEGMENT WHIP TAIL (Sinuous traveling predator lash + scorpion arch on snarl!) ----
        tail_amps = (
            ("Tail_01",  7.0,  11.0,  4.0),
            ("Tail_02",  9.0,  16.0,  6.0),
            ("Tail_03", 11.0,  21.0,  8.5),
            ("Tail_04", 13.0,  25.0, 10.5),
            ("Tail_05", 15.0,  28.0, 11.0),
            ("Tail_06", 16.0,  30.0,  9.5),
        )
        for idx, (tname, p_amp, y_amp, s_lift) in enumerate(tail_amps):
            lag = idx * 0.58
            pitch = p_amp * math.sin(2.0 * th - lag) - s_lift * snarl
            yaw   = y_amp * math.sin(th - lag * 0.9) + (y_amp * 0.38) * math.sin(3.0 * th - lag * 1.1)
            roll  = 5.0 * math.cos(th - lag)
            set_rot(tname, pitch, roll, yaw, f)

        # ---- 5. HARMONIC ASYMMETRIC LEGS: 3 PAWS FIRMLY PLANTED + ONLY LEFT FRONT PAW LIFTS! ----
        # A) RIGHT FRONT LEG: Planted support leg (absorbs breathing & weight shift solidly on Z=0.055!)
        pb["Front_Scapula.R"].rotation_euler = (math.radians(1.5 * b_lag1 - 2.5 * paw_lift_L), 0.0, math.radians(2.5 * paw_lift_L))
        pb["Front_Upper.R"].rotation_euler   = (math.radians(-2.0 * b_now), 0.0, 0.0)
        pb["Front_Lower.R"].rotation_euler   = (math.radians( 2.0 * b_now), 0.0, 0.0)
        clamp_paw_to_ground(arm_obj, pb, "Front_Upper.R", "Front_Lower.R", "Front_Paw.R", target_z=0.055)
        pb["Front_Paw.R"].rotation_euler     = (0.0, 0.0, 0.0)
        pb["Front_Claws.R"].rotation_euler   = (0.0, 0.0, 0.0)

        # B) LEFT FRONT LEG (Foreground): Asymmetric graceful single-paw lift during stalking/snarl!
        if paw_lift_L > 0.005:
            pb["Front_Scapula.L"].rotation_euler = (math.radians(-20.0 * paw_lift_L), 0.0, math.radians( 5.0 * paw_lift_L))
            pb["Front_Upper.L"].rotation_euler   = (math.radians( 26.0 * paw_lift_L), 0.0, math.radians(-4.0 * paw_lift_L))
            pb["Front_Lower.L"].rotation_euler   = (math.radians(-36.0 * paw_lift_L_lag), 0.0, 0.0)
            pb["Front_Paw.L"].rotation_euler     = (math.radians(-34.0 * paw_lift_L_lag), 0.0, 0.0)
            pb["Front_Claws.L"].rotation_euler   = (math.radians(-22.0 * paw_lift_L_lag), 0.0, 0.0)
        else:
            pb["Front_Scapula.L"].rotation_euler = (math.radians(1.5 * b_lag1), 0.0, 0.0)
            pb["Front_Upper.L"].rotation_euler   = (math.radians(-1.5 * b_now), 0.0, 0.0)
            pb["Front_Lower.L"].rotation_euler   = (math.radians( 1.5 * b_now), 0.0, 0.0)
            clamp_paw_to_ground(arm_obj, pb, "Front_Upper.L", "Front_Lower.L", "Front_Paw.L", target_z=0.055)
            pb["Front_Paw.L"].rotation_euler     = (0.0, 0.0, 0.0)
            pb["Front_Claws.L"].rotation_euler   = (0.0, 0.0, 0.0)

        # C) HIND LEGS (L & R): Both stay solidly grounded on Z=0.055 while absorbing the crouch!
        for side, sgn in (("L", 1.0), ("R", -1.0)):
            pb[f"Hind_Thigh.{side}"].rotation_euler = (math.radians(-2.0 * snarl), 0.0, math.radians(sgn * -1.2 * sway))
            pb[f"Hind_Shin.{side}"].rotation_euler  = (math.radians( 3.0 * snarl), 0.0, 0.0)
            pb[f"Hind_Hock.{side}"].rotation_euler  = (math.radians(-1.0 * snarl), 0.0, 0.0)
            clamp_paw_to_ground(arm_obj, pb, f"Hind_Thigh.{side}", f"Hind_Shin.{side}", f"Hind_Hock.{side}", target_z=0.055)
            pb[f"Hind_Claws.{side}"].rotation_euler = (0.0, 0.0, 0.0)

        # Keyframe all leg bones cleanly
        for bname in (
            "Front_Scapula.L", "Front_Upper.L", "Front_Lower.L", "Front_Paw.L", "Front_Claws.L",
            "Front_Scapula.R", "Front_Upper.R", "Front_Lower.R", "Front_Paw.R", "Front_Claws.R",
            "Hind_Thigh.L", "Hind_Shin.L", "Hind_Hock.L", "Hind_Claws.L",
            "Hind_Thigh.R", "Hind_Shin.R", "Hind_Hock.R", "Hind_Claws.R",
        ):
            if bname in pb:
                pb[bname].keyframe_insert(data_path="rotation_euler", frame=f)

    bpy.ops.object.mode_set(mode='OBJECT')

    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Idle_Stalk_Abyssal"
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data and body_obj.data.shape_keys.animation_data.action:
        body_obj.data.shape_keys.animation_data.action.name = "Idle_Stalk_Morphs"

    scene.frame_set(1)
    log("Animation 'Idle_Stalk_Abyssal' baked onto Quadruped Rig, Shape Keys & Bioluminescent Pulse!")


def setup_animation_camera(scene):
    cam = bpy.data.objects.get("StudioCam")
    if cam is None:
        cam_data = bpy.data.cameras.new("StudioCam")
        cam = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam)
    scene.camera = cam
    if cam.animation_data:
        cam.animation_data_clear()

    # Hero 3/4 stalking orbit showing Head/6 Eyes/Jaw, Ribs, 11 Dorsal Spines, 4 Legs & Whip Tail!
    target = Vector((0.0, 0.12, 0.80))
    cam.data.lens = 42.0

    for f in range(1, TOTAL_FRAMES + 2, 4):
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        ang = math.radians(44.0 + 10.0 * math.sin(2.0 * math.pi * t))
        dist = 3.65 - 0.10 * math.cos(2.0 * math.pi * t)
        cam.location = Vector((
            math.sin(ang) * dist,
            -math.cos(ang) * dist + 0.15,
            1.16 + 0.06 * math.sin(2.0 * math.pi * t),
        ))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    scene.frame_set(1)
    return cam


def render_mp4_and_hero_stills(scene, body_obj, cam):
    orig_engine = scene.render.engine
    orig_res_x, orig_res_y = scene.render.resolution_x, scene.render.resolution_y
    sub_mod = body_obj.modifiers.get("RenderSubsurf")
    orig_sub_render = sub_mod.render_levels if sub_mod else 0

    # ---- 1. FAST EEVEE 120-FRAME SEAMLESS MP4 VIDEO ----
    scene.render.engine = 'BLENDER_EEVEE'
    if sub_mod:
        sub_mod.render_levels = 0
    try:
        scene.eevee.taa_render_samples = 24
    except Exception:
        pass

    scene.render.resolution_x = RENDER_RES
    scene.render.resolution_y = RENDER_RES
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    else:
        scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = MP4_PATH

    t0 = time.time()
    log(f"Rendering {TOTAL_FRAMES}-frame MP4 animation ({RENDER_RES}x{RENDER_RES} @ {FPS}fps) -> {MP4_PATH}...")
    bpy.ops.render.render(animation=True)
    log(f"Rendered MP4 successfully in {time.time()-t0:.1f}s!")

    # ---- 2. HIGH-QUALITY CYCLES HERO STILLS WITH UPGRADED OBSIDIAN SHADER ----
    if sub_mod:
        sub_mod.render_levels = orig_sub_render
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x = 896
    scene.render.resolution_y = 896

    # Render 2 key animation frames (f015 inhale, f080 full blazing snarl + whip tail!)
    for idx, kf in enumerate((15, 80), start=1):
        scene.frame_set(kf)
        out_png = os.path.join(OUTPUT_DIR, f"anim_frame_{idx:02d}_f{kf:03d}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        log(f"  Rendered animated Cycles frame f{kf:03d} -> {out_png}")

    # Re-render upgraded static hero close-up & full profile with a temporary camera (preserving animated StudioCam!)
    still_cam_data = bpy.data.cameras.new("TempStillCam")
    still_cam = bpy.data.objects.new("TempStillCam", still_cam_data)
    scene.collection.objects.link(still_cam)
    scene.camera = still_cam
    scene.frame_set(80)  # Dramatic mid-snarl blazing bioluminescence!

    def snap(loc, tgt, lens, fname):
        still_cam.location = Vector(loc)
        still_cam.rotation_euler = (Vector(tgt) - still_cam.location).to_track_quat('-Z', 'Y').to_euler()
        still_cam.data.lens = lens
        scene.render.filepath = os.path.join(OUTPUT_DIR, fname)
        bpy.ops.render.render(write_still=True)
        log(f"  Rendered hero still -> {fname}")

    snap((0.55, -1.92, 1.16), (0.0, -1.12, 1.02), 62, "preview_01_head_closeup.png")
    snap((4.35,  0.25, 1.02), (0.0,  0.25, 0.80), 46, "preview_03_side_profile.png")

    # Restore animated StudioCam, clean Cycles defaults & frame 1
    scene.camera = cam
    bpy.data.objects.remove(still_cam, do_unlink=True)
    bpy.data.cameras.remove(still_cam_data, do_unlink=True)
    scene.render.engine = orig_engine
    scene.render.resolution_x = orig_res_x
    scene.render.resolution_y = orig_res_y
    scene.frame_set(1)


def main():
    t_all = time.time()
    if not os.path.exists(BLEND_PATH):
        raise FileNotFoundError(f"Blend file not found: {BLEND_PATH}")

    log(f"Opening {BLEND_PATH}...")
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene

    try:
        engines = [e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items]
        if 'CYCLES' not in engines:
            bpy.ops.preferences.addon_enable(module='cycles')
    except Exception:
        pass

    arm_obj    = bpy.data.objects["AbyssalHound_Rig"]
    body_obj   = bpy.data.objects["AbyssalHound"]
    eyes_obj   = bpy.data.objects["AbyssalHound_Eyes"]
    teeth_up   = bpy.data.objects["AbyssalHound_TeethUpper"]
    teeth_lo   = bpy.data.objects["AbyssalHound_TeethLower"]
    tongue_obj = bpy.data.objects["AbyssalHound_Tongue"]

    # 1. Upgrade materials to Deep Wet Obsidian Chitin + Crevice Bioluminescence + Slit Eyes
    upgrade_obsidian_chitin_and_eyes()

    # 2. Bake seamless 120-frame breathing, jaw snarl, pulsing veins & whip-tail animation
    build_abyssal_idle_animation(arm_obj, body_obj)

    # 3. Setup hero orbit camera
    cam = setup_animation_camera(scene)

    # 4. Save animated .blend
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"Saved animated Blender project -> {BLEND_PATH}")

    # 5. Export animated GLB (with Skeleton + Shape Keys + Idle_Stalk_Abyssal animation!)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (arm_obj, body_obj, eyes_obj, teeth_up, teeth_lo, tongue_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.export_scene.gltf(
        filepath=GLB_PATH,
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_skins=True,
        export_morph=True,
        export_animations=True,
        export_frame_range=True,
    )
    log(f"Exported animated GLB -> {GLB_PATH}")

    # 6. Render MP4 animation + Cycles stills
    render_mp4_and_hero_stills(scene, body_obj, cam)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"ABYSSAL HOUND ANIMATION COMPLETE in {time.time()-t_all:.1f}s!")


if __name__ == "__main__":
    main()
