"""
Shared Procedural VFX Sculptor, Baker, Rigger & Animator Core for Blender 5.1+
Powers the 5 Action-RPG Mini-Bosses pack (05..09).
"""

import bpy
import bmesh
import math
import os
import time
import numpy as np
from mathutils import Vector, Matrix, Euler


def log(tag, msg):
    print(f"[{tag}] {msg}", flush=True)


def reset_scene(exposure=0.25):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0

    try:
        engines = [e.identifier for e in scene.render.bl_rna.properties['engine'].enum_items]
        if 'CYCLES' not in engines:
            bpy.ops.preferences.addon_enable(module='cycles')
    except Exception:
        pass

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_indirect = 9.0

    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.exposure = exposure
    return scene


def ensure_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def select_only(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def set_smooth(obj):
    if obj.type == 'MESH' and obj.data.polygons:
        obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
        obj.data.update()


def mirror_vec(v):
    return Vector((-v.x, v.y, v.z))


def get_bsdf(mat):
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None:
        out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return nt, bsdf, out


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


# ==============================================================================
# BMESH ANATOMICAL SCULPTOR (Lofts, Ellipsoids, Blades, Membranes)
# ==============================================================================
class BMeshSculptor:
    def __init__(self):
        self.bm = bmesh.new()

    def _add_ellipsoid_single(self, pos, scale_xyz, rot_euler=(0, 0, 0), u_seg=16, v_seg=10):
        mat = (
            Matrix.Translation(pos)
            @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal((scale_xyz[0], scale_xyz[1], scale_xyz[2], 1.0))
        )
        bmesh.ops.create_uvsphere(self.bm, u_segments=u_seg, v_segments=v_seg, radius=1.0, matrix=mat)

    def add_ellipsoid(self, pos, scale_xyz, rot_euler=(0, 0, 0), sym=False, u_seg=16, v_seg=10):
        self._add_ellipsoid_single(pos, scale_xyz, rot_euler, u_seg, v_seg)
        if sym and abs(pos.x) > 1e-4:
            self._add_ellipsoid_single(
                mirror_vec(pos), scale_xyz,
                (rot_euler[0], -rot_euler[1], -rot_euler[2]),
                u_seg, v_seg
            )

    def add_rock_block(self, pos, scale_xyz, rot_euler=(0, 0, 0), sym=False, subdivs=2, jitter=0.14, seed=1):
        """Creates faceted craggy volcanic rock / crystal slab block (great for Golems & Armor!)."""
        rng = np.random.default_rng(seed)
        entries = [(pos, rot_euler)]
        if sym and abs(pos.x) > 1e-4:
            entries.append((mirror_vec(pos), (rot_euler[0], -rot_euler[1], -rot_euler[2])))
        for p, r in entries:
            bm_tmp = bmesh.new()
            bmesh.ops.create_icosphere(bm_tmp, subdivisions=subdivs, radius=1.0)
            for v in bm_tmp.verts:
                # Faceted angular distortion
                n = v.co.normalized()
                fac = 1.0 + float(rng.uniform(-jitter, jitter))
                v.co = Vector((n.x * scale_xyz[0] * fac, n.y * scale_xyz[1] * fac, n.z * scale_xyz[2] * fac))
            mat = Matrix.Translation(p) @ Euler(r, 'XYZ').to_matrix().to_4x4()
            bmesh.ops.transform(bm_tmp, matrix=mat, verts=bm_tmp.verts)
            tmp_m = bpy.data.meshes.new("_tmp_rock")
            bm_tmp.to_mesh(tmp_m); bm_tmp.free()
            self.bm.from_mesh(tmp_m)
            bpy.data.meshes.remove(tmp_m)

    def _add_loft_single(self, points, radii_xy, segs=16, subdiv=2, cap_ends=True, up_hint=Vector((0, 1, 0))):
        n = len(points)
        if n < 2:
            return
        r_pairs = [(float(r[0]), float(r[1])) if isinstance(r, (tuple, list)) else (float(r), float(r)) for r in radii_xy]

        dense_pts, dense_rad = [], []
        for i in range(n - 1):
            p0 = points[max(0, i - 1)]
            p1, p2 = points[i], points[i + 1]
            p3 = points[min(n - 1, i + 2)]
            r1, r2 = r_pairs[i], r_pairs[i + 1]
            steps = subdiv if i < n - 2 else subdiv + 1
            for k in range(steps):
                t = k / float(subdiv)
                t2, t3 = t * t, t * t * t
                p = 0.5 * (
                    (2.0 * p1) +
                    (-p0 + p2) * t +
                    (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                    (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                dense_pts.append(p)
                dense_rad.append((max(0.004, r1[0]*(1-t)+r2[0]*t), max(0.004, r1[1]*(1-t)+r2[1]*t)))

        m = len(dense_pts)
        tangents = []
        for i in range(m):
            tv = (dense_pts[1]-dense_pts[0]) if i == 0 else ((dense_pts[-1]-dense_pts[-2]) if i == m-1 else (dense_pts[i+1]-dense_pts[i-1]))
            tangents.append(tv.normalized() if tv.length > 1e-6 else Vector((0, 0, 1)))

        ref = up_hint if abs(tangents[0].dot(up_hint)) < 0.85 else Vector((1, 0, 0))
        norm = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
        binorm = tangents[0].cross(norm).normalized()

        rings = []
        for i in range(m):
            t_cur = tangents[i]
            if i > 0:
                rot_q = tangents[i - 1].rotation_difference(t_cur)
                norm = (rot_q @ norm).normalized()
                binorm = t_cur.cross(norm).normalized()
            rx, ry = dense_rad[i]
            ring = [self.bm.verts.new(dense_pts[i] + norm*(math.cos(j*2*math.pi/segs)*rx) + binorm*(math.sin(j*2*math.pi/segs)*ry)) for j in range(segs)]
            rings.append(ring)

        for i in range(m - 1):
            rA, rB = rings[i], rings[i + 1]
            for j in range(segs):
                jn = (j + 1) % segs
                self.bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))

        if cap_ends:
            c0 = self.bm.verts.new(dense_pts[0] - tangents[0] * (min(dense_rad[0]) * 0.65))
            c1 = self.bm.verts.new(dense_pts[-1] + tangents[-1] * (min(dense_rad[-1]) * 0.65))
            for j in range(segs):
                jn = (j + 1) % segs
                self.bm.faces.new((rings[0][jn], rings[0][j], c0))
                self.bm.faces.new((rings[-1][j], rings[-1][jn], c1))

    def add_loft(self, points, radii_xy, segs=16, subdiv=2, sym=False, cap_ends=True, up_hint=Vector((0, 1, 0))):
        self._add_loft_single(points, radii_xy, segs, subdiv, cap_ends, up_hint)
        if sym:
            self._add_loft_single([mirror_vec(p) for p in points], radii_xy, segs, subdiv, cap_ends, up_hint)

    def add_thick_membrane(self, strip_a, strip_b, thickness=0.014, sym=False):
        """Creates a solid thickened wing/fin membrane between two matching point strips!"""
        entries = [(strip_a, strip_b)]
        if sym:
            entries.append(([mirror_vec(p) for p in strip_a], [mirror_vec(p) for p in strip_b]))
        for sa, sb in entries:
            n = min(len(sa), len(sb))
            if n < 2:
                continue
            # Build 4 intermediate rows between sa and sb with slight parabolic sail curve
            rows_top, rows_bot = [], []
            r_steps = 5
            for r in range(r_steps):
                u = r / float(r_steps - 1)
                rt, rb = [], []
                for i in range(n):
                    p = sa[i].lerp(sb[i], u)
                    # Estimate normal perpendicular to span & chord
                    t_span = (sa[min(n-1,i+1)] - sa[max(0,i-1)]).normalized()
                    t_ch = (sb[i] - sa[i]).normalized()
                    nrm = t_span.cross(t_ch)
                    if nrm.length < 1e-5:
                        nrm = Vector((0, 1, 0))
                    else:
                        nrm.normalize()
                    # Gentle sail camber
                    p = p + nrm * (0.015 * math.sin(u * math.pi))
                    ht = thickness * (0.65 + 0.35 * (1.0 - math.sin(u * math.pi)))
                    rt.append(self.bm.verts.new(p + nrm * ht))
                    rb.append(self.bm.verts.new(p - nrm * ht))
                rows_top.append(rt)
                rows_bot.append(rb)
            for r in range(r_steps - 1):
                for i in range(n - 1):
                    self.bm.faces.new((rows_top[r][i], rows_top[r][i+1], rows_top[r+1][i+1], rows_top[r+1][i]))
                    self.bm.faces.new((rows_bot[r][i+1], rows_bot[r][i], rows_bot[r+1][i], rows_bot[r+1][i+1]))
            # Stitch perimeter edges cleanly so membrane is 100% solid watertight for Voxel Remesh!
            for i in range(n - 1):
                self.bm.faces.new((rows_top[0][i+1], rows_top[0][i], rows_bot[0][i], rows_bot[0][i+1]))
                self.bm.faces.new((rows_top[-1][i], rows_top[-1][i+1], rows_bot[-1][i+1], rows_bot[-1][i]))
            for r in range(r_steps - 1):
                self.bm.faces.new((rows_top[r][0], rows_top[r+1][0], rows_bot[r+1][0], rows_bot[r][0]))
                self.bm.faces.new((rows_top[r+1][-1], rows_top[r][-1], rows_bot[r][-1], rows_bot[r+1][-1]))

    def to_highpoly(self, name, col, voxel_size=0.0062, smooth_iters=4, smooth_factor=0.45):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(name + "_RawMesh")
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        link_to_collection(obj, col)
        select_only(obj)

        vr = obj.modifiers.new("VoxelRemesh", 'REMESH')
        vr.mode = 'VOXEL'
        vr.voxel_size = voxel_size
        vr.use_smooth_shade = True
        bpy.ops.object.modifier_apply(modifier=vr.name)

        if smooth_iters > 0:
            sm = obj.modifiers.new("OrganicMelt", 'SMOOTH')
            sm.factor = smooth_factor
            sm.iterations = smooth_iters
            bpy.ops.object.modifier_apply(modifier=sm.name)

        set_smooth(obj)
        return obj


# ==============================================================================
# VECTORIZED NUMPY HIGH-POLY SCULPTING PRIMITIVES
# ==============================================================================
def _hash3(ix, iy, iz):
    n = ix * 15731 + iy * 789221 + iz * 1376312589
    n = (n << 13) ^ n
    return 1.0 - ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7FFFFFFF) / 1073741824.0


def value_noise_3d(x, y, z):
    ix, iy, iz = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    ux, uy, uz = fx*fx*(3-2*fx), fy*fy*(3-2*fy), fz*fz*(3-2*fz)
    c000, c100 = _hash3(ix,iy,iz), _hash3(ix+1,iy,iz)
    c010, c110 = _hash3(ix,iy+1,iz), _hash3(ix+1,iy+1,iz)
    c001, c101 = _hash3(ix,iy,iz+1), _hash3(ix+1,iy,iz+1)
    c011, c111 = _hash3(ix,iy+1,iz+1), _hash3(ix+1,iy+1,iz+1)
    c00, c10 = c000*(1-ux)+c100*ux, c010*(1-ux)+c110*ux
    c01, c11 = c001*(1-ux)+c101*ux, c011*(1-ux)+c111*ux
    return (c00*(1-uy)+c10*uy)*(1-uz) + (c01*(1-uy)+c11*uy)*uz


def voronoi_crackle_3d(coords, scale=24.0, jitter=0.38, width=0.24):
    p = coords * scale
    cell = np.floor(p).astype(np.int64)
    frac = p - cell
    d1 = np.full(len(coords), 1e9, dtype=np.float32)
    d2 = np.full(len(coords), 1e9, dtype=np.float32)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                cx, cy, cz = cell[:,0]+ox, cell[:,1]+oy, cell[:,2]+oz
                jx = 0.5 + jitter * _hash3(cx, cy, cz)
                jy = 0.5 + jitter * _hash3(cx+31, cy+17, cz+7)
                jz = 0.5 + jitter * _hash3(cx+13, cy+59, cz+29)
                dx, dy, dz = (ox+jx)-frac[:,0], (oy+jy)-frac[:,1], (oz+jz)-frac[:,2]
                dist = np.sqrt(dx*dx + dy*dy + dz*dz).astype(np.float32)
                m1 = dist < d1
                d2 = np.where(m1, d1, np.minimum(d2, dist))
                d1 = np.where(m1, dist, d1)
    edge = np.clip((d2 - d1) / width, 0.0, 1.0)
    return edge * edge * (3.0 - 2.0 * edge)


def sculpt_highpoly_numpy(hp_obj, style="chitin", crease_str=0.0058, detail_str=0.0040, sym=True, protect_fn=None):
    """
    Fast vectorized high-poly surface sculptor supporting distinct material archetypes:
      - 'chitin' : armored insect/arachnid carapace plates & sharp joint creases
      - 'rock'   : sharp fractured basalt magma crags & angular facets
      - 'dragon' : elongated directional drake scales + wing sinew creases
      - 'flesh'  : wet cephalopod/organic folds, suction ridges & muscle fibers
      - 'bone'   : weathered striated ancient bone & hollow rib grooves
    """
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)
    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))

    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    # Laplacian concavity
    n_edges = len(mesh.edges)
    edges = np.empty(n_edges * 2, dtype=np.int32)
    mesh.edges.foreach_get('vertices', edges)
    edges = edges.reshape((n_edges, 2))
    avg_pos = np.zeros_like(coords)
    counts = np.zeros(n_verts, dtype=np.float32)
    np.add.at(avg_pos, edges[:,0], coords[edges[:,1]])
    np.add.at(avg_pos, edges[:,1], coords[edges[:,0]])
    np.add.at(counts, edges[:,0], 1.0)
    np.add.at(counts, edges[:,1], 1.0)
    avg_pos /= np.maximum(counts[:, None], 1.0)
    curvature = np.sum((coords - avg_pos) * normals, axis=1)

    sc = coords.copy()
    if sym:
        sc[:, 0] = np.abs(sc[:, 0])
    sx, sy, sz = sc[:, 0], sc[:, 1], sc[:, 2]

    concavity = np.clip(-curvature * 160.0, 0.0, 1.0)
    ridge = np.clip(curvature * 110.0, 0.0, 1.0)
    crease_disp = -concavity * crease_str + ridge * (crease_str * 0.30)

    if style == "rock":
        # Deep jagged tectonic rock cracks + coarse faceted cliffs!
        c1 = voronoi_crackle_3d(sc + 0.07, scale=5.5, jitter=0.44, width=0.18)
        c2 = voronoi_crackle_3d(sc + 0.31, scale=14.0, jitter=0.42, width=0.22)
        crag = value_noise_3d(sx*18, sy*18, sz*18)
        det_disp = ((c1 - 0.55) * 1.15 + (c2 - 0.55) * 0.65 + crag * 0.30) * detail_str * 1.8
    elif style == "dragon":
        st_c = np.stack([sx * 1.15, sy * 0.72, sz * 1.10], axis=1)
        c1 = voronoi_crackle_3d(st_c + 0.04, scale=16.0, jitter=0.30, width=0.22)
        c2 = voronoi_crackle_3d(st_c + 0.19, scale=34.0, jitter=0.32, width=0.24)
        det_disp = ((c1 - 0.55) * 0.70 + (c2 - 0.55) * 0.50) * detail_str
    elif style == "flesh":
        w = value_noise_3d(sx*6.0, sy*6.0, sz*6.0) * 0.04
        folds = 1.0 - np.abs(value_noise_3d((sx+w)*18.0, (sy+w)*18.0, (sz+w)*12.0))
        pores = value_noise_3d(sx*48.0, sy*48.0, sz*48.0)
        det_disp = ((folds - 0.50) * 0.85 + pores * 0.28) * detail_str
    elif style == "bone":
        w = value_noise_3d(sx*9.0, sy*9.0, sz*9.0) * 0.025
        grain = 1.0 - np.abs(value_noise_3d((sx+w)*38.0, (sy+w)*38.0, sz*8.0))
        cracks = voronoi_crackle_3d(sc + 0.11, scale=18.0, jitter=0.40, width=0.16)
        det_disp = ((grain - 0.50) * 0.75 + (cracks - 0.60) * 0.65) * detail_str
    else:  # chitin
        c1 = voronoi_crackle_3d(sc + 0.05, scale=14.0, jitter=0.35, width=0.20)
        bumps = value_noise_3d(sx*42, sy*42, sz*42)
        det_disp = ((c1 - 0.55) * 0.80 + bumps * 0.25) * detail_str

    pmask = protect_fn(coords) if protect_fn is not None else np.ones(n_verts, dtype=np.float32)
    lim = 0.016 if style == "rock" else 0.0085
    total_disp = np.clip((crease_disp + det_disp) * pmask, -lim, lim)
    mesh.vertices.foreach_set('co', (coords + normals * total_disp[:, None]).ravel())
    mesh.update()


def carve_sdf_cavities(hp_obj, cavities, sym=True):
    """
    Carves real recessed anatomical hollows (eye sockets, nasal cavities, cheek hollows, grooves)
    into a high-poly mesh using smooth ellipsoidal SDF fields.
    cavities: list of (center_vec, radii_xyz, depth_m)
    """
    mesh = hp_obj.data
    n_verts = len(mesh.vertices)
    coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((n_verts, 3))
    normals = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get('normal', normals)
    normals = normals.reshape((n_verts, 3))

    disp = np.zeros(n_verts, dtype=np.float32)
    entries = []
    for c, rad, depth in cavities:
        entries.append((Vector(c), rad, depth))
        if sym and abs(c[0]) > 1e-4:
            entries.append((Vector((-c[0], c[1], c[2])), rad, depth))

    for c, rad, depth in entries:
        rx, ry, rz = rad
        dx = (coords[:, 0] - c.x) / max(rx, 1e-4)
        dy = (coords[:, 1] - c.y) / max(ry, 1e-4)
        dz = (coords[:, 2] - c.z) / max(rz, 1e-4)
        d2 = dx*dx + dy*dy + dz*dz
        mask = d2 < 1.0
        if np.any(mask):
            w = 1.0 - d2[mask]
            w = w * w
            disp[mask] -= depth * w

    mesh.vertices.foreach_set('co', (coords + normals * disp[:, None]).ravel())
    mesh.update()


def create_dark_arena_floor(col, radius=7.5, tint=(0.014, 0.016, 0.020), puddle_wetness=0.65):
    """Creates a grounded wet dark basalt boss-arena floor at Z=0 so shadows & reflections anchor the boss!"""
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=radius)
    m = bpy.data.meshes.new("BossArena_Floor_Mesh")
    bm.to_mesh(m); bm.free()
    obj = bpy.data.objects.new("BossArena_Floor", m)
    link_to_collection(obj, col)
    set_smooth(obj)

    mat = bpy.data.materials.new("BossArena_Floor_Mat")
    nt, bsdf, _ = get_bsdf(mat)
    tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-1200, 0)

    # Stone slab & cracked puddle wetness pattern
    puddle = nt.nodes.new('ShaderNodeTexNoise'); puddle.noise_type = 'FBM'
    puddle.inputs['Scale'].default_value = 1.6; puddle.inputs['Detail'].default_value = 8.0
    puddle.inputs['Roughness'].default_value = 0.62; puddle.location = (-900, 220)
    nt.links.new(tc.outputs['Object'], puddle.inputs['Vector'])

    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.location = (-560, 260)
    cr.color_ramp.elements[0].position = 0.25; cr.color_ramp.elements[0].color = (tint[0]*0.45, tint[1]*0.45, tint[2]*0.45, 1.0)
    cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = (tint[0]*1.8,  tint[1]*1.8,  tint[2]*1.8,  1.0)
    nt.links.new(puddle.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])

    # Wet puddles reflect the boss's glow & rim lights!
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-560, 20)
    rr.color_ramp.elements[0].position = 0.30; rr.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
    rr.color_ramp.elements[1].position = 0.68; rr.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1.0)
    nt.links.new(puddle.outputs['Fac'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], bsdf.inputs['Roughness'])

    bsdf.inputs['Specular IOR Level'].default_value = 0.65
    bsdf.inputs['Coat Weight'].default_value = puddle_wetness
    bsdf.inputs['Coat Roughness'].default_value = 0.08

    stone = nt.nodes.new('ShaderNodeTexNoise'); stone.noise_type = 'RIDGED_MULTIFRACTAL'
    stone.inputs['Scale'].default_value = 6.5; stone.inputs['Detail'].default_value = 9.0
    stone.location = (-900, -240)
    nt.links.new(tc.outputs['Object'], stone.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25; bump.inputs['Distance'].default_value = 0.02
    bump.location = (-460, -240)
    nt.links.new(stone.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    obj.data.materials.clear(); obj.data.materials.append(mat)
    return obj


def create_tattered_shroud_strips(strips_spec, name, col, seed=42):
    """
    Creates layered ragged dark cloth / burial shroud strips with torn jagged tips and organic folds.
    strips_spec: list of dicts { 'top': Vector, 'bot': Vector, 'width_top': float, 'width_bot': float,
                                 'side_dir': Vector, 'out_dir': Vector, 'arch': float, 'bone': str, 'sym': bool }
    Returns (obj, vert_bone_list) for clean armature skinning.
    """
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    vert_bones = []

    expanded = []
    for sp in strips_spec:
        expanded.append((sp, 1.0))
        if sp.get("sym", False) and abs(sp["top"].x) > 1e-4:
            sp_m = dict(sp)
            sp_m["top"] = mirror_vec(sp["top"])
            sp_m["bot"] = mirror_vec(sp["bot"])
            sp_m["side_dir"] = Vector((-sp["side_dir"].x, sp["side_dir"].y, sp["side_dir"].z))
            sp_m["out_dir"] = Vector((-sp["out_dir"].x, sp["out_dir"].y, sp["out_dir"].z))
            if sp["bone"].endswith(".L"):
                sp_m["bone"] = sp["bone"][:-2] + ".R"
            elif sp["bone"].endswith(".R"):
                sp_m["bone"] = sp["bone"][:-2] + ".L"
            expanded.append((sp_m, -1.0))

    rows = 11
    cols = 6
    for idx, (sp, sgn) in enumerate(expanded):
        top, bot = sp["top"], sp["bot"]
        wt, wb = sp["width_top"], sp["width_bot"]
        sdir = sp["side_dir"].normalized()
        odir = sp["out_dir"].normalized()
        arch = sp.get("arch", 0.04)
        bname = sp["bone"]
        # Random torn lengths at the bottom edge of each column!
        tear_v = [float(rng.uniform(0.76, 1.06)) for _ in range(cols)]
        phase = float(rng.uniform(0.0, 6.28))

        grid = []
        for r in range(rows):
            v = r / float(rows - 1)
            row_verts = []
            for c in range(cols):
                u = (c / float(cols - 1)) - 0.5
                v_eff = v * (1.0 - (1.0 - tear_v[c]) * (v ** 1.5))
                w_cur = wt * (1.0 - v_eff) + wb * v_eff
                p = top.lerp(bot, v_eff)
                # Natural billow arch + vertical drapery pleats + subtle edge fray
                pleat = 0.016 * math.sin(u * 10.5 + phase) * (0.25 + 0.75 * v_eff)
                billow = arch * math.sin(v_eff * math.pi * 0.85) + 0.025 * (v_eff ** 2)
                p = p + sdir * (u * w_cur) + odir * (billow + pleat)
                bv = bm.verts.new(p)
                row_verts.append(bv)
                vert_bones.append((bname, v_eff))
            grid.append(row_verts)

        for r in range(rows - 1):
            for c in range(cols - 1):
                bm.faces.new((grid[r][c], grid[r][c+1], grid[r+1][c+1], grid[r+1][c]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(m); bm.free()
    obj = bpy.data.objects.new(name, m)
    link_to_collection(obj, col)
    set_smooth(obj)

    # Give subtle real cloth thickness so rim lights catch torn edges cleanly!
    sol = obj.modifiers.new("ClothThickness", 'SOLIDIFY')
    sol.thickness = 0.005
    sol.offset = 0.0
    return obj, vert_bones


# ==============================================================================
# WATERTIGHT LOW-POLY CAGE + CONTINUOUS UVs + CYCLES AO & NORMAL BAKING
# ==============================================================================
def keep_largest_shell(obj):
    select_only(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited, comps = set(), []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack, comp = [v], []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        comps.append(comp)
    if len(comps) > 1:
        comps.sort(key=len, reverse=True)
        bmesh.ops.delete(bm, geom=[v for c in comps[1:] for v in c], context='VERTS')
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.data.validate(verbose=False)


def retopo_and_bake(hp_obj, name, col, out_dir, lowpoly_voxel=0.0115, bake_res=1024, ao_samples=20, norm_samples=10):
    t0 = time.time()
    keep_largest_shell(hp_obj)

    lp_data = hp_obj.data.copy()
    lp_data.name = f"{name}_Mesh"
    lp_obj = bpy.data.objects.new(name, lp_data)
    link_to_collection(lp_obj, col)
    select_only(lp_obj)

    vr_lp = lp_obj.modifiers.new("LowVoxel", 'REMESH')
    vr_lp.mode = 'VOXEL'
    vr_lp.voxel_size = lowpoly_voxel
    vr_lp.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vr_lp.name)
    keep_largest_shell(lp_obj)
    set_smooth(lp_obj)

    select_only(lp_obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    os.makedirs(out_dir, exist_ok=True)
    ao_img = bpy.data.images.new(f"{name}_AO", width=bake_res, height=bake_res, alpha=False)
    ao_img.colorspace_settings.name = 'Non-Color'
    norm_img = bpy.data.images.new(f"{name}_Normal", width=bake_res, height=bake_res, alpha=False)
    norm_img.colorspace_settings.name = 'Non-Color'

    bake_mat = bpy.data.materials.new("TempBakeMat")
    nt, _, _ = get_bsdf(bake_mat)
    tex_node = nt.nodes.new('ShaderNodeTexImage')
    tex_node.select = True
    nt.nodes.active = tex_node
    lp_obj.data.materials.clear()
    lp_obj.data.materials.append(bake_mat)

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = False

    hp_obj.hide_viewport = False
    hp_obj.hide_render = False
    lp_obj.hide_viewport = False
    lp_obj.hide_render = False

    bpy.ops.object.select_all(action='DESELECT')
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.036
    scene.render.bake.max_ray_distance = 0.080
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    tex_node.image = ao_img
    scene.cycles.samples = ao_samples
    bpy.ops.object.bake(type='AO')
    ao_img.filepath_raw = os.path.join(out_dir, f"{name}_AO.png")
    ao_img.file_format = 'PNG'
    ao_img.save()

    tex_node.image = norm_img
    scene.cycles.samples = norm_samples
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    norm_img.filepath_raw = os.path.join(out_dir, f"{name}_Normal.png")
    norm_img.file_format = 'PNG'
    norm_img.save()

    scene.cycles.use_denoising = True
    select_only(lp_obj)
    sub_r = lp_obj.modifiers.new("RenderSubsurf", 'SUBSURF')
    sub_r.levels = 0
    sub_r.render_levels = 1

    hp_obj.hide_viewport = True
    hp_obj.hide_render = True
    log(name, f"Retopo ({len(lp_obj.data.polygons):,} quads) & {bake_res}px AO+Normal Bake done in {time.time()-t0:.1f}s")
    return lp_obj, ao_img, norm_img


# ==============================================================================
# LIGHTING, PROXIMITY SKINNING, MOTION-BLUR MP4 & GLB EXPORT
# ==============================================================================
def bind_rigid_object(obj, arm_obj, bone_name):
    select_only(obj)
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    am = obj.modifiers.new("Armature", 'ARMATURE')
    am.object = arm_obj
    obj.parent = arm_obj


def setup_boss_lights(col, target=(0, 0, 1.1), key_col=(1.0, 0.96, 0.90), rim1_col=(0.4, 0.85, 1.0), rim2_col=(1.0, 0.45, 0.2), bg_col=(0.008, 0.009, 0.014), dist_scale=1.0):
    world = bpy.data.worlds.new("BossStudio_World")
    bpy.context.scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (bg_col[0], bg_col[1], bg_col[2], 1.0)
        bg.inputs['Strength'].default_value = 0.50

    def add_area(name, loc, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy * (dist_scale ** 2)
        ld.size = size * dist_scale
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc) * dist_scale
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(lo, col)

    add_area("KeyLight",      ( 1.5, -2.8, 3.0), 340, 1.0, key_col)
    add_area("RimLight_A",    (-2.3,  1.4, 2.5), 620, 1.0, rim1_col)
    add_area("RimLight_B",    ( 2.4,  1.2, 2.2), 480, 1.0, rim2_col)
    add_area("FillLight_Low", (-1.2, -2.6, 0.8), 110, 1.8, (0.85, 0.90, 0.98))


def smooth_pulse(t, center, width):
    d = abs(t - center)
    d = min(d, 1.0 - d)
    if d >= width:
        return 0.0
    u = 1.0 - (d / width)
    return u * u * (3.0 - 2.0 * u)


def bio_breath(phase):
    return 0.5 + 0.5 * math.sin(phase - 0.36 * math.cos(phase))


def render_boss_pack_outputs(name, body_obj, arm_obj, export_objs, out_dir, col_studio,
                             cam_target, cam_dist, cam_z, cam_base_ang=20.0, cam_lens=44.0,
                             total_frames=120, fps=24, mp4_res=720, hero_frame=74,
                             closeup_cam=None, still_samples=42, still_res=960):
    """
    Sets up cinematic orbiting camera, saves animated .blend, exports animated .glb,
    renders 120-frame @ 24fps MP4 with REAL Motion Blur (EEVEE), and renders 2-3 Cycles Hero Stills
    (including optional dramatic Close-Up portrait)!
    """
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.fps = fps
    scene.render.fps_base = 1.0

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    link_to_collection(cam_obj, col_studio)
    scene.camera = cam_obj
    cam_obj.data.lens = cam_lens

    tgt = Vector(cam_target)
    for f in range(1, total_frames + 2, 4):
        t = ((f - 1) % total_frames) / float(total_frames)
        ang = math.radians(cam_base_ang + 10.0 * math.sin(2.0 * math.pi * t))
        d = cam_dist - 0.14 * smooth_pulse(t, hero_frame / float(total_frames), 0.22)
        cam_obj.location = Vector((math.sin(ang) * d, -math.cos(ang) * d, cam_z + 0.06 * math.sin(2.0 * math.pi * t)))
        cam_obj.rotation_euler = (tgt - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)
    scene.frame_set(1)

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass

    blend_path = os.path.join(out_dir, f"{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    log(name, f"Saved animated .blend -> {blend_path}")

    # Export animated GLB
    glb_path = os.path.join(out_dir, f"{name}.glb")
    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        if o is not None:
            o.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    try:
        bpy.ops.export_scene.gltf(
            filepath=glb_path, export_format='GLB', use_selection=True,
            export_apply=False, export_skins=True, export_morph=True,
            export_animations=True, export_frame_range=True,
        )
        log(name, f"Exported animated .glb -> {glb_path}")
    except Exception as e:
        log(name, f"GLB export warning: {e}")

    # Render 120-frame seamless MP4 with Motion Blur via EEVEE
    sub_mod = body_obj.modifiers.get("RenderSubsurf")
    orig_sub = sub_mod.render_levels if sub_mod else 0
    if sub_mod:
        sub_mod.render_levels = 0

    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.32
    scene.render.engine = 'BLENDER_EEVEE'
    try:
        scene.eevee.taa_render_samples = 20
        scene.eevee.use_motion_blur = True
    except Exception:
        pass

    scene.render.resolution_x = mp4_res
    scene.render.resolution_y = mp4_res
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    else:
        scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    mp4_path = os.path.join(out_dir, f"{name}_animation.mp4")
    scene.render.filepath = mp4_path

    t0 = time.time()
    log(name, f"Rendering {total_frames}-frame MP4 ({mp4_res}x{mp4_res} @ {fps}fps) -> {mp4_path}...")
    bpy.ops.render.render(animation=True)
    log(name, f"MP4 rendered in {time.time()-t0:.1f}s!")

    # Render crisp Cycles Hero Stills (Idle + Action + optional dramatic Close-Up!)
    # Keep RenderSubsurf at 0 and disable motion blur for sharp stills & zero OOM risk.
    if sub_mod:
        sub_mod.render_levels = 0
    scene.render.use_motion_blur = False
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = still_samples
    scene.cycles.use_denoising = True
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x = still_res
    scene.render.resolution_y = still_res

    for label, kf in (("01_idle", 12), ("02_action", hero_frame)):
        scene.frame_set(kf)
        p = os.path.join(out_dir, f"{name}_preview_{label}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        log(name, f"Rendered Cycles hero still -> {p}")

    if closeup_cam is not None:
        cu_pos, cu_tgt, cu_lens, cu_frame = closeup_cam
        cu_data = bpy.data.cameras.new("CloseUpCam")
        cu_data.lens = cu_lens
        cu_obj = bpy.data.objects.new("CloseUpCam", cu_data)
        cu_obj.location = Vector(cu_pos)
        cu_obj.rotation_euler = (Vector(cu_tgt) - cu_obj.location).to_track_quat('-Z', 'Y').to_euler()
        link_to_collection(cu_obj, col_studio)
        scene.camera = cu_obj
        scene.frame_set(cu_frame)
        p_cu = os.path.join(out_dir, f"{name}_preview_00_closeup.png")
        scene.render.filepath = p_cu
        bpy.ops.render.render(write_still=True)
        log(name, f"Rendered Cycles CLOSE-UP still -> {p_cu}")
        scene.camera = cam_obj

    if sub_mod:
        sub_mod.render_levels = orig_sub
    scene.render.use_motion_blur = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    return blend_path, glb_path, mp4_path
