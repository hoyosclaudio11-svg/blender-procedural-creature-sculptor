"""
CrestedStalker_VFX Animator ("Roar_Strike_VFX") with Stretchy Slime & Real Motion Blur
for Blender 5.1+.

Loads output/CrestedStalker_VFX.blend and creates a seamless 120-frame (5.0s @ 24fps)
cinematic VFX loop:
  - Deep heavy breathing + threatening wide triangular crest head scan
  - Ferocious Roar (Jaw opens wide, STRETCHING the 14 elastic mouth saliva strands in real time!)
  - Fast asymmetric predator slash on Upper Left Arm (showcasing REAL Motion Blur!)
  - Aggressive raised-claw grappling motions on the 2 shorter chest/rib arms
  - Renders 768x768 @ 24fps MP4 with Motion Blur enabled + 2 Cycles Hero Frames
  - Saves animated .blend and exports animated .glb (with Morphs + Slime + Rig!)
"""

import bpy
import math
import os
import time
from mathutils import Vector

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
BLEND_PATH = os.path.join(OUTPUT_DIR, "CrestedStalker_VFX.blend")
GLB_PATH   = os.path.join(OUTPUT_DIR, "CrestedStalker_VFX.glb")
MP4_PATH   = os.path.join(OUTPUT_DIR, "preview_animation_stalker_vfx.mp4")

FPS = 24
TOTAL_FRAMES = 120
KEY_STEP = 2
RENDER_RES = 768


def log(msg):
    print(f"[StalkerAnimator] {msg}", flush=True)


def bio_breath(phase):
    return 0.5 + 0.5 * math.sin(phase - 0.36 * math.cos(phase))


def smooth_pulse(t, center, width):
    d = abs(t - center)
    d = min(d, 1.0 - d)
    if d >= width:
        return 0.0
    u = 1.0 - (d / width)
    return u * u * (3.0 - 2.0 * u)


def build_roar_strike_animation(arm_obj, body_obj):
    log(f"Building seamless {TOTAL_FRAMES}-frame ({TOTAL_FRAMES/FPS:.1f}s @ {FPS}fps) 'Roar_Strike_VFX' animation...")

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.fps = FPS
    scene.render.fps_base = 1.0

    for obj in (arm_obj, body_obj):
        if obj.animation_data:
            obj.animation_data_clear()
        if obj.type == 'MESH' and obj.data.shape_keys and obj.data.shape_keys.animation_data:
            obj.data.shape_keys.animation_data_clear()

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

    for f in frames:
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        th = 2.0 * math.pi * t

        b_now  = bio_breath(2.0 * th)
        b_lag1 = bio_breath(2.0 * th - 0.35)
        b_lag2 = bio_breath(2.0 * th - 0.70)
        b_lag3 = bio_breath(2.0 * th - 1.00)
        sway   = math.sin(th)
        roar   = smooth_pulse(t, center=0.62, width=0.22)
        # Fast predatory claw swipe right during the roar peak (creates cinematic Motion Blur!)
        swipe_wind = smooth_pulse(t, center=0.50, width=0.14)
        swipe_hit  = smooth_pulse(t, center=0.65, width=0.12)

        # 1. Shape Keys: Breathing + Roar_Flare
        if kb:
            kb['Breathing'].value = min(1.0, 0.08 + 0.92 * b_now)
            kb['Breathing'].keyframe_insert(data_path="value", frame=f)
            kb['Roar_Flare'].value = min(1.0, 0.10 + 0.18 * (1.0 - b_now) + 0.72 * roar)
            kb['Roar_Flare'].keyframe_insert(data_path="value", frame=f)

        # 2. Spine & Pelvis (heavy menacing coil during windup -> explosive roar thrust!)
        set_loc("Pelvis", 0.018 * sway, -0.025 * roar, -0.016 * (1.0 - b_now) - 0.020 * swipe_wind, f)
        set_rot("Pelvis", -2.5 * (1.0 - b_now), 2.5 * sway, -3.0 * sway + 6.0 * swipe_wind - 8.0 * swipe_hit, f)

        set_rot("Spine_01",  5.0 + 4.0 * (1.0 - b_now) + 5.0 * roar,   1.8 * sway,  6.0 * swipe_wind - 9.0 * swipe_hit, f)
        set_rot("Spine_02",  7.0 - 5.5 * b_now + 6.0 * roar,           1.5 * sway,  8.0 * swipe_wind - 12.0 * swipe_hit, f)
        set_rot("Chest",     5.0 - 6.5 * b_lag1 - 7.0 * roar,         -2.0 * sway,  10.0 * swipe_wind - 14.0 * swipe_hit, f)

        # 3. Neck, Towering Hooded Head & Wide Articulated Jaw (STRETCHING THE 14 SLIME STRANDS!)
        scan = math.sin(th + 0.25) + 0.20 * math.sin(2.0 * th - 0.5)
        set_rot("Neck", -6.0 + 4.0 * b_lag1 - 8.0 * roar,  4.0 * scan, -7.5 * scan, f)
        set_rot("Head", -4.0 + 3.0 * b_lag2 - 12.0 * roar, 6.0 * math.sin(th - 0.3), -10.0 * scan, f)

        # Jaw opens wide downward (+X) during roar so saliva strands stretch dramatically!
        jaw_open = 2.0 + 5.0 * (1.0 - b_now) + 28.0 * roar
        set_rot("Jaw", jaw_open, 0.0, 0.0, f)

        # 4. Upper Giant Arms (Wide predatory spread — Left arm performs fast Motion-Blur strike!)
        set_rot("Clavicle_Upper.L", -2.0 - 5.0 * b_lag1 - 7.0 * roar, 0.0,  4.0 + 5.0 * b_lag1 + 8.0 * swipe_wind, f)
        set_rot("Clavicle_Upper.R", -2.0 - 5.0 * b_lag1 - 6.0 * roar, 0.0, -4.0 - 5.0 * b_lag1 - 5.0 * roar, f)

        # Left Huge Arm (windup high-outward -> fast downward-forward swipe!)
        set_rot("UpperArm_Upper.L",
                  8.0 + 6.0 * b_lag1 - 22.0 * swipe_wind + 28.0 * swipe_hit,
                 -5.0 - 5.0 * b_lag1 - 12.0 * swipe_wind,
                 12.0 + 7.0 * b_lag1 + 26.0 * swipe_wind + 10.0 * swipe_hit, f)
        set_rot("Forearm_Upper.L",
                -10.0 - 8.0 * b_lag2 - 22.0 * swipe_wind - 12.0 * swipe_hit,
                  5.0 * b_lag2,
                 -6.0 - 10.0 * swipe_hit, f)
        set_rot("Hand_Upper.L",   -6.0 - 8.0 * b_lag3 - 14.0 * swipe_hit, 10.0 * math.sin(2.0 * th), 5.0, f)
        set_rot("Claws_Upper.L", -10.0 - 12.0 * b_lag3 - 20.0 * swipe_hit, 0.0, 0.0, f)

        # Right Huge Arm (wide threatening counter-balance spread!)
        set_rot("UpperArm_Upper.R",
                  6.0 + 6.0 * bio_breath(2.0 * th - 0.55) + 12.0 * roar,
                  5.0 + 4.0 * b_lag1 + 6.0 * roar,
                -11.0 - 7.0 * b_lag1 - 15.0 * roar + 3.5 * sway, f)
        set_rot("Forearm_Upper.R",
                -12.0 - 8.0 * b_lag2 - 16.0 * roar,
                 -5.0 * b_lag2,
                  6.0 + 6.0 * roar, f)
        set_rot("Hand_Upper.R",   -7.0 - 7.0 * b_lag3 - 12.0 * roar, -10.0 * math.sin(2.0 * th - 0.3), -5.0, f)
        set_rot("Claws_Upper.R", -12.0 - 12.0 * b_lag3 - 18.0 * roar, 0.0, 0.0, f)

        # 5. Lower Shorter Chest/Rib Arms (Menacing raised fists/claws just like the FxForge thumbnail!)
        rib_L = math.sin(2.0 * th + 0.2) + 0.30 * math.sin(3.0 * th - 0.4)
        rib_R = math.sin(2.0 * th + 1.8) + 0.30 * math.sin(3.0 * th + 1.0)

        set_rot("RibShoulder_Lower.L", -3.0 + 5.0 * b_now, 0.0,  3.5 * b_now + 5.0 * roar, f)
        set_rot("RibShoulder_Lower.R", -3.0 + 5.0 * b_now, 0.0, -3.5 * b_now - 5.0 * roar, f)

        set_rot("UpperArm_Lower.L", -14.0 + 11.0 * rib_L - 16.0 * roar,  5.0 * sway,  10.0 + 8.0 * rib_L + 10.0 * roar, f)
        set_rot("Forearm_Lower.L",   14.0 + 14.0 * rib_L + 14.0 * roar,  8.0 * rib_L, -10.0 - 10.0 * rib_L, f)
        set_rot("Hand_Lower.L",      12.0 * rib_L + 16.0 * roar, 14.0 * math.sin(3.0 * th), 8.0 * rib_L, f)
        set_rot("Claws_Lower.L",     16.0 + 16.0 * rib_L + 20.0 * roar, 0.0, 0.0, f)

        set_rot("UpperArm_Lower.R", -12.0 + 11.0 * rib_R - 14.0 * roar, -5.0 * sway, -10.0 - 8.0 * rib_R - 10.0 * roar, f)
        set_rot("Forearm_Lower.R",   16.0 + 14.0 * rib_R + 16.0 * roar, -8.0 * rib_R,  10.0 + 10.0 * rib_R, f)
        set_rot("Hand_Lower.R",      12.0 * rib_R + 16.0 * roar, -14.0 * math.sin(3.0 * th + 0.7), -8.0 * rib_R, f)
        set_rot("Claws_Lower.R",     16.0 + 16.0 * rib_R + 20.0 * roar, 0.0, 0.0, f)

        # 6. Grounded Legs absorbing weight shift & roar stance
        kflex = 2.8 * (1.0 - b_now) + 4.0 * swipe_wind
        set_rot("Thigh.L", -kflex - 1.5 * sway, 0.0, -1.5 * sway, f)
        set_rot("Shin.L",   kflex * 1.6,        0.0,  0.0, f)
        set_rot("Foot.L",  -kflex * 0.6,        0.0,  0.0, f)

        set_rot("Thigh.R", -kflex + 1.5 * sway, 0.0, -1.5 * sway, f)
        set_rot("Shin.R",   kflex * 1.6,        0.0,  0.0, f)
        set_rot("Foot.R",  -kflex * 0.6,        0.0,  0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')

    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Roar_Strike_VFX"
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data and body_obj.data.shape_keys.animation_data.action:
        body_obj.data.shape_keys.animation_data.action.name = "Roar_Strike_Morphs"

    scene.frame_set(1)
    log("Animation 'Roar_Strike_VFX' baked with stretchy mouth slime & fast predator claw strike!")


def setup_animation_camera(scene):
    cam = bpy.data.objects.get("StudioCam")
    if cam is None:
        cam_data = bpy.data.cameras.new("StudioCam")
        cam = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam)
    scene.camera = cam
    if cam.animation_data:
        cam.animation_data_clear()

    # Hero upper-3/4 cinematic VFX framing (captures towering crest, roaring slime mouth, all 4 arms & legs!)
    target = Vector((0.0, -0.06, 1.24))
    cam.data.lens = 45.0
    for f in range(1, TOTAL_FRAMES + 2, 4):
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        ang = math.radians(14.0 + 8.0 * math.sin(2.0 * math.pi * t))
        dist = 3.05 - 0.14 * smooth_pulse(t, 0.62, 0.25)  # Subtle cinematic push-in on roar!
        cam.location = Vector((
            math.sin(ang) * dist,
            -math.cos(ang) * dist,
            1.42 + 0.05 * math.sin(2.0 * math.pi * t),
        ))
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    scene.frame_set(1)
    return cam


def render_mp4_with_motion_blur(scene, body_obj):
    orig_engine = scene.render.engine
    orig_res_x, orig_res_y = scene.render.resolution_x, scene.render.resolution_y
    sub_mod = body_obj.modifiers.get("RenderSubsurf")
    orig_sub_render = sub_mod.render_levels if sub_mod else 0

    # Enable REAL CINEMATIC MOTION BLUR (key VFX technique from FxForge video!)
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.55

    # Fast EEVEE 120-frame seamless MP4 with Motion Blur!
    scene.render.engine = 'BLENDER_EEVEE'
    if sub_mod:
        sub_mod.render_levels = 0
    try:
        scene.eevee.taa_render_samples = 24
        scene.eevee.use_motion_blur = True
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
    log(f"Rendering {TOTAL_FRAMES}-frame VFX MP4 with Motion Blur ({RENDER_RES}x{RENDER_RES} @ {FPS}fps) -> {MP4_PATH}...")
    bpy.ops.render.render(animation=True)
    log(f"Rendered VFX MP4 successfully in {time.time()-t0:.1f}s!")

    # Render 2 dramatic Cycles stills WITH Motion Blur (f075 mid-roar swipe!)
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

    for idx, kf in enumerate((20, 75), start=1):
        scene.frame_set(kf)
        out_png = os.path.join(OUTPUT_DIR, f"anim_frame_{idx:02d}_f{kf:03d}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        log(f"  Rendered Cycles Motion-Blur frame f{kf:03d} -> {out_png}")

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

    arm_obj    = bpy.data.objects["CrestedStalker_VFX_Rig"]
    body_obj   = bpy.data.objects["CrestedStalker_VFX"]
    export_objs = [
        o for o in (
            arm_obj, body_obj,
            bpy.data.objects.get("CrestedStalker_VFX_Eyes"),
            bpy.data.objects.get("CrestedStalker_VFX_TeethUpper"),
            bpy.data.objects.get("CrestedStalker_VFX_TeethLower"),
            bpy.data.objects.get("CrestedStalker_VFX_Tongue"),
            bpy.data.objects.get("CrestedStalker_VFX_MouthSlime"),
            bpy.data.objects.get("CrestedStalker_VFX_BodySlime"),
        ) if o is not None
    ]

    build_roar_strike_animation(arm_obj, body_obj)
    setup_animation_camera(scene)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"Saved animated Blender project -> {BLEND_PATH}")

    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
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
    log(f"Exported animated GLB (with Slime & Rig!) -> {GLB_PATH}")

    render_mp4_with_motion_blur(scene, body_obj)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"CRESTED STALKER VFX ANIMATION COMPLETE in {time.time()-t_all:.1f}s!")


if __name__ == "__main__":
    main()
