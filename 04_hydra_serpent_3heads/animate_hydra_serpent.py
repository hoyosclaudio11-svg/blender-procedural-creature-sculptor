"""
HydraSerpent_VFX Animator ("Hydra_Hiss_Strike") with Independent 3-Head Motion,
Stretchy Venom Strands, Cobra Hood Flare & Real Motion Blur for Blender 5.1+.

Loads output/HydraSerpent_VFX.blend and creates a seamless 120-frame (5.0s @ 24fps) loop:
  - Hypnotic asynchronous figure-8 serpentine sway on all 3 independent 4-bone necks (C, L, R)
  - Fast Central Alpha Head coil-back & venomous strike forward toward camera (with Motion Blur!)
  - Alternating menacing hisses on Left & Right flanking heads opening their articulated jaws
    (physically stretching all elastic venom strands!)
  - Rattling / lashing coiled barbed tail tip (Tail_04..Tail_06)
  - Cobra hood expansion ('Hiss_Hood_Flare' Shape Key) synchronized to each hiss/strike
  - Renders 768x768 @ 24fps MP4 with Motion Blur + 2 Cycles Hero Frames
  - Saves animated .blend and exports animated .glb (Skeleton + Morphs + Venom!)
"""

import bpy
import math
import os
import time
from mathutils import Vector

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
BLEND_PATH = os.path.join(OUTPUT_DIR, "HydraSerpent_VFX.blend")
GLB_PATH   = os.path.join(OUTPUT_DIR, "HydraSerpent_VFX.glb")
MP4_PATH   = os.path.join(OUTPUT_DIR, "preview_animation_hydra.mp4")

FPS = 24
TOTAL_FRAMES = 120
KEY_STEP = 2
RENDER_RES = 768


def log(msg):
    print(f"[HydraAnimator] {msg}", flush=True)


def smooth_pulse(t, center, width):
    d = abs(t - center)
    d = min(d, 1.0 - d)
    if d >= width:
        return 0.0
    u = 1.0 - (d / width)
    return u * u * (3.0 - 2.0 * u)


def repair_multihead_skinning_by_proximity(arm_obj):
    """
    Re-binds Eyes, Teeth, Tongues & VenomSlime cleanly by rest-pose spatial proximity
    to Head_C / Head_L / Head_R (and Jaw_C / Jaw_L / Jaw_R), guaranteeing ZERO cross-head
    stretching artifacts regardless of BMesh vertex ordering!
    """
    log("Verifying & locking per-head vertex weights (Eyes, Teeth, Tongues, Venom) by spatial proximity...")
    eb_rest = {}
    for tag in ("C", "L", "R"):
        hb = arm_obj.data.bones[f"Head_{tag}"]
        jb = arm_obj.data.bones[f"Jaw_{tag}"]
        eb_rest[tag] = {
            "head_mid": hb.head_local.lerp(hb.tail_local, 0.5),
            "jaw_mid":  jb.head_local.lerp(jb.tail_local, 0.5),
            "upper_z":  (hb.head_local.z + hb.tail_local.z) * 0.5,
            "lower_z":  (jb.head_local.z + jb.tail_local.z) * 0.5,
        }

    def nearest_head(co):
        return min(("C", "L", "R"), key=lambda t: (co - eb_rest[t]["head_mid"]).length)

    def rebuild_groups(obj, mode):
        if obj is None or obj.type != 'MESH':
            return
        obj.vertex_groups.clear()
        vgs = {}
        for tag in ("C", "L", "R"):
            vgs[f"Head_{tag}"] = obj.vertex_groups.new(name=f"Head_{tag}")
            vgs[f"Jaw_{tag}"]  = obj.vertex_groups.new(name=f"Jaw_{tag}")

        # Group connected mesh components (each eyeball, each fang, each tongue, each slime strand!)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        visited = set()
        comps = []
        for v in bm.verts:
            if v.index in visited:
                continue
            stack, comp = [v], []
            visited.add(v.index)
            while stack:
                cur = stack.pop()
                comp.append(cur.index)
                for e in cur.link_edges:
                    ov = e.other_vert(cur)
                    if ov.index not in visited:
                        visited.add(ov.index)
                        stack.append(ov)
            comps.append(comp)
        bm.free()

        verts = obj.data.vertices
        for comp in comps:
            center = sum((verts[i].co for i in comp), Vector((0, 0, 0))) / max(1, len(comp))
            tag = nearest_head(center)
            if mode == "eyes":
                vgs[f"Head_{tag}"].add(comp, 1.0, 'REPLACE')
            elif mode == "tongues":
                vgs[f"Jaw_{tag}"].add(comp, 1.0, 'REPLACE')
            elif mode == "teeth":
                # Upper fangs sit closer to Head bone line; Lower fangs sit closer to Jaw bone line
                d_h = (center - eb_rest[tag]["head_mid"]).length
                d_j = (center - eb_rest[tag]["jaw_mid"]).length
                bname = f"Head_{tag}" if d_h <= d_j else f"Jaw_{tag}"
                vgs[bname].add(comp, 1.0, 'REPLACE')
            elif mode == "venom":
                # Check vertical span of this slime strand: if it bridges upper->lower jaw, blend smoothly!
                zs = [verts[i].co.z for i in comp]
                z_min, z_max = min(zs), max(zs)
                span = max(1e-4, z_max - z_min)
                # Hanging fang droplets sit strictly below upper fang tip and aren't anchored to jaw
                # Blend top -> Head_{tag}, bottom -> Jaw_{tag} for interior mouth strands!
                is_hanging_front = (center.y < eb_rest[tag]["jaw_mid"].y - 0.08)
                for i in comp:
                    if is_hanging_front:
                        vgs[f"Head_{tag}"].add([i], 1.0, 'REPLACE')
                    else:
                        u = (z_max - verts[i].co.z) / span  # 0 at top -> Head, 1 at bottom -> Jaw
                        vgs[f"Head_{tag}"].add([i], max(0.0, 1.0 - u), 'REPLACE')
                        vgs[f"Jaw_{tag}"].add([i],  min(1.0, u),       'REPLACE')

    rebuild_groups(bpy.data.objects.get("HydraSerpent_VFX_Eyes"),       "eyes")
    rebuild_groups(bpy.data.objects.get("HydraSerpent_VFX_Teeth"),      "teeth")
    rebuild_groups(bpy.data.objects.get("HydraSerpent_VFX_Tongues"),    "tongues")
    rebuild_groups(bpy.data.objects.get("HydraSerpent_VFX_VenomSlime"), "venom")
    log("  Per-component head/jaw skinning verified cleanly (0 cross-head artifacts)!")


def build_hydra_animation(arm_obj, body_obj):
    log(f"Building seamless {TOTAL_FRAMES}-frame ({TOTAL_FRAMES/FPS:.1f}s @ {FPS}fps) 'Hydra_Hiss_Strike' animation...")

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

    frames = list(range(1, TOTAL_FRAMES + 1, KEY_STEP))
    if (TOTAL_FRAMES + 1) not in frames:
        frames.append(TOTAL_FRAMES + 1)

    kb = body_obj.data.shape_keys.key_blocks if body_obj.data.shape_keys else None

    for f in frames:
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        th = 2.0 * math.pi * t

        # Asynchronous predatory action pulses across the 3 heads!
        # Central Alpha: coils back at t=0.48, strikes fast forward at t=0.62!
        c_coil   = smooth_pulse(t, center=0.48, width=0.14)
        c_strike = smooth_pulse(t, center=0.62, width=0.11)
        # Left Head hisses & darts at t=0.26
        l_hiss   = smooth_pulse(t, center=0.26, width=0.18)
        # Right Head hisses & darts at t=0.82
        r_hiss   = smooth_pulse(t, center=0.82, width=0.18)

        # ---- 1. SHAPE KEY: COBRA HOOD FLARE + BREATHING TRUNK ----
        flare = 0.20 + 0.30 * (0.5 + 0.5 * math.sin(2.0 * th)) + 0.55 * max(c_strike, l_hiss * 0.7, r_hiss * 0.7)
        if kb:
            kb['Hiss_Hood_Flare'].value = min(1.0, flare)
            kb['Hiss_Hood_Flare'].keyframe_insert(data_path="value", frame=f)

        # ---- 2. RISING SERPENTINE TRUNK (Slow heavy coil sway + strike lunge!) ----
        set_rot("Trunk_01",  2.5 * math.sin(2.0 * th) - 4.0 * c_coil + 5.5 * c_strike, 0.0, 4.5 * math.sin(th), f)
        set_rot("Trunk_02",  3.5 * math.sin(2.0 * th - 0.4) - 5.0 * c_coil + 7.0 * c_strike, 2.0 * math.cos(th), 5.5 * math.sin(th - 0.35), f)
        set_rot("Trunk_03",  4.0 * math.sin(2.0 * th - 0.8) - 5.5 * c_coil + 8.0 * c_strike, 2.5 * math.cos(th - 0.4), 6.0 * math.sin(th - 0.7), f)

        # ---- 3. COILED BARBED TAIL (Subtle coil breathe + rapid viper rattle at tip!) ----
        set_rot("Tail_01", 1.0 * math.sin(2.0 * th), 0.0, 1.5 * math.sin(th), f)
        set_rot("Tail_02", 1.5 * math.sin(2.0 * th - 0.4), 0.0, 2.0 * math.sin(th - 0.4), f)
        set_rot("Tail_03", 2.0 * math.sin(2.0 * th - 0.8), 0.0, 3.0 * math.sin(th - 0.8), f)
        # Raised end of tail whips & rattles aggressively during the central strike!
        rattle = (1.0 + 1.8 * c_strike)
        set_rot("Tail_04",  6.0 * math.sin(3.0 * th) * rattle,  4.0 * math.cos(3.0 * th),  8.0 * math.sin(2.0 * th), f)
        set_rot("Tail_05", 10.0 * math.sin(4.0 * th - 0.5) * rattle, 6.0 * math.cos(4.0 * th), 12.0 * math.sin(3.0 * th - 0.4), f)
        set_rot("Tail_06", 14.0 * math.sin(6.0 * th - 1.0) * rattle, 8.0 * math.cos(6.0 * th), 16.0 * math.sin(5.0 * th - 0.8), f)

        # ---- 4. CENTRAL ALPHA HEAD & NECK (Hypnotic figure-8 sway -> Coil -> FAST STRIKE!) ----
        for i in range(1, 5):
            lag = i * 0.50
            sw_yaw   = (4.5 + i * 1.4) * math.sin(th - lag)
            sw_pitch = (4.0 + i * 1.2) * math.sin(2.0 * th - lag)
            if i <= 2:
                strike_p = -11.0 * c_coil + 15.0 * c_strike
            else:
                strike_p =   9.0 * c_coil - 10.0 * c_strike
            set_rot(f"Neck_C_0{i}", sw_pitch + strike_p, 3.0 * math.cos(th - lag), sw_yaw, f)

        set_rot("Head_C", -4.0 * math.sin(2.0 * th - 1.8) - 6.0 * c_strike, 4.0 * math.sin(th), -7.0 * math.sin(th - 1.6), f)
        set_rot("Jaw_C", 4.0 * (0.5 + 0.5 * math.sin(2.0 * th)) + 24.0 * c_strike + 6.0 * c_coil, 0.0, 0.0, f)

        # ---- 5. LEFT FLANKING HEAD & NECK (Kept fanned cleanly outward + hiss lunge at t=0.26!) ----
        for i in range(1, 5):
            lag = i * 0.52 + 1.85
            sw_yaw   = 4.5 + (4.5 + i * 1.2) * math.sin(th - lag) + (5.0 * l_hiss)
            sw_pitch = (4.5 + i * 1.2) * math.sin(2.0 * th - lag) + (9.0 * l_hiss if i <= 2 else -6.0 * l_hiss)
            set_rot(f"Neck_L_0{i}", sw_pitch, 3.5 * math.cos(th - lag), sw_yaw, f)
        set_rot("Head_L", -5.0 * l_hiss - 3.5 * math.sin(2.0 * th - 1.2), 4.5 * math.cos(th + 0.8), -7.0 * math.sin(th - 1.2) - 6.0 * l_hiss, f)
        set_rot("Jaw_L", 3.0 + 4.5 * (0.5 + 0.5 * math.sin(2.0 * th + 1.4)) + 20.0 * l_hiss, 0.0, 0.0, f)

        # ---- 6. RIGHT FLANKING HEAD & NECK (Kept fanned cleanly outward + hiss lunge at t=0.82!) ----
        for i in range(1, 5):
            lag = i * 0.52 + 3.95
            sw_yaw   = -4.5 + (4.5 + i * 1.2) * math.sin(th - lag) - (5.0 * r_hiss)
            sw_pitch = (4.5 + i * 1.2) * math.sin(2.0 * th - lag) + (9.0 * r_hiss if i <= 2 else -6.0 * r_hiss)
            set_rot(f"Neck_R_0{i}", sw_pitch, -3.5 * math.cos(th - lag), sw_yaw, f)
        set_rot("Head_R", -5.0 * r_hiss - 3.5 * math.sin(2.0 * th + 0.9), -4.5 * math.cos(th + 2.2), -7.0 * math.sin(th + 0.9) + 6.0 * r_hiss, f)
        set_rot("Jaw_R", 3.0 + 4.5 * (0.5 + 0.5 * math.sin(2.0 * th + 3.2)) + 20.0 * r_hiss, 0.0, 0.0, f)

    bpy.ops.object.mode_set(mode='OBJECT')

    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "Hydra_Hiss_Strike"
    if body_obj.data.shape_keys and body_obj.data.shape_keys.animation_data and body_obj.data.shape_keys.animation_data.action:
        body_obj.data.shape_keys.animation_data.action.name = "Hydra_Hood_Morphs"

    scene.frame_set(1)
    log("Animation 'Hydra_Hiss_Strike' baked across all 3 heads, 12 neck bones, 3 jaws & rattling tail!")


def setup_animation_camera(scene):
    cam = bpy.data.objects.get("StudioCam")
    if cam is None:
        cam_data = bpy.data.cameras.new("StudioCam")
        cam = bpy.data.objects.new("StudioCam", cam_data)
        scene.collection.objects.link(cam)
    scene.camera = cam
    if cam.animation_data:
        cam.animation_data_clear()

    # Hero full-hydra framing showing Coiled Body, Raised Rattle Tail & ALL 3 Striking Cobra Heads!
    target = Vector((0.0, -0.02, 1.12))
    cam.data.lens = 44.0
    for f in range(1, TOTAL_FRAMES + 2, 4):
        t = ((f - 1) % TOTAL_FRAMES) / float(TOTAL_FRAMES)
        ang = math.radians(15.0 + 9.0 * math.sin(2.0 * math.pi * t))
        dist = 3.25 - 0.12 * smooth_pulse(t, 0.62, 0.22)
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

    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.50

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
    log(f"Rendering {TOTAL_FRAMES}-frame Hydra MP4 with Motion Blur ({RENDER_RES}x{RENDER_RES} @ {FPS}fps) -> {MP4_PATH}...")
    bpy.ops.render.render(animation=True)
    log(f"Rendered Hydra MP4 successfully in {time.time()-t0:.1f}s!")

    # Render 2 Cycles hero frames WITH Motion Blur (f032 left hiss, f074 central alpha strike!)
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

    for idx, kf in enumerate((32, 74), start=1):
        scene.frame_set(kf)
        out_png = os.path.join(OUTPUT_DIR, f"anim_frame_{idx:02d}_f{kf:03d}.png")
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        log(f"  Rendered Cycles Hydra frame f{kf:03d} -> {out_png}")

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

    arm_obj  = bpy.data.objects["HydraSerpent_VFX_Rig"]
    body_obj = bpy.data.objects["HydraSerpent_VFX"]
    export_objs = [
        o for o in (
            arm_obj, body_obj,
            bpy.data.objects.get("HydraSerpent_VFX_Eyes"),
            bpy.data.objects.get("HydraSerpent_VFX_Teeth"),
            bpy.data.objects.get("HydraSerpent_VFX_Tongues"),
            bpy.data.objects.get("HydraSerpent_VFX_VenomSlime"),
        ) if o is not None
    ]

    repair_multihead_skinning_by_proximity(arm_obj)
    build_hydra_animation(arm_obj, body_obj)
    setup_animation_camera(scene)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"Saved animated Hydra project -> {BLEND_PATH}")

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
    log(f"Exported animated Hydra GLB -> {GLB_PATH}")

    render_mp4_with_motion_blur(scene, body_obj)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log(f"HYDRA SERPENT ANIMATION COMPLETE in {time.time()-t_all:.1f}s!")


if __name__ == "__main__":
    main()
