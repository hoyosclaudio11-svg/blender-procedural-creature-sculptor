"""
Procedural Predator Idle Animation (Breathing + 4-Arm Motion + Split-Jaw Snarl)
for AlienMonster_4Arms in Blender 5.1+.

Loads output/AlienMonster_4Arms.blend, creates a seamless 120-frame (5.0s @ 24fps)
looping animation 'Idle_Breathing_Predator' with:
  - Asymmetric biological breathing (Breathing Shape Key + cascading Spine/Chest/Clavicle swell)
  - Heavy predatory upper-arm sway & strike-ready flexing (with realistic follow-through lag)
  - Creepy, restless mantis-like fine-motor movement on the 2 smaller ribcage arms
  - Stalking head scan + vertical split-jaw snarl (Mouth_Snarl Shape Key + Jaw_L/R)
  - Subtle grounded pelvic weight shift & knee compensation

Outputs:
  - Updates output/AlienMonster_4Arms.blend (press Spacebar in Blender to play immediately!)
  - Exports output/AlienMonster_4Arms.glb with embedded 'Idle_Breathing_Predator' animation
  - Renders output/preview_animation_idle.mp4 (24 fps seamless loop) + 4 keyframe stills
"""

import bpy
import math
import os
import time
from mathutils import Vector

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
BLEND_PATH = os.path.join(OUTPUT_DIR, "AlienMonster_4Arms.blend")
GLB_PATH   = os.path.join(OUTPUT_DIR, "AlienMonster_4Arms.glb")
MP4_PATH   = os.path.join(OUTPUT_DIR, "preview_animation_idle.mp4")

FPS = 24
TOTAL_FRAMES = 120          # 5.0 seconds seamless loop
KEY_STEP = 2                # Keyframe every 2 frames for silky smooth GLB + Blender playback
RENDER_RES = 768            # Crisp HD square studio video (fast in Blender 5.1 EEVEE!)
USE_EEVEE = True            # ~0.4s/frame in EEVEE -> 120 frames in ~50 seconds!


def log(msg):
    print(f"[AlienAnimator] {msg}", flush=True)


def bio_breath(phase):
    """
    Organic biological breathing curve in [0, 1]:
    sharper tense inhale, brief top hold, heavier relaxed exhale.
    """
    return 0.5 + 0.5 * math.sin(phase - 0.36 * math.cos(phase))


def smooth_pulse(t, center, width):
    """Periodic Gaussian-like pulse on circle t in [0, 1) for seamless looping snarl/threat."""
    d = abs(t - center)
    d = min(d, 1.0 - d)
    if d >= width:
        return 0.0
    u = 1.0 - (d / width)
    return u * u * (3.0 - 2.0 * u)


def build_idle_breathing_animation(arm_obj, body_obj, teeth_obj):
    log(f"Building seamless {TOTAL_FRAMES}-frame ({TOTAL_FRAMES/FPS:.1f}s @ {FPS}fps) 'Idle_Breathing_Predator' animation...")

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.fps = FPS
    scene.render.fps_base = 1.0

    # Clear previous animations cleanly
    for obj in (arm_obj, body_obj, teeth_obj):
        if obj.animation_data:
            obj.animation_data_clear()
        if obj.type == 'MESH' and obj.data.shape_keys and obj.data.shape_keys.animation_data:
            obj.data.shape_keys.animation_data_clear()

    # Set XYZ Euler rotation mode on all pose bones for predictable layered animation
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
            bone.rotation_euler = (
                math.radians(rx_deg),
                math.radians(ry_deg),
                math.radians(rz_deg),
            )
            bone.keyframe_insert(data_path="rotation_euler", frame=frame)

    def set_loc(name, lx, ly, lz, frame):
        if name in pb:
            bone = pb[name]
            bone.location = (lx, ly, lz)
            bone.keyframe_insert(data_path="location", frame=frame)

    # Sample frames 1..TOTAL_FRAMES+1 (frame TOTAL_FRAMES+1 == frame 1 for exact cyclic loop!)
    frames = list(range(1, TOTAL_FRAMES + 1, KEY_STEP))
    if (TOTAL_FRAMES + 1) not in frames:
        frames.append(TOTAL_FRAMES + 1)

    kb_body = body_obj.data.shape_keys.key_blocks if (body_obj.data.shape_keys) else None
    kb_teeth = teeth_obj.data.shape_keys.key_blocks if (teeth_obj.data.shape_keys) else None

    for f in frames:
        # Normalized loop phase t in [0, 1); frame TOTAL_FRAMES+1 wraps to 0.0 identically!
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        th = 2.0 * math.pi * t

        # 2 full deep predator breaths per 5s loop
        b_now   = bio_breath(2.0 * th)                # Core chest breath [0..1]
        b_lag1  = bio_breath(2.0 * th - 0.35)         # Cascading upper-spine/shoulder lag
        b_lag2  = bio_breath(2.0 * th - 0.72)         # Forearm/hand overlapping follow-through
        b_lag3  = bio_breath(2.0 * th - 1.05)         # Claw tip follow-through

        # Slow stalking weight sway (1 cycle per loop)
        sway = math.sin(th)
        sway_lag = math.sin(th - 0.45)

        # Menacing predatory snarl & threat flare peaking around t = 0.68 (frames ~68-100)
        snarl = smooth_pulse(t, center=0.68, width=0.22)

        # ---- 1. SHAPE KEYS: VISCERAL RIBCAGE BREATHING + SPLIT-JAW SNARL ----
        breath_val = 0.06 + 0.94 * b_now
        snarl_val = 0.10 + 0.18 * (1.0 - b_now) + 0.72 * snarl  # Slight pant + huge menacing snarl!
        if kb_body:
            kb_body['Breathing'].value = min(1.0, breath_val)
            kb_body['Breathing'].keyframe_insert(data_path="value", frame=f)
            kb_body['Mouth_Snarl'].value = min(1.0, snarl_val)
            kb_body['Mouth_Snarl'].keyframe_insert(data_path="value", frame=f)
        if kb_teeth:
            kb_teeth['Mouth_Snarl'].value = min(1.0, snarl_val)
            kb_teeth['Mouth_Snarl'].keyframe_insert(data_path="value", frame=f)

        # ---- 2. PELVIS, SPINE & CHEST (Heavy breathing cascade + predatory weight shift) ----
        # Slight crouch drop on heavy exhale, lift on inhale + subtle left/right weight transfer
        set_loc("Pelvis", 0.016 * sway, 0.008 * b_now, -0.014 * (1.0 - b_now), f)
        set_rot("Pelvis", -2.5 * (1.0 - b_now), 2.5 * sway, -2.0 * sway, f)

        set_rot("Spine_01",  5.0 + 4.5 * (1.0 - b_now),   1.8 * sway,      -2.0 * sway_lag, f)
        set_rot("Spine_02",  7.0 - 6.0 * b_now + 3.0 * snarl,  1.5 * sway_lag,  -3.5 * sway_lag, f)
        set_rot("Chest",     6.0 - 7.5 * b_lag1 + 4.0 * snarl, -2.0 * sway_lag,  4.0 * sway, f)

        # ---- 3. NECK, HEAD & SPLIT JAW (Stalking 6-eye scan + hissing snarl!) ----
        head_scan = math.sin(th + 0.35) + 0.25 * math.sin(2.0 * th - 0.5)
        set_rot("Neck", -6.0 + 4.5 * b_lag1 - 5.0 * snarl,  3.5 * head_scan,  -6.5 * head_scan, f)
        set_rot("Head", -4.0 + 3.5 * b_lag2 - 6.5 * snarl,  6.5 * math.sin(th - 0.4),  -11.0 * head_scan, f)

        # Vertical left/right mandibles quiver and flare outward during snarl
        jaw_flare = 2.5 + 3.5 * (1.0 - b_now) + 11.0 * snarl
        set_rot("Jaw_L", 0.0,  jaw_flare * 0.4,  jaw_flare, f)
        set_rot("Jaw_R", 0.0, -jaw_flare * 0.4, -jaw_flare, f)

        # ---- 4. UPPER GIANT ARMS (Wide menacing predator spread — ZERO thigh clipping!) ----
        # Clavicles heave dramatically outward/up with each breath!
        set_rot("Clavicle_Upper.L",  -2.0 - 5.0 * b_lag1 - 5.0 * snarl,  0.0,   3.0 + 4.5 * b_lag1 + 4.0 * snarl, f)
        set_rot("Clavicle_Upper.R",  -2.0 - 5.0 * b_lag1 - 5.0 * snarl,  0.0,  -3.0 - 4.5 * b_lag1 - 4.0 * snarl, f)

        # Asymmetric predator arm arcs (stay cleanly WIDE outside the thighs, lifting forward on snarl!)
        arm_L_wave = math.sin(th + 0.15)
        arm_R_wave = math.sin(th + 1.15)

        # Left Huge Arm (UpperArm +Z swings arm OUTWARD/UP; Forearm -X curls claws UP/FORWARD!)
        set_rot("UpperArm_Upper.L",
                  6.0 + 6.0 * b_lag1 + 12.0 * snarl + 4.0 * arm_L_wave,
                 -5.0 - 4.0 * b_lag1 - 6.0 * snarl,
                 10.0 + 7.0 * b_lag1 + 14.0 * snarl + 3.5 * sway, f)
        set_rot("Forearm_Upper.L",
                -10.0 - 8.0 * b_lag2 - 16.0 * snarl - 4.0 * math.sin(th - 0.35),
                  5.0 * b_lag2,
                 -6.0 - 6.0 * snarl, f)
        set_rot("Hand_Upper.L",
                 -6.0 - 7.0 * b_lag3 - 10.0 * snarl,
                 10.0 * math.sin(2.0 * th - 0.8),
                  5.0 + 6.0 * b_lag3, f)
        set_rot("Claws_Upper.L",
                -10.0 - 12.0 * b_lag3 - 18.0 * snarl,
                  0.0,
                  4.0 * math.sin(2.0 * th - 1.1), f)

        # Right Huge Arm (Mirrored outward -Z, forward +X, asymmetric biological lag!)
        set_rot("UpperArm_Upper.R",
                  5.0 + 6.0 * bio_breath(2.0 * th - 0.55) + 11.0 * snarl + 4.5 * arm_R_wave,
                  5.0 + 4.0 * b_lag1 + 6.0 * snarl,
                -10.0 - 7.0 * b_lag1 - 13.0 * snarl + 3.5 * sway, f)
        set_rot("Forearm_Upper.R",
                -12.0 - 8.0 * bio_breath(2.0 * th - 0.90) - 15.0 * snarl + 4.0 * math.sin(th + 0.55),
                 -5.0 * b_lag2,
                  6.0 + 6.0 * snarl, f)
        set_rot("Hand_Upper.R",
                 -7.0 - 7.0 * b_lag3 - 11.0 * snarl,
                -10.0 * math.sin(2.0 * th - 0.3),
                 -5.0 - 6.0 * b_lag3, f)
        set_rot("Claws_Upper.R",
                -12.0 - 12.0 * b_lag3 - 16.0 * snarl,
                  0.0,
                 -4.0 * math.sin(2.0 * th - 0.6), f)

        # ---- 5. LOWER SMALLER RIBCAGE ARMS (Restless, mantis-like grasping in front of ribs!) ----
        # Faster multi-harmonic motion with distinct L/R alternation — super creepy & alive!
        rib_L1 = math.sin(2.0 * th + 0.2) + 0.35 * math.sin(3.0 * th - 0.4)
        rib_R1 = math.sin(2.0 * th + 1.9) + 0.35 * math.sin(3.0 * th + 1.1)
        rib_L2 = math.sin(2.0 * th - 0.35) + 0.40 * math.sin(3.0 * th - 0.9)
        rib_R2 = math.sin(2.0 * th + 1.35) + 0.40 * math.sin(3.0 * th + 0.6)

        set_rot("RibShoulder_Lower.L", -3.0 + 5.5 * b_now, 0.0,  3.5 * b_now + 4.0 * snarl, f)
        set_rot("RibShoulder_Lower.R", -3.0 + 5.5 * b_now, 0.0, -3.5 * b_now - 4.0 * snarl, f)

        # Left Ribcage Arm
        set_rot("UpperArm_Lower.L",
                -14.0 + 12.0 * rib_L1 - 14.0 * snarl,
                  5.0 * math.sin(th + 0.4),
                 10.0 + 9.0 * rib_L1 + 8.0 * snarl, f)
        set_rot("Forearm_Lower.L",
                 16.0 + 15.0 * rib_L2 + 12.0 * snarl,
                  8.0 * rib_L1,
                -12.0 - 11.0 * rib_L2, f)
        set_rot("Hand_Lower.L",
                 12.0 * rib_L2 + 14.0 * snarl,
                 14.0 * math.sin(3.0 * th - 0.5),
                 10.0 * rib_L1, f)
        set_rot("Claws_Lower.L",
                 14.0 + 18.0 * rib_L2 + 16.0 * snarl,
                 0.0,
                 0.0, f)

        # Right Ribcage Arm (alternating insectoid rhythm!)
        set_rot("UpperArm_Lower.R",
                -12.0 + 12.0 * rib_R1 - 12.0 * snarl,
                 -5.0 * math.sin(th + 1.2),
                -10.0 - 9.0 * rib_R1 - 8.0 * snarl, f)
        set_rot("Forearm_Lower.R",
                 18.0 + 15.0 * rib_R2 + 14.0 * snarl,
                 -8.0 * rib_R1,
                 12.0 + 11.0 * rib_R2, f)
        set_rot("Hand_Lower.R",
                 12.0 * rib_R2 + 14.0 * snarl,
                -14.0 * math.sin(3.0 * th + 0.8),
                -10.0 * rib_R1, f)
        set_rot("Claws_Lower.R",
                 14.0 + 18.0 * rib_R2 + 16.0 * snarl,
                 0.0,
                 0.0, f)

        # ---- 6. LEGS (Subtle grounded knee-bend & weight-shift absorption!) ----
        knee_flex = 2.8 * (1.0 - b_now)
        set_rot("Thigh.L", -knee_flex - 1.5 * sway,  0.0, -1.5 * sway, f)
        set_rot("Shin.L",   knee_flex * 1.6,         0.0,  0.0, f)
        set_rot("Foot.L",  -knee_flex * 0.6,         0.0,  0.0, f)

        set_rot("Thigh.R", -knee_flex + 1.5 * sway,  0.0, -1.5 * sway, f)
        set_rot("Shin.R",   knee_flex * 1.6,         0.0,  0.0, f)
        set_rot("Foot.R",  -knee_flex * 0.6,         0.0,  0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')

    # Name the action cleanly for Blender NLA + Godot/Unity GLB import
    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Idle_Breathing_Predator"
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data and body_obj.data.shape_keys.animation_data.action:
        body_obj.data.shape_keys.animation_data.action.name = "Idle_Breathing_Morphs"

    scene.frame_set(1)
    log("Animation 'Idle_Breathing_Predator' baked onto 4-arm rig & Shape Keys!")


def setup_animation_camera(scene):
    cam = bpy.data.objects.get("StudioCam")
    if cam is None:
        cam_data = bpy.data.cameras.new("StudioCam")
        cam = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam)
    scene.camera = cam

    # Hero 3/4 full-body framing showing Face (6 eyes + split-jaw snarl), Exposed Ribcage,
    # 2 Giant Upper Arms, 2 Smaller Ribcage Arms, Sculpted Legs & Clawed Feet!
    if cam.animation_data:
        cam.animation_data_clear()

    target = Vector((0.0, -0.06, 1.04))
    cam.data.lens = 45.0

    # Gentle seamless 7-degree cinematic breathing parallax orbit around the monster!
    for f in range(1, TOTAL_FRAMES + 2, 4):
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        ang = math.radians(17.0 + 7.5 * math.sin(2.0 * math.pi * t))
        dist = 2.95 - 0.08 * math.cos(2.0 * math.pi * t)
        cam.location = Vector((
            math.sin(ang) * dist,
            -math.cos(ang) * dist,
            1.22 + 0.04 * math.sin(2.0 * math.pi * t),
        ))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    scene.frame_set(1)
    return cam


def render_mp4_and_stills(scene, body_obj):
    # Save Cycles settings to restore in the .blend file (so user gets Cycles quality by default!)
    orig_engine = scene.render.engine
    orig_res_x, orig_res_y = scene.render.resolution_x, scene.render.resolution_y
    sub_mod = body_obj.modifiers.get("RenderSubsurf")
    orig_sub_render = sub_mod.render_levels if sub_mod else 0

    if USE_EEVEE:
        scene.render.engine = 'BLENDER_EEVEE'
        if sub_mod:
            sub_mod.render_levels = 0  # Already 67.8k quads + 1.5K Normal Map -> 0.4s/frame!
        try:
            scene.eevee.taa_render_samples = 24
        except Exception:
            pass
    else:
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True

    scene.render.resolution_x = RENDER_RES
    scene.render.resolution_y = RENDER_RES
    scene.render.resolution_percentage = 100

    # Render MP4 directly via Blender 5.1 FFmpeg (media_type = 'VIDEO')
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

    # Restore Subsurf for crisp Cycles keyframe stills (frames 15, 45, 82, 108)
    if sub_mod:
        sub_mod.render_levels = orig_sub_render
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768

    for idx, kf in enumerate((15, 45, 82, 108), start=1):
        scene.frame_set(kf)
        out_png = os.path.join(OUTPUT_DIR, f"anim_frame_{idx:02d}_f{kf:03d}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        log(f"  Rendered keyframe still f{kf:03d} -> {out_png}")

    # Restore clean Cycles defaults & frame 1 before final save
    scene.render.engine = orig_engine
    scene.render.resolution_x = orig_res_x
    scene.render.resolution_y = orig_res_y
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.frame_set(1)


def main():
    t_all = time.time()
    if not os.path.exists(BLEND_PATH):
        raise FileNotFoundError(f"Blend file not found: {BLEND_PATH}")

    log(f"Opening {BLEND_PATH}...")
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene

    arm_obj   = bpy.data.objects["AlienMonster_4Arms_Rig"]
    body_obj  = bpy.data.objects["AlienMonster_4Arms"]
    eyes_obj  = bpy.data.objects["AlienMonster_4Arms_Eyes"]
    teeth_obj = bpy.data.objects["AlienMonster_4Arms_Teeth"]

    # Ensure cycles addon loaded
    try:
        engines = [e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items]
        if 'CYCLES' not in engines:
            bpy.ops.preferences.addon_enable(module='cycles')
    except Exception:
        pass

    # 1. Create seamless 120-frame breathing + 4-arm predator idle animation
    build_idle_breathing_animation(arm_obj, body_obj, teeth_obj)

    # 2. Setup animated hero camera
    setup_animation_camera(scene)

    # 3. Save animated .blend BEFORE rendering (so it's preserved even if anything interrupts)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"Saved animated Blender project -> {BLEND_PATH}")

    # 4. Export GLB with embedded animation + morph targets (Shape Keys) for Godot/Unity!
    bpy.ops.object.select_all(action='DESELECT')
    for o in (arm_obj, body_obj, eyes_obj, teeth_obj):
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

    # 5. Render MP4 preview video + 4 Cycles keyframe stills
    render_mp4_and_stills(scene, body_obj)

    # Final save with clean frame 1 & Cycles camera ready
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"ANIMATION PIPELINE COMPLETE in {time.time()-t_all:.1f}s!")


if __name__ == "__main__":
    main()
