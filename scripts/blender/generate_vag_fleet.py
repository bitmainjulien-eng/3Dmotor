#!/usr/bin/env python3
"""
Blender 4.0+ Automotive CAD & Class-A Subdivision Surface Generator for 3Dmotor.
Run headlessly via:
    blender --background --factory-startup --python scripts/blender/generate_vag_fleet.py

Coordinate convention:
- Authoring helpers accept Three.js / glTF metric coordinates (tx, ty, tz):
    +X = Left (driver side LHD), -X = Right
    +Y = Up (Y = 0 is workshop floor)
    +Z = Front of vehicle, -Z = Rear of vehicle
- Internal helper `bco(tx, ty, tz)` converts to Blender Z-up `(tx, -tz, ty)` so
  `bpy.ops.export_scene.gltf(export_yup=True)` outputs exact `(tx, ty, tz)` meters!
- All open lofted Class-A sheets deterministically orient their surface normals toward
  `expected_normal_t3d` so Three.js front-face rendering and Solidify thickness are 100% consistent.
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS_DIR = os.path.join(REPO_ROOT, "models")
os.makedirs(MODELS_DIR, exist_ok=True)


# ==============================================================================
# 1. CORE COORDINATE, MATERIAL & DETERMINISTIC-NORMAL BMESH SUBDIVISION HELPERS
# ==============================================================================

def bco(tx: float, ty: float, tz: float):
    """Convert Three.js (X, Y-up, Z-front) to Blender (X, -Z, Y) for export_yup=True."""
    return (float(tx), float(-tz), float(ty))


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_material(
    name: str,
    color=(0.11, 0.21, 0.33, 1.0),
    metallic=0.7,
    roughness=0.22,
    alpha=1.0,
    coat=0.0,
    emission=None,
    emission_strength=0.0,
):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs and coat > 0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def create_standard_palette(default_paint_rgba=(0.106, 0.212, 0.329, 1.0)):
    return {
        "BODY_PAINT": make_pbr_material("BODY_PAINT", default_paint_rgba, metallic=0.72, roughness=0.18, coat=1.0),
        "CHROME": make_pbr_material("CHROME", (0.95, 0.97, 1.0, 1.0), metallic=1.0, roughness=0.06),
        "ALLOY_RIM": make_pbr_material("ALLOY_RIM", (0.84, 0.87, 0.91, 1.0), metallic=0.92, roughness=0.15),
        "PLATINUM_GREY": make_pbr_material("PLATINUM_GREY", (0.38, 0.41, 0.45, 1.0), metallic=0.78, roughness=0.28),
        "DARK_ALU": make_pbr_material("DARK_ALU", (0.26, 0.30, 0.35, 1.0), metallic=0.82, roughness=0.34),
        "CAST_ALU": make_pbr_material("CAST_ALU", (0.68, 0.72, 0.76, 1.0), metallic=0.85, roughness=0.32),
        "BLACK_TRIM": make_pbr_material("BLACK_TRIM", (0.065, 0.075, 0.09, 1.0), metallic=0.12, roughness=0.58),
        "FELT_LINER": make_pbr_material("FELT_LINER", (0.045, 0.05, 0.06, 1.0), metallic=0.02, roughness=0.92),
        "GLOSS_BLACK": make_pbr_material("GLOSS_BLACK", (0.025, 0.03, 0.04, 1.0), metallic=0.38, roughness=0.12, coat=0.9),
        "CARBON": make_pbr_material("CARBON", (0.09, 0.10, 0.12, 1.0), metallic=0.45, roughness=0.24, coat=0.9),
        "RUBBER_TIRE": make_pbr_material("RUBBER_TIRE", (0.055, 0.06, 0.07, 1.0), metallic=0.04, roughness=0.82),
        "GLASS": make_pbr_material("GLASS", (0.07, 0.14, 0.20, 1.0), metallic=0.10, roughness=0.04, alpha=0.38, coat=1.0),
        "GLASS_CLEAR": make_pbr_material("GLASS_CLEAR", (0.88, 0.94, 1.0, 1.0), metallic=0.05, roughness=0.03, alpha=0.24, coat=1.0),
        "GTI_RED": make_pbr_material("GTI_RED", (0.82, 0.07, 0.09, 1.0), metallic=0.35, roughness=0.22, coat=0.8),
        "BRONZE_EXHAUST": make_pbr_material("BRONZE_EXHAUST", (0.55, 0.43, 0.32, 1.0), metallic=0.88, roughness=0.30),
        "CERAMIC_DISC": make_pbr_material("CERAMIC_DISC", (0.36, 0.35, 0.33, 1.0), metallic=0.55, roughness=0.42),
        "DRL_LED": make_pbr_material(
            "DRL_LED", (0.90, 0.96, 1.0, 1.0), metallic=0.08, roughness=0.10,
            emission=(0.78, 0.92, 1.0, 1.0), emission_strength=2.2
        ),
        "TURN_LED": make_pbr_material(
            "TURN_LED", (0.95, 0.55, 0.05, 1.0), metallic=0.10, roughness=0.15,
            emission=(1.0, 0.58, 0.04, 1.0), emission_strength=0.4
        ),
        "TAIL_LED": make_pbr_material(
            "TAIL_LED", (0.78, 0.04, 0.07, 1.0), metallic=0.12, roughness=0.12,
            emission=(0.92, 0.06, 0.09, 1.0), emission_strength=1.5
        ),
        "BRAKE_LED": make_pbr_material(
            "BRAKE_LED", (0.68, 0.03, 0.05, 1.0), metallic=0.12, roughness=0.14,
            emission=(0.85, 0.04, 0.06, 1.0), emission_strength=0.9
        ),
    }


def link_object(name: str, mesh: bpy.types.Mesh, mat: bpy.types.Material = None, parent: bpy.types.Object = None):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    if parent is not None:
        obj.parent = parent
    return obj


def shade_smooth(obj: bpy.types.Object):
    for poly in obj.data.polygons:
        poly.use_smooth = True


def build_loft_cage(
    name: str,
    profiles_t3d,
    mat: bpy.types.Material,
    subsurf_levels: int = 2,
    solidify_thickness: float = 0.0,
    crease_rows=None,
    crease_cols=None,
    boundary_crease: float = 0.62,
    expected_normal_t3d=(0.0, 1.0, 0.0),
):
    """
    Creates a Class-A quad control-cage mesh from rows of Three.js (x, y, z) points,
    deterministically verifies outward face normals against `expected_normal_t3d`,
    applies edge creases (`crease_edge`) for crisp automotive character lines,
    and attaches Catmull-Clark Subdivision + Solidify modifiers.
    """
    rows = len(profiles_t3d)
    cols = len(profiles_t3d[0])
    bm = bmesh.new()
    crease_layer = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")

    grid = []
    for r in range(rows):
        row_verts = []
        for c in range(cols):
            tx, ty, tz = profiles_t3d[r][c]
            row_verts.append(bm.verts.new(bco(tx, ty, tz)))
        grid.append(row_verts)

    bm.verts.ensure_lookup_table()

    for r in range(rows - 1):
        for c in range(cols - 1):
            v00 = grid[r][c]
            v10 = grid[r + 1][c]
            v11 = grid[r + 1][c + 1]
            v01 = grid[r][c + 1]
            try:
                bm.faces.new((v00, v10, v11, v01))
            except ValueError:
                pass

    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Deterministically orient open sheet normals outward!
    if expected_normal_t3d is not None and len(bm.faces) > 0:
        exp_b = Vector(bco(*expected_normal_t3d))
        if exp_b.length_squared > 1e-8:
            exp_b.normalize()
            avg_n = Vector((0.0, 0.0, 0.0))
            for f in bm.faces:
                f.normal_update()
                avg_n += f.normal
            if avg_n.dot(exp_b) < 0.0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces)
                for f in bm.faces:
                    f.normal_update()

    if boundary_crease > 0:
        for e in bm.edges:
            if e.is_boundary:
                e[crease_layer] = boundary_crease

    if crease_rows:
        for r_idx, val in crease_rows.items():
            if 0 <= r_idx < rows:
                for c in range(cols - 1):
                    e = bm.edges.get((grid[r_idx][c], grid[r_idx][c + 1]))
                    if e:
                        e[crease_layer] = max(e[crease_layer], val)

    if crease_cols:
        for c_idx, val in crease_cols.items():
            if 0 <= c_idx < cols:
                for r in range(rows - 1):
                    e = bm.edges.get((grid[r][c_idx], grid[r + 1][c_idx]))
                    if e:
                        e[crease_layer] = max(e[crease_layer], val)

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = link_object(name, mesh, mat)
    shade_smooth(obj)

    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels
        sub.boundary_smooth = "PRESERVE_CORNERS"

    if solidify_thickness > 0:
        sol = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        sol.thickness = solidify_thickness
        sol.offset = -1.0  # Extrudes strictly inward opposite to verified outward normal!
        sol.use_even_offset = True
        sol.use_rim = True

    return obj


def make_wheel_arch_cutter(name: str, sign_x: int, axle_z: float, wheel_y: float, radius: float = 0.362, depth: float = 0.56):
    """Creates a high-segment cylinder along X at `(sign_x * 0.78, wheel_y, axle_z)` for CSG Boolean wheel-arch carving."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=56,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=bco(sign_x * 0.78, wheel_y, axle_z), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_cutter_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return link_object(name, mesh)


def make_box_t3d(name: str, center_t3d, size_t3d, mat: bpy.types.Material = None, bevel_width: float = 0.0, rot_t3d=(0.0, 0.0, 0.0)):
    """Creates a box positioned in Three.js metric coordinates (tx, ty, tz) with dimensions (sx, sy, sz)."""
    sx, sy, sz = size_t3d
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((sx, sz, sy, 1.0)), verts=bm.verts)
    rx, ry, rz = rot_t3d
    if abs(rx) > 1e-6:
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(rx, 4, "X"), verts=bm.verts)
    if abs(ry) > 1e-6:
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(ry, 4, "Z"), verts=bm.verts)
    if abs(rz) > 1e-6:
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(-rz, 4, "Y"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=bco(*center_t3d), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = link_object(name, mesh, mat)
    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = 2
        shade_smooth(obj)
    return obj


def make_cyl_t3d(
    name: str,
    center_t3d,
    radius1: float,
    radius2: float,
    length: float,
    axis: str = "X",
    segments: int = 32,
    mat: bpy.types.Material = None,
    bevel_width: float = 0.0,
):
    """Creates a cylinder in Three.js metric coordinates aligned along Three.js 'X', 'Y', or 'Z'."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=length,
    )
    if axis == "X":
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y"), verts=bm.verts)
    elif axis == "Z":
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.pi / 2.0, 4, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=bco(*center_t3d), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = link_object(name, mesh, mat)
    shade_smooth(obj)
    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = 2
    return obj


def make_tube_curve_t3d(name: str, pts_t3d, radius: float, mat: bpy.types.Material, cyclic: bool = False, res_u: int = 16):
    """Creates a smooth beveled curve converted to mesh in Three.js coordinates."""
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = res_u
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(pts_t3d) - 1)
    for i, pt in enumerate(pts_t3d):
        bx, by, bz = bco(*pt)
        spline.points[i].co = (bx, by, bz, 1.0)
    spline.use_cyclic_u = cyclic
    spline.order_u = min(4, len(pts_t3d))
    if not cyclic:
        spline.use_endpoint_u = True

    curve_obj = bpy.data.objects.new(name + "_cobj", curve_data)
    bpy.context.scene.collection.objects.link(curve_obj)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = curve_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    bpy.data.objects.remove(curve_obj, do_unlink=True)
    bpy.data.curves.remove(curve_data)

    obj = link_object(name, mesh, mat)
    shade_smooth(obj)
    return obj


def make_torus_ring_t3d(name: str, center_t3d, major_r: float, minor_r: float, facing_axis: str, mat: bpy.types.Material):
    """Creates a smooth 3D torus ring (Audi 4 rings / VW badge / fog bezel) facing Three.js Z, Y, or X."""
    pts = []
    segs = 32
    cx, cy, cz = center_t3d
    for i in range(segs):
        a = (i / segs) * math.pi * 2.0
        if facing_axis == "Z":
            pts.append((cx + math.cos(a) * major_r, cy + math.sin(a) * major_r, cz))
        elif facing_axis == "Y":
            pts.append((cx + math.cos(a) * major_r, cy, cz + math.sin(a) * major_r))
        else:
            pts.append((cx, cy + math.sin(a) * major_r, cz + math.cos(a) * major_r))
    return make_tube_curve_t3d(name, pts, minor_r, mat, cyclic=True, res_u=6)


def apply_boolean_diff(target_obj: bpy.types.Object, cutter_obj: bpy.types.Object, solver: str = "EXACT"):
    mod = target_obj.modifiers.new(name="Bool_" + cutter_obj.name, type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = solver
    mod.object = cutter_obj


def bake_and_remove_cutters(target_objs, cutter_objs):
    """Evaluates all modifiers on target_objs into clean meshes with crisp 42° crease normals and deletes cutters."""
    for obj in target_objs:
        if obj.type == "MESH":
            es = obj.modifiers.new(name="CrispNormals", type="EDGE_SPLIT")
            es.use_edge_angle = True
            es.split_angle = math.radians(42.0)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in target_objs:
        eval_obj = obj.evaluated_get(depsgraph)
        baked_mesh = bpy.data.meshes.new_from_object(eval_obj)
        old_mesh = obj.data
        obj.modifiers.clear()
        obj.data = baked_mesh
        if old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)
        shade_smooth(obj)

    for c in cutter_objs:
        m = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        if m and m.users == 0:
            bpy.data.meshes.remove(m)


def join_into_single_part(part_name: str, objs):
    """Joins multiple sub-meshes (preserving multi-material slots & crisp Class-A boundary normals) into one CAD part."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        if o.type == "MESH":
            has_es = any(m.type == "EDGE_SPLIT" for m in o.modifiers)
            if not has_es:
                es = o.modifiers.new(name="CrispNormals", type="EDGE_SPLIT")
                es.use_edge_angle = True
                es.split_angle = math.radians(42.0)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if len(o.modifiers) > 0:
            ev = o.evaluated_get(depsgraph)
            nm = bpy.data.meshes.new_from_object(ev)
            om = o.data
            o.modifiers.clear()
            o.data = nm
            if om.users == 0:
                bpy.data.meshes.remove(om)
        o.select_set(True)
    primary = objs[0]
    bpy.context.view_layer.objects.active = primary
    if len(objs) > 1:
        bpy.ops.object.join()
    primary.name = part_name
    primary.data.name = part_name + "_mesh"
    return primary


def build_sculpted_tire_and_barrel(prefix: str, side_sign: int, outer_r: float, rim_r: float, half_w: float, M):
    """Builds a lathed sculpted radial tire with 4 rain grooves & shoulder blocks + deep alloy rim barrel at (0,0,0)."""
    profile = [
        (rim_r, -half_w * 0.88),
        (rim_r + 0.022, -half_w * 1.00),
        (outer_r - 0.022, -half_w * 0.99),
        (outer_r - 0.005, -half_w * 0.85),
        (outer_r, -half_w * 0.58),
        (outer_r - 0.006, -half_w * 0.50),  # groove 1
        (outer_r, -half_w * 0.42),
        (outer_r, -half_w * 0.18),
        (outer_r - 0.006, -half_w * 0.11),  # groove 2
        (outer_r, -half_w * 0.04),
        (outer_r, half_w * 0.04),
        (outer_r - 0.006, half_w * 0.11),   # groove 3
        (outer_r, half_w * 0.18),
        (outer_r, half_w * 0.42),
        (outer_r - 0.006, half_w * 0.50),   # groove 4
        (outer_r, half_w * 0.58),
        (outer_r - 0.005, half_w * 0.85),
        (outer_r - 0.022, half_w * 0.99),
        (rim_r + 0.022, half_w * 1.00),
        (rim_r, half_w * 0.88),
        (rim_r - 0.008, half_w * 0.80),
        (rim_r - 0.008, -half_w * 0.80),
    ]
    bm = bmesh.new()
    segs = 64
    rings = []
    for rad, x_off in profile:
        ring = []
        for s in range(segs):
            a = (s / segs) * math.pi * 2.0
            ring.append(bm.verts.new(bco(x_off, math.sin(a) * rad, math.cos(a) * rad)))
        rings.append(ring)

    n_prof = len(rings)
    for p in range(n_prof):
        pn = (p + 1) % n_prof
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[p][s], rings[pn][s], rings[pn][sn], rings[p][sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    t_mesh = bpy.data.meshes.new(prefix + "_tire_mesh")
    bm.to_mesh(t_mesh)
    bm.free()
    tire_obj = link_object(prefix + "_tire", t_mesh, M["RUBBER_TIRE"])
    shade_smooth(tire_obj)

    # Stepped alloy outer lip & inner barrel (closed profile so normals point outward!)
    lip_profile = [
        (rim_r + 0.006, side_sign * half_w * 0.86),
        (rim_r - 0.008, side_sign * half_w * 0.82),
        (rim_r - 0.015, side_sign * half_w * 0.56),
        (rim_r - 0.017, -side_sign * half_w * 0.82),
        (rim_r + 0.004, -side_sign * half_w * 0.86),
        (rim_r - 0.004, -side_sign * half_w * 0.86),
        (rim_r - 0.023, -side_sign * half_w * 0.80),
        (rim_r - 0.021, side_sign * half_w * 0.56),
        (rim_r - 0.013, side_sign * half_w * 0.84),
        (rim_r + 0.003, side_sign * half_w * 0.87),
    ]
    bm2 = bmesh.new()
    rings2 = []
    for rad, x_off in lip_profile:
        ring = []
        for s in range(segs):
            a = (s / segs) * math.pi * 2.0
            ring.append(bm2.verts.new(bco(x_off, math.sin(a) * rad, math.cos(a) * rad)))
        rings2.append(ring)
    n_lp = len(rings2)
    for p in range(n_lp):
        pn = (p + 1) % n_lp
        for s in range(segs):
            sn = (s + 1) % segs
            bm2.faces.new((rings2[p][s], rings2[pn][s], rings2[pn][sn], rings2[p][sn]))
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    b_mesh = bpy.data.meshes.new(prefix + "_barrel_mesh")
    bm2.to_mesh(b_mesh)
    bm2.free()
    barrel_obj = link_object(prefix + "_barrel", b_mesh, M["ALLOY_RIM"])
    shade_smooth(barrel_obj)

    return [tire_obj, barrel_obj]


def build_sline_5twin_wheel(part_name: str, side_sign: int, M):
    """Builds an authentic 18-inch Audi A5 S-Line 5-twin-spoke concave alloy wheel + 245/40 R18 tire."""
    outer_r = 0.326
    rim_r = 0.232
    half_w = 0.122
    pieces = build_sculpted_tire_and_barrel(part_name, side_sign, outer_r, rim_r, half_w, M)

    # Concave center hub bowl with CSG Boolean 5x112mm lug pockets
    hub = make_cyl_t3d(
        part_name + "_hub",
        (side_sign * 0.068, 0.0, 0.0),
        0.080,
        0.072,
        0.038,
        axis="X",
        segments=40,
        mat=M["ALLOY_RIM"],
        bevel_width=0.003,
    )
    cutters = []
    for b in range(5):
        la = (b / 5.0) * math.pi * 2.0 + math.pi / 5.0
        ly = math.sin(la) * 0.056
        lz = math.cos(la) * 0.056
        c = make_cyl_t3d(
            f"{part_name}_lugcut_{b}",
            (side_sign * 0.078, ly, lz),
            0.0135,
            0.0135,
            0.042,
            axis="X",
            segments=20,
        )
        apply_boolean_diff(hub, c, solver="FAST")
        cutters.append(c)
    bake_and_remove_cutters([hub], cutters)
    pieces.append(hub)

    # 5 Crisp Faceted Twin Parallel/Y Spokes (10 beveled spoke blades dishing outward from hub to rim!)
    for s in range(5):
        base_a = (s / 5.0) * math.pi * 2.0
        for branch in (-1, 1):
            a_inner = base_a + branch * 0.125
            a_outer = base_a + branch * 0.142
            r0 = 0.068
            r1 = rim_r - 0.007
            mid_r = (r0 + r1) * 0.5
            mid_a = (a_inner + a_outer) * 0.5
            len_sp = r1 - r0 + 0.012
            cy = math.sin(mid_a) * mid_r
            cz = math.cos(mid_a) * mid_r
            cx = side_sign * 0.083
            # Oriented beveled spoke blade in YZ plane tilted slightly outward along X
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            # Blade thickness X=0.018, radial length Y=len_sp, tangential width Z=0.022
            bmesh.ops.transform(bm, matrix=Matrix.Diagonal((0.018, 0.022, len_sp, 1.0)), verts=bm.verts)
            # Tilt concave dish outward by 10 degrees
            bmesh.ops.transform(bm, matrix=Matrix.Rotation(-side_sign * 0.17, 4, "Y"), verts=bm.verts)
            # Rotate around Blender X (= Three.js X) to spoke angle!
            # Note: in bco(tx, ty, tz) = (tx, -tz, ty), Blender Z is ty=sin(a)*r, Blender Y is -tz=-cos(a)*r
            ang_blender_x = (math.pi / 2.0) - mid_a
            bmesh.ops.transform(bm, matrix=Matrix.Rotation(ang_blender_x, 4, "X"), verts=bm.verts)
            bmesh.ops.translate(bm, vec=bco(cx, cy, cz), verts=bm.verts)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            sp_mesh = bpy.data.meshes.new(f"{part_name}_sp_{s}_{branch}_m")
            bm.to_mesh(sp_mesh)
            bm.free()
            sp_obj = link_object(f"{part_name}_sp_{s}_{branch}", sp_mesh, M["ALLOY_RIM"])
            bev = sp_obj.modifiers.new(name="Bevel", type="BEVEL")
            bev.width = 0.0032
            bev.segments = 2
            shade_smooth(sp_obj)
            pieces.append(sp_obj)

    # Star-shaped Audi S-Line Center Cap + 4 Chrome Audi Rings + Alloy Tire Valve Stem
    cap = make_cyl_t3d(part_name + "_cap", (side_sign * 0.086, 0, 0), 0.034, 0.034, 0.010, axis="X", segments=32, mat=M["PLATINUM_GREY"], bevel_width=0.002)
    pieces.append(cap)
    for r in range(4):
        ring = make_torus_ring_t3d(f"{part_name}_ring_{r}", (side_sign * 0.092, 0.0, (r - 1.5) * 0.0085), 0.0062, 0.0013, "X", M["CHROME"])
        pieces.append(ring)
    valve = make_cyl_t3d(part_name + "_valve", (side_sign * 0.092, -0.205, 0.045), 0.0035, 0.0035, 0.022, axis="Y", segments=10, mat=M["CHROME"])
    pieces.append(valve)

    return join_into_single_part(part_name, pieces)


def build_gti_detroit_5hole_wheel(part_name: str, side_sign: int, M):
    """Builds the Golf VI GTI 18" 'Detroit / Monza' alloy wheel via CSG Boolean Difference."""
    outer_r = 0.320
    rim_r = 0.228
    half_w = 0.115
    pieces = build_sculpted_tire_and_barrel(part_name, side_sign, outer_r, rim_r, half_w, M)

    black_disc = make_cyl_t3d(
        part_name + "_black_core",
        (side_sign * 0.072, 0, 0),
        rim_r - 0.011,
        rim_r - 0.011,
        0.022,
        axis="X",
        segments=56,
        mat=M["GLOSS_BLACK"],
    )
    face_disc = make_cyl_t3d(
        part_name + "_alloy_face",
        (side_sign * 0.084, 0, 0),
        rim_r - 0.009,
        rim_r - 0.009,
        0.014,
        axis="X",
        segments=56,
        mat=M["ALLOY_RIM"],
    )

    cutters = []
    for h in range(5):
        a = (h / 5.0) * math.pi * 2.0
        hy = math.sin(a) * 0.136
        hz = math.cos(a) * 0.136
        hole_c = make_cyl_t3d(f"{part_name}_dethole_{h}", (side_sign * 0.078, hy, hz), 0.056, 0.056, 0.075, axis="X", segments=36)
        apply_boolean_diff(black_disc, hole_c, solver="FAST")
        apply_boolean_diff(face_disc, hole_c, solver="FAST")
        cutters.append(hole_c)

        la = a + math.pi / 5.0
        lug_c = make_cyl_t3d(f"{part_name}_lug_{h}", (side_sign * 0.084, math.sin(la) * 0.056, math.cos(la) * 0.056), 0.013, 0.013, 0.045, axis="X", segments=18)
        apply_boolean_diff(face_disc, lug_c, solver="FAST")
        cutters.append(lug_c)

    bake_and_remove_cutters([black_disc, face_disc], cutters)
    pieces.extend([black_disc, face_disc])

    cap = make_cyl_t3d(part_name + "_vwcap", (side_sign * 0.091, 0, 0), 0.030, 0.030, 0.008, axis="X", segments=26, mat=M["GLOSS_BLACK"])
    vw_ring = make_torus_ring_t3d(part_name + "_vwring", (side_sign * 0.096, 0, 0), 0.018, 0.0022, "X", M["CHROME"])
    pieces.extend([cap, vw_ring])

    return join_into_single_part(part_name, pieces)


def make_arch_eyebrow(name: str, sign_x: int, axle_z: float, wheel_y: float, r_arch: float, x_base: float, mat):
    """Sculpts the flat-chamfered circular Audi wheel-arch flare molding around an axle."""
    rows_pts = [[], []]
    steps = 24
    for i in range(steps + 1):
        ang = -0.08 + (i / steps) * (math.pi + 0.16)
        cy = max(0.185, wheel_y + math.sin(ang) * r_arch)
        cz = axle_z + math.cos(ang) * r_arch
        cy_out = max(0.185, wheel_y + math.sin(ang) * (r_arch + 0.034))
        cz_out = axle_z + math.cos(ang) * (r_arch + 0.034)
        flare = math.sin(max(0.0, min(math.pi, ang))) * 0.018
        rows_pts[0].append((sign_x * (x_base + flare + 0.008), cy, cz))
        rows_pts[1].append((sign_x * (x_base + flare * 0.5), cy_out, cz_out))
    return build_loft_cage(
        name,
        rows_pts,
        mat,
        subsurf_levels=1,
        solidify_thickness=0.012,
        boundary_crease=0.85,
        expected_normal_t3d=(sign_x, 0.2, 0.0),
    )


def export_glb(filepath: str):
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
    )
    size_kb = os.path.getsize(filepath) / 1024.0
    print(f"[BLENDER GLB] Exported {filepath} ({size_kb:.1f} KB, objects={len(bpy.data.objects)})")


# ==============================================================================
# 2. AUDI A5 COUPÉ (TYP 8T / B8 - 2009) — MUSEUM-GRADE CLASS-A EXTERIOR & ORGANS
#    Exact real dimensions: Length 4.625 m (+2.285 to -2.340), Width 1.854 m
#    (haunches ±0.927 m), Height 1.372 m, Wheelbase 2.750 m (Z = ±1.375 m).
# ==============================================================================

def generate_audi_a5_coupe_glb():
    reset_scene()
    M = create_standard_palette((0.106, 0.212, 0.329, 1.0))  # Deep Sea Blue Pearl LZ5A

    FRONT_AXLE_Z = 1.375
    REAR_AXLE_Z = -1.375
    WHEEL_Y = 0.326

    # --------------------------------------------------------------------------
    # 1. body_engine_hood — 9-Column Class-A Hood with Twin V-Powerdome Creases,
    #    Shared Fender Seam Curves, Cowl Plenum Panel & Dual Aero Wipers
    # --------------------------------------------------------------------------
    # Outer columns c=0 and c=8 match the exact inner top seam of front fenders!
    hood_profiles = [
        [(-0.735, 0.878, 0.88), (-0.56, 0.896, 0.90), (-0.38, 0.910, 0.915), (-0.19, 0.918, 0.925), (0.0, 0.922, 0.930), (0.19, 0.918, 0.925), (0.38, 0.910, 0.915), (0.56, 0.896, 0.90), (0.735, 0.878, 0.88)],
        [(-0.715, 0.858, 1.18), (-0.53, 0.880, 1.20), (-0.36, 0.896, 1.210), (-0.18, 0.904, 1.215), (0.0, 0.908, 1.220), (0.18, 0.904, 1.215), (0.36, 0.896, 1.210), (0.53, 0.880, 1.20), (0.715, 0.858, 1.18)],
        [(-0.692, 0.834, 1.50), (-0.50, 0.858, 1.52), (-0.34, 0.876, 1.530), (-0.17, 0.884, 1.535), (0.0, 0.888, 1.540), (0.17, 0.884, 1.535), (0.34, 0.876, 1.530), (0.50, 0.858, 1.52), (0.692, 0.834, 1.50)],
        [(-0.650, 0.790, 1.84), (-0.47, 0.814, 1.86), (-0.32, 0.832, 1.875), (-0.16, 0.840, 1.882), (0.0, 0.844, 1.886), (0.16, 0.840, 1.882), (0.32, 0.832, 1.875), (0.47, 0.814, 1.86), (0.650, 0.790, 1.84)],
        [(-0.560, 0.706, 2.15), (-0.43, 0.718, 2.19), (-0.38, 0.724, 2.235), (-0.19, 0.732, 2.255), (0.0, 0.735, 2.262), (0.19, 0.732, 2.255), (0.38, 0.724, 2.235), (0.43, 0.718, 2.19), (0.560, 0.706, 2.15)],
    ]
    hood_shell = build_loft_cage(
        "hood_shell",
        hood_profiles,
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.006,
        crease_cols={2: 0.84, 6: 0.84},  # Sharp Audi V-powerdome creases converging to Singleframe corners!
        boundary_crease=0.78,
        expected_normal_t3d=(0.0, 1.0, 0.2),
    )
    cowl_tray = make_box_t3d("cowl_tray", (0.0, 0.882, 0.89), (1.40, 0.018, 0.085), M["BLACK_TRIM"], bevel_width=0.004)
    wiper_l = make_box_t3d("wiper_l", (-0.28, 0.900, 0.895), (0.54, 0.012, 0.016), M["GLOSS_BLACK"], bevel_width=0.002, rot_t3d=(0, 0.06, 0))
    wiper_r = make_box_t3d("wiper_r", (0.24, 0.900, 0.895), (0.52, 0.012, 0.016), M["GLOSS_BLACK"], bevel_width=0.002, rot_t3d=(0, 0.05, 0))
    jet_l = make_box_t3d("jet_l", (0.28, 0.916, 0.94), (0.022, 0.008, 0.018), M["BLACK_TRIM"])
    jet_r = make_box_t3d("jet_r", (-0.28, 0.916, 0.94), (0.022, 0.008, 0.018), M["BLACK_TRIM"])
    join_into_single_part("body_engine_hood", [hood_shell, cowl_tray, wiper_l, wiper_r, jet_l, jet_r])

    # --------------------------------------------------------------------------
    # 2. front_bumper_singleframe — Class-A Fascia + CSG Boolean Singleframe &
    #    S-Line Fog Pockets + 11x9 Egg-Crate Grille + Chrome Frame + 4 Audi Rings
    # --------------------------------------------------------------------------
    fb_profiles = [
        [(-0.885, 0.175, 1.73), (-0.82, 0.175, 2.08), (-0.64, 0.172, 2.21), (-0.38, 0.170, 2.265), (0.0, 0.168, 2.285), (0.38, 0.170, 2.265), (0.64, 0.172, 2.21), (0.82, 0.175, 2.08), (0.885, 0.175, 1.73)],
        [(-0.905, 0.365, 1.73), (-0.84, 0.380, 2.10), (-0.65, 0.395, 2.23), (-0.39, 0.415, 2.275), (0.0, 0.420, 2.290), (0.39, 0.415, 2.275), (0.65, 0.395, 2.23), (0.84, 0.380, 2.10), (0.905, 0.365, 1.73)],
        [(-0.892, 0.568, 1.74), (-0.79, 0.570, 2.09), (-0.59, 0.568, 2.20), (-0.39, 0.715, 2.255), (0.0, 0.728, 2.268), (0.39, 0.715, 2.255), (0.59, 0.568, 2.20), (0.79, 0.570, 2.09), (0.892, 0.568, 1.74)],
    ]
    fb_skin = build_loft_cage(
        "fb_skin",
        fb_profiles,
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.016,
        crease_rows={2: 0.85},
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 0.1, 1.0),
    )
    arch_fl_fb = make_wheel_arch_cutter("arch_fl_fb", 1, FRONT_AXLE_Z, WHEEL_Y, radius=0.362)
    arch_fr_fb = make_wheel_arch_cutter("arch_fr_fb", -1, FRONT_AXLE_Z, WHEEL_Y, radius=0.362)
    sf_cut = make_box_t3d("sf_cut", (0.0, 0.455, 2.28), (0.72, 0.47, 0.14))
    fog_cut_l = make_box_t3d("fog_cut_l", (0.61, 0.285, 2.21), (0.28, 0.135, 0.14), rot_t3d=(0, -0.22, 0))
    fog_cut_r = make_box_t3d("fog_cut_r", (-0.61, 0.285, 2.21), (0.28, 0.135, 0.14), rot_t3d=(0, 0.22, 0))
    for c in (arch_fl_fb, arch_fr_fb, sf_cut, fog_cut_l, fog_cut_r):
        apply_boolean_diff(fb_skin, c, solver="EXACT")
    bake_and_remove_cutters([fb_skin], [arch_fl_fb, arch_fr_fb, sf_cut, fog_cut_l, fog_cut_r])

    fb_parts = [fb_skin]
    # Singleframe recessed backing + 3D Chrome Trapezoid Surround + 11 Horizontal & 9 Vertical Egg-Crate Slats
    fb_parts.append(make_box_t3d("sf_back", (0.0, 0.455, 2.242), (0.74, 0.48, 0.022), M["GLOSS_BLACK"]))
    sf_frame_pts = [
        (-0.382, 0.698, 2.266),
        (0.0,    0.708, 2.274),
        (0.382,  0.698, 2.266),
        (0.330,  0.215, 2.282),
        (0.0,    0.210, 2.288),
        (-0.330, 0.215, 2.282),
    ]
    fb_parts.append(make_tube_curve_t3d("sf_chrome", sf_frame_pts, 0.0135, M["CHROME"], cyclic=True, res_u=14))

    for i in range(11):
        sy = 0.238 + i * 0.043
        t_h = (sy - 0.215) / 0.48
        w = 0.64 + t_h * 0.10
        fb_parts.append(make_box_t3d(f"sf_hslat_{i}", (0.0, sy, 2.264), (w, 0.0065, 0.026), M["PLATINUM_GREY"]))
    for j in range(-4, 5):
        vx = j * 0.076
        fb_parts.append(make_box_t3d(f"sf_vrib_{j}", (vx, 0.455, 2.258), (0.005, 0.45, 0.020), M["BLACK_TRIM"]))

    # License Plate Plinth + S-Line Grille Emblem + Platinum Grey Lower Chin Splitter
    fb_parts.append(make_box_t3d("sf_plinth", (0.0, 0.445, 2.282), (0.52, 0.112, 0.024), M["GLOSS_BLACK"], bevel_width=0.004))
    fb_parts.append(make_box_t3d("sline_grille_badge", (-0.23, 0.565, 2.276), (0.058, 0.020, 0.012), M["GTI_RED"], bevel_width=0.002))
    fb_parts.append(make_box_t3d("sline_splitter", (0.0, 0.168, 2.284), (0.88, 0.024, 0.072), M["PLATINUM_GREY"], bevel_width=0.005))

    # Deep Side S-Line Fog Intakes + Honeycomb Grille Ribs + Horizontal Chrome Fins + Fog Projectors
    for sx in (-1, 1):
        fb_parts.append(make_box_t3d(f"fog_back_{sx}", (sx * 0.61, 0.285, 2.165), (0.29, 0.14, 0.028), M["BLACK_TRIM"], rot_t3d=(0, -sx * 0.22, 0)))
        for fg_y in (0.245, 0.325):
            fb_parts.append(make_box_t3d(f"fog_hgrid_{sx}_{fg_y}", (sx * 0.61, fg_y, 2.182), (0.26, 0.005, 0.018), M["GLOSS_BLACK"], rot_t3d=(0, -sx * 0.22, 0)))
        fb_parts.append(make_box_t3d(f"fog_bar_{sx}", (sx * 0.61, 0.285, 2.192), (0.27, 0.010, 0.025), M["CHROME"], rot_t3d=(0, -sx * 0.22, 0)))
        fb_parts.append(make_torus_ring_t3d(f"fog_ring_{sx}", (sx * 0.62, 0.285, 2.198), 0.036, 0.005, "Z", M["CHROME"]))
        fb_parts.append(make_cyl_t3d(f"fog_lens_{sx}", (sx * 0.62, 0.285, 2.192), 0.031, 0.031, 0.016, axis="Z", segments=24, mat=M["GLASS_CLEAR"]))
        # Telescopic Bi-Xenon High-Pressure Headlight Washer Flap (Lave-phare haute pression)
        fb_parts.append(make_box_t3d(f"hl_wash_{sx}", (sx * 0.56, 0.548, 2.212), (0.064, 0.024, 0.008), M["BODY_PAINT"], bevel_width=0.002, rot_t3d=(0.25, -sx * 0.22, 0)))

    # 4 Ultrasonic Front Park Distance Control (PDC) Sensors + Right Tow-Eye Cover Cap
    for idx, (px, py, pz) in enumerate([(-0.71, 0.455, 2.155), (-0.27, 0.445, 2.288), (0.27, 0.445, 2.288), (0.71, 0.455, 2.155)]):
        fb_parts.append(make_cyl_t3d(f"pdc_f_{idx}", (px, py, pz), 0.0095, 0.0095, 0.008, axis="Z", segments=16, mat=M["DARK_ALU"]))
    fb_parts.append(make_cyl_t3d("tow_cap_f", (-0.44, 0.415, 2.268), 0.022, 0.022, 0.007, axis="Z", segments=20, mat=M["BODY_PAINT"], bevel_width=0.0015))

    # 4 Interlocking 3D Chrome Audi Rings on Upper Singleframe
    for r in range(4):
        fb_parts.append(make_torus_ring_t3d(f"audi_ring_f_{r}", ((r - 1.5) * 0.056, 0.605, 2.288), 0.041, 0.0068, "Z", M["CHROME"]))
    join_into_single_part("front_bumper_singleframe", fb_parts)

    # --------------------------------------------------------------------------
    # 3. headlight_bixenon_left & headlight_bixenon_right — Authentic 2009 A5 B8
    #    Trapezoidal Bi-Xenon Projectors + 14-LED Walter de Silva Sweeping Wave!
    # --------------------------------------------------------------------------
    for side, sx in (("left", 1), ("right", -1)):
        hl_parts = []
        # Sculpted trapezoidal dark-anthracite inner housing kissing hood leading edge cleanly
        hl_housing_profs = [
            [(sx * 0.395, 0.566, 2.248), (sx * 0.590, 0.564, 2.198), (sx * 0.785, 0.570, 2.090)],
            [(sx * 0.388, 0.718, 2.236), (sx * 0.565, 0.706, 2.172), (sx * 0.770, 0.684, 2.085)],
        ]
        hl_back = build_loft_cage(
            f"hl_back_{side}",
            hl_housing_profs,
            M["GLOSS_BLACK"],
            subsurf_levels=1,
            solidify_thickness=0.11,
            boundary_crease=0.92,
            expected_normal_t3d=(sx * 0.25, 0.1, 1.0),
        )
        hl_parts.append(hl_back)

        # Outer Bi-Xenon Chrome Shroud + Glowing Ellipsoid Projector Lens + Inner High-Beam Reflector
        hl_parts.append(make_torus_ring_t3d(f"hl_bez_{side}", (sx * 0.62, 0.632, 2.166), 0.042, 0.006, "Z", M["CHROME"]))
        hl_parts.append(make_cyl_t3d(f"hl_xen_{side}", (sx * 0.62, 0.632, 2.158), 0.036, 0.028, 0.028, axis="Z", segments=28, mat=M["DRL_LED"]))
        hl_parts.append(make_torus_ring_t3d(f"hl_hb_{side}", (sx * 0.48, 0.635, 2.208), 0.032, 0.0045, "Z", M["CHROME"]))

        # Iconic 2009 Audi A5 B8 14-LED "Wave" DRL Light-Guide + 14 Individual LED Optical Cubes!
        wave_pts = [
            (sx * 0.405, 0.610, 2.250),
            (sx * 0.475, 0.576, 2.232),
            (sx * 0.585, 0.574, 2.200),
            (sx * 0.695, 0.588, 2.150),
            (sx * 0.775, 0.620, 2.098),
        ]
        hl_parts.append(make_tube_curve_t3d(f"hl_wave_{side}", wave_pts, 0.0055, M["DRL_LED"], cyclic=False, res_u=16))
        for led_i in range(14):
            u = led_i / 13.0
            lx = sx * (0.41 + u * 0.36)
            ly = 0.608 - math.sin(u * math.pi) * 0.034 + u * 0.012
            lz = 2.248 - (u ** 1.18) * 0.148
            hl_parts.append(make_box_t3d(f"hl_led_{side}_{led_i}", (lx, ly, lz), (0.012, 0.010, 0.012), M["DRL_LED"], bevel_width=0.002))

        # Upper Inner/Outer Amber Turn Signal Bar
        hl_parts.append(make_box_t3d(f"hl_turn_{side}", (sx * 0.72, 0.658, 2.115), (0.10, 0.016, 0.022), M["TURN_LED"], bevel_width=0.002, rot_t3d=(0, -sx * 0.32, 0)))

        # Flush Curved Clear Polycarbonate Outer Headlight Lens
        hl_lens_profs = [
            [(sx * 0.395, 0.565, 2.256), (sx * 0.590, 0.563, 2.206), (sx * 0.785, 0.569, 2.098)],
            [(sx * 0.388, 0.719, 2.244), (sx * 0.565, 0.707, 2.180), (sx * 0.770, 0.685, 2.093)],
        ]
        hl_lens = build_loft_cage(
            f"hl_lens_{side}",
            hl_lens_profs,
            M["GLASS_CLEAR"],
            subsurf_levels=2,
            solidify_thickness=0.004,
            boundary_crease=0.92,
            expected_normal_t3d=(sx * 0.25, 0.1, 1.0),
        )
        hl_parts.append(hl_lens)
        join_into_single_part(f"headlight_bixenon_{side}", hl_parts)

    # --------------------------------------------------------------------------
    # 4. body_front_fender_left & body_front_fender_right — Full-Depth Class-A
    #    Front Wings with Exact Boolean Wheel Arch, Eyebrow Flare & Tornado Line
    # --------------------------------------------------------------------------
    for side, sx in (("left", 1), ("right", -1)):
        fender_profs = [
            [(sx * 0.735, 0.878, 0.880), (sx * 0.715, 0.858, 1.18), (sx * 0.692, 0.834, 1.50), (sx * 0.650, 0.790, 1.84), (sx * 0.565, 0.708, 2.15)],
            [(sx * 0.862, 0.762, 0.880), (sx * 0.882, 0.764, 1.18), (sx * 0.885, 0.758, 1.50), (sx * 0.842, 0.722, 1.84), (sx * 0.772, 0.684, 2.09)],
            [(sx * 0.900, 0.480, 0.880), (sx * 0.924, 0.520, 1.18), (sx * 0.926, 0.520, 1.50), (sx * 0.902, 0.480, 1.84), (sx * 0.882, 0.568, 2.08)],
            [(sx * 0.845, 0.182, 0.880), (sx * 0.885, 0.180, 1.18), (sx * 0.888, 0.180, 1.50), (sx * 0.885, 0.180, 1.84), (sx * 0.880, 0.180, 1.92)],
        ]
        f_obj = build_loft_cage(
            f"fender_raw_{side}",
            fender_profs,
            M["BODY_PAINT"],
            subsurf_levels=2,
            solidify_thickness=0.014,
            crease_rows={1: 0.88},  # Crisp Walter de Silva Tornado Line shoulder crease!
            boundary_crease=0.96,
            expected_normal_t3d=(sx, 0.15, 0.0),
        )
        c_arch = make_wheel_arch_cutter(f"fender_arch_{side}", sx, FRONT_AXLE_Z, WHEEL_Y, radius=0.362)
        apply_boolean_diff(f_obj, c_arch, solver="EXACT")
        bake_and_remove_cutters([f_obj], [c_arch])

        arch_lip = make_arch_eyebrow(f"fender_lip_{side}", sx, FRONT_AXLE_Z, WHEEL_Y, 0.362, 0.896, M["BODY_PAINT"])
        sline_badge = make_box_t3d(f"fender_sline_{side}", (sx * 0.892, 0.655, 0.98), (0.010, 0.018, 0.068), M["CHROME"], bevel_width=0.002)
        join_into_single_part(f"body_front_fender_{side}", [f_obj, arch_lip, sline_badge])

    # --------------------------------------------------------------------------
    # 5. body_coupe_door_left & body_coupe_door_right — Long Frameless Coupé
    #    Doors (5-Column Flush Surface Z = +0.877 to -0.520) + Handles + Mirrors
    # --------------------------------------------------------------------------
    for side, sx in (("left", 1), ("right", -1)):
        door_profs = [
            [(sx * 0.845, 0.182, -0.520), (sx * 0.845, 0.182, -0.17), (sx * 0.845, 0.182, 0.18), (sx * 0.845, 0.182, 0.53), (sx * 0.845, 0.182, 0.877)],
            [(sx * 0.900, 0.480, -0.520), (sx * 0.897, 0.476, -0.17), (sx * 0.896, 0.474, 0.18), (sx * 0.898, 0.477, 0.53), (sx * 0.900, 0.480, 0.877)],
            [(sx * 0.872, 0.768, -0.520), (sx * 0.869, 0.766, -0.17), (sx * 0.866, 0.764, 0.18), (sx * 0.864, 0.763, 0.53), (sx * 0.862, 0.762, 0.877)],
            [(sx * 0.795, 0.904, -0.520), (sx * 0.790, 0.898, -0.17), (sx * 0.780, 0.892, 0.18), (sx * 0.760, 0.885, 0.53), (sx * 0.735, 0.878, 0.877)],
        ]
        d_obj = build_loft_cage(
            f"door_raw_{side}",
            door_profs,
            M["BODY_PAINT"],
            subsurf_levels=2,
            solidify_thickness=0.012,
            crease_rows={2: 0.88},  # Continuous Tornado Line across frameless door!
            boundary_crease=0.96,
            expected_normal_t3d=(sx, 0.08, 0.0),
        )
        # Flared Audi S-Line lower rocker door blade + lower EPDM acoustic weatherstrip seal
        blade = make_box_t3d(f"door_blade_{side}", (sx * 0.868, 0.212, 0.18), (0.036, 0.052, 1.390), M["BODY_PAINT"], bevel_width=0.006)
        d_seal = make_box_t3d(f"door_seal_{side}", (sx * 0.838, 0.186, 0.18), (0.014, 0.012, 1.380), M["RUBBER_TIRE"], bevel_width=0.002)
        # Brushed aluminum S-Line door sill scuff plate & red S-Line emblem on inner threshold
        sill_pl = make_box_t3d(f"door_sill_{side}", (sx * 0.785, 0.198, 0.18), (0.054, 0.006, 0.880), M["ALLOY_RIM"], bevel_width=0.0015)
        sill_em = make_box_t3d(f"door_slem_{side}", (sx * 0.785, 0.202, 0.22), (0.022, 0.004, 0.075), M["GTI_RED"], bevel_width=0.001)
        # Recessed handle pocket + sculpted pull door handle + upper chrome trim strip
        hdl_cup = make_box_t3d(f"door_hcup_{side}", (sx * 0.878, 0.725, -0.26), (0.012, 0.036, 0.135), M["DARK_ALU"], bevel_width=0.004)
        handle = make_box_t3d(f"door_hdl_{side}", (sx * 0.896, 0.725, -0.26), (0.022, 0.024, 0.185), M["BODY_PAINT"], bevel_width=0.007)
        hdl_chr = make_box_t3d(f"door_hchr_{side}", (sx * 0.904, 0.735, -0.26), (0.008, 0.005, 0.165), M["CHROME"], bevel_width=0.0015)
        # Aerodynamic Audi B8 Wing Mirror + Stalk + Mirror Glass + Live Blinking LED Strip!
        m_base = make_box_t3d(f"mir_bas_{side}", (sx * 0.765, 0.895, 0.72), (0.036, 0.065, 0.12), M["BLACK_TRIM"], bevel_width=0.005)
        m_stalk = make_box_t3d(f"mir_stk_{side}", (sx * 0.835, 0.908, 0.69), (0.095, 0.028, 0.052), M["BLACK_TRIM"], bevel_width=0.005)
        m_cap = make_box_t3d(f"mir_cap_{side}", (sx * 0.935, 0.942, 0.675), (0.148, 0.092, 0.112), M["BODY_PAINT"], bevel_width=0.028)
        m_led = make_box_t3d(f"mir_led_{side}", (sx * 0.955, 0.942, 0.728), (0.118, 0.011, 0.016), M["TURN_LED"], bevel_width=0.002)
        m_glass = make_box_t3d(f"mir_gls_{side}", (sx * 0.935, 0.942, 0.618), (0.126, 0.074, 0.008), M["CHROME"])
        door_pieces = [d_obj, blade, d_seal, sill_pl, sill_em, hdl_cup, handle, hdl_chr, m_base, m_stalk, m_cap, m_led, m_glass]
        if sx == 1:
            # Driver-side (LHD) mechanical emergency lock cylinder bezel
            door_pieces.append(make_cyl_t3d("door_lock_l", (sx * 0.898, 0.725, -0.376), 0.010, 0.010, 0.016, axis="X", segments=16, mat=M["CHROME"], bevel_width=0.0015))
        join_into_single_part(f"body_coupe_door_{side}", door_pieces)

    # --------------------------------------------------------------------------
    # 6. body_coupe_roof_quarters — Fastback Coupé Roof, Tapered A/C Pillars,
    #    GPS Shark-Fin & Muscular Walter de Silva Rear Haunches (Width 1.854m!)
    # --------------------------------------------------------------------------
    roof_profs = [
        [(-0.575, 1.324, 0.26), (-0.30, 1.358, 0.275), (0.0, 1.368, 0.285), (0.30, 1.358, 0.275), (0.575, 1.324, 0.26)],
        [(-0.580, 1.338, -0.22), (-0.30, 1.365, -0.22), (0.0, 1.372, -0.22), (0.30, 1.365, -0.22), (0.580, 1.338, -0.22)],
        [(-0.565, 1.298, -0.68), (-0.29, 1.328, -0.68), (0.0, 1.336, -0.68), (0.29, 1.328, -0.68), (0.565, 1.298, -0.68)],
        [(-0.545, 1.248, -1.06), (-0.28, 1.278, -1.06), (0.0, 1.288, -1.06), (0.28, 1.278, -1.06), (0.545, 1.248, -1.06)],
    ]
    roof_obj = build_loft_cage(
        "roof_skin",
        roof_profs,
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.008,
        boundary_crease=0.92,
        expected_normal_t3d=(0.0, 1.0, 0.0),
    )
    shark = make_box_t3d("shark_fin", (0.0, 1.318, -0.94), (0.028, 0.068, 0.125), M["BODY_PAINT"], bevel_width=0.009, rot_t3d=(-0.22, 0, 0))
    roof_parts = [roof_obj, shark]

    for side, sx in (("left", 1), ("right", -1)):
        # Sculpted Class-A A-pillar & Flowing Fastback C-pillar lofts seamlessly meeting Rear Quarter & Decklid
        apil_profs = [
            [(sx * 0.735, 0.878, 0.88), (sx * 0.690, 0.892, 0.89)],
            [(sx * 0.655, 1.115, 0.56), (sx * 0.615, 1.130, 0.57)],
            [(sx * 0.575, 1.324, 0.26), (sx * 0.542, 1.336, 0.27)],
        ]
        a_pil = build_loft_cage(
            f"apil_{side}", apil_profs, M["BODY_PAINT"], subsurf_levels=2, solidify_thickness=0.018,
            boundary_crease=0.92, expected_normal_t3d=(sx * 0.6, 0.7, 0.3)
        )

        cpil_profs = [
            [(sx * 0.545, 1.248, -1.06), (sx * 0.625, 1.185, -1.06), (sx * 0.782, 0.916, -1.06)],
            [(sx * 0.595, 1.105, -1.46), (sx * 0.695, 1.005, -1.44), (sx * 0.774, 0.922, -1.42)],
            [(sx * 0.635, 0.910, -1.86), (sx * 0.688, 0.908, -1.86), (sx * 0.738, 0.905, -1.86)],
        ]
        c_pil = build_loft_cage(
            f"cpil_{side}", cpil_profs, M["BODY_PAINT"], subsurf_levels=2, solidify_thickness=0.020,
            boundary_crease=0.92, expected_normal_t3d=(sx * 0.65, 0.7, -0.2)
        )

        # Muscular Rear Quarter Panel with Walter de Silva Rear Haunch Wave + CSG Taillight Pocket
        rq_profs = [
            [(sx * 0.795, 0.904, -0.523), (sx * 0.785, 0.918, -0.98), (sx * 0.775, 0.924, -1.375), (sx * 0.735, 0.906, -1.86), (sx * 0.638, 0.892, -2.25)],
            [(sx * 0.872, 0.768, -0.523), (sx * 0.905, 0.786, -0.98), (sx * 0.918, 0.798, -1.375), (sx * 0.858, 0.778, -1.86), (sx * 0.748, 0.755, -2.24)],
            [(sx * 0.900, 0.480, -0.523), (sx * 0.924, 0.515, -0.98), (sx * 0.927, 0.525, -1.375), (sx * 0.892, 0.505, -1.86), (sx * 0.810, 0.530, -2.17)],
            [(sx * 0.845, 0.182, -0.523), (sx * 0.880, 0.182, -0.98), (sx * 0.890, 0.185, -1.375), (sx * 0.875, 0.215, -1.86), (sx * 0.820, 0.225, -2.08)],
        ]
        rq_obj = build_loft_cage(
            f"rq_{side}",
            rq_profs,
            M["BODY_PAINT"],
            subsurf_levels=2,
            solidify_thickness=0.014,
            crease_rows={1: 0.88},  # Crisp Rear Haunch Tornado Wave!
            boundary_crease=0.96,
            expected_normal_t3d=(sx, 0.15, 0.0),
        )
        r_cut = make_wheel_arch_cutter(f"rq_arch_{side}", sx, REAR_AXLE_Z, WHEEL_Y, radius=0.362)
        tl_cut = make_box_t3d(f"rq_tlcut_{side}", (sx * 0.64, 0.802, -2.24), (0.36, 0.104, 0.16), rot_t3d=(0, -sx * 0.24, 0))
        apply_boolean_diff(rq_obj, r_cut, solver="EXACT")
        apply_boolean_diff(rq_obj, tl_cut, solver="EXACT")
        bake_and_remove_cutters([rq_obj], [r_cut, tl_cut])

        r_lip = make_arch_eyebrow(f"rq_lip_{side}", sx, REAR_AXLE_Z, WHEEL_Y, 0.362, 0.902, M["BODY_PAINT"])
        # Continuous full-length S-Line lower rocker sill connecting front and rear arches
        rocker = make_box_t3d(f"sline_rocker_{side}", (sx * 0.858, 0.178, 0.0), (0.052, 0.044, 2.02), M["BODY_PAINT"], bevel_width=0.006)
        roof_parts.extend([a_pil, c_pil, rq_obj, r_lip, rocker])

    # Right-side Rectangular Fuel Filler Flap Seam Detail (at Z = -1.62, Y = 0.68, X = -0.895)
    fuel_flap = make_box_t3d("fuel_flap_r", (-0.888, 0.685, -1.64), (0.006, 0.115, 0.165), M["BODY_PAINT"], bevel_width=0.002)
    roof_parts.append(fuel_flap)
    join_into_single_part("body_coupe_roof_quarters", roof_parts)

    # --------------------------------------------------------------------------
    # 7. rear_trunk_bumper_diffuser — Decklid with Integrated Ducktail Crease,
    #    License Recess, 4 Rings, A5/2.7 TDI Badges, Bumper & S-Line Diffuser
    # --------------------------------------------------------------------------
    trunk_profs = [
        [(-0.648, 0.906, -1.82), (-0.32, 0.922, -1.82), (0.0, 0.928, -1.82), (0.32, 0.922, -1.82), (0.648, 0.906, -1.82)],
        [(-0.628, 0.902, -2.26), (-0.31, 0.928, -2.30), (0.0, 0.935, -2.318), (0.31, 0.928, -2.30), (0.628, 0.902, -2.26)],
        [(-0.605, 0.722, -2.29), (-0.30, 0.732, -2.322), (0.0, 0.736, -2.332), (0.30, 0.732, -2.322), (0.605, 0.722, -2.29)],
    ]
    trunk_obj = build_loft_cage(
        "trunk_skin",
        trunk_profs,
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.008,
        crease_rows={1: 0.90},  # Crisp Audi A5 integrated ducktail trailing lip!
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 0.6, -0.8),
    )

    rb_profs = [
        [(-0.875, 0.215, -1.75), (-0.82, 0.220, -2.14), (-0.54, 0.222, -2.31), (0.0, 0.224, -2.345), (0.54, 0.222, -2.31), (0.82, 0.220, -2.14), (0.875, 0.215, -1.75)],
        [(-0.890, 0.460, -1.75), (-0.83, 0.480, -2.16), (-0.55, 0.500, -2.32), (0.0, 0.510, -2.352), (0.55, 0.500, -2.32), (0.83, 0.480, -2.16), (0.890, 0.460, -1.75)],
        [(-0.862, 0.695, -1.76), (-0.77, 0.732, -2.18), (-0.54, 0.734, -2.30), (0.0, 0.736, -2.336), (0.54, 0.734, -2.30), (0.77, 0.732, -2.18), (0.862, 0.695, -1.76)],
    ]
    rb_obj = build_loft_cage(
        "rb_skin",
        rb_profs,
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.014,
        crease_rows={1: 0.55},
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 0.1, -1.0),
    )
    r_arch_l = make_wheel_arch_cutter("rb_arch_l", 1, REAR_AXLE_Z, WHEEL_Y, radius=0.362)
    r_arch_r = make_wheel_arch_cutter("rb_arch_r", -1, REAR_AXLE_Z, WHEEL_Y, radius=0.362)
    diffuser = make_box_t3d("sline_diffuser", (0.0, 0.258, -2.312), (1.10, 0.105, 0.045), M["PLATINUM_GREY"], bevel_width=0.010)
    exh_cut = make_box_t3d("tdi_dual_left_cut", (0.44, 0.235, -2.32), (0.23, 0.105, 0.16))

    apply_boolean_diff(rb_obj, r_arch_l, solver="EXACT")
    apply_boolean_diff(rb_obj, r_arch_r, solver="EXACT")
    apply_boolean_diff(rb_obj, exh_cut, solver="EXACT")
    apply_boolean_diff(diffuser, exh_cut, solver="EXACT")
    bake_and_remove_cutters([rb_obj, diffuser], [r_arch_l, r_arch_r, exh_cut])

    rear_plate = make_box_t3d("rear_plate", (0.0, 0.795, -2.334), (0.52, 0.112, 0.014), M["GLOSS_BLACK"], bevel_width=0.003)
    trunk_sw = make_box_t3d("trunk_switch", (0.0, 0.858, -2.328), (0.078, 0.012, 0.016), M["BLACK_TRIM"], bevel_width=0.002)
    plate_led_l = make_box_t3d("plate_led_l", (0.145, 0.858, -2.328), (0.036, 0.008, 0.014), M["DRL_LED"], bevel_width=0.001)
    plate_led_r = make_box_t3d("plate_led_r", (-0.145, 0.858, -2.328), (0.036, 0.008, 0.014), M["DRL_LED"], bevel_width=0.001)
    badge_a5 = make_box_t3d("badge_a5", (0.44, 0.865, -2.312), (0.068, 0.024, 0.008), M["CHROME"], bevel_width=0.002)
    badge_tdi = make_box_t3d("badge_27tdi", (-0.42, 0.865, -2.312), (0.105, 0.022, 0.008), M["CHROME"], bevel_width=0.002)
    diff_blade = make_box_t3d("diff_blade", (0.0, 0.212, -2.338), (1.04, 0.010, 0.020), M["CHROME"], bevel_width=0.002)

    rear_parts = [trunk_obj, rb_obj, diffuser, rear_plate, trunk_sw, plate_led_l, plate_led_r, badge_a5, badge_tdi, diff_blade]
    # 4 Rear Ultrasonic Park Distance Control (PDC) Sensors + Right Rear Tow-Eye Cap
    for idx, (px, py, pz) in enumerate([(-0.68, 0.545, -2.228), (-0.26, 0.535, -2.348), (0.26, 0.535, -2.348), (0.68, 0.545, -2.228)]):
        rear_parts.append(make_cyl_t3d(f"pdc_r_{idx}", (px, py, pz), 0.0095, 0.0095, 0.008, axis="Z", segments=16, mat=M["DARK_ALU"]))
    rear_parts.append(make_cyl_t3d("tow_cap_r", (-0.46, 0.445, -2.332), 0.021, 0.021, 0.007, axis="Z", segments=20, mat=M["BODY_PAINT"], bevel_width=0.0015))
    # Authentic Audi A5 2.7 V6 TDI Twin Left Ø 80 mm Rolled Chrome Exhaust Tailpipes with Dark Inner Bores
    for ti, tx in enumerate((0.395, 0.485)):
        rear_parts.append(make_cyl_t3d(f"tdi_tip_out_{ti}", (tx, 0.235, -2.295), 0.0385, 0.0385, 0.132, axis="Z", segments=28, mat=M["CHROME"], bevel_width=0.0025))
        rear_parts.append(make_torus_ring_t3d(f"tdi_tip_lip_{ti}", (tx, 0.235, -2.359), 0.036, 0.0035, "Z", M["CHROME"]))
        rear_parts.append(make_cyl_t3d(f"tdi_tip_in_{ti}", (tx, 0.235, -2.304), 0.0325, 0.0325, 0.118, axis="Z", segments=24, mat=M["FELT_LINER"]))
    for r in range(4):
        rear_parts.append(make_torus_ring_t3d(f"audi_ring_r_{r}", ((r - 1.5) * 0.038, 0.885, -2.328), 0.026, 0.0045, "Z", M["CHROME"]))
    join_into_single_part("rear_trunk_bumper_diffuser", rear_parts)

    # --------------------------------------------------------------------------
    # 8. taillights_led_coupe — Authentic Wide Slim Two-Piece Audi A5 8T
    #    Flush Wraparound LED Taillights + High Center 3rd Brake Light Bar
    # --------------------------------------------------------------------------
    tl_parts = []
    for side, sx in (("l", 1), ("r", -1)):
        tl_profs = [
            [(sx * 0.295, 0.752, -2.330), (sx * 0.560, 0.748, -2.290), (sx * 0.768, 0.752, -2.195)],
            [(sx * 0.305, 0.844, -2.322), (sx * 0.570, 0.852, -2.282), (sx * 0.762, 0.850, -2.188)],
        ]
        tl_case = build_loft_cage(
            f"tl_case_{side}", tl_profs, M["TAIL_LED"], subsurf_levels=2, solidify_thickness=0.042,
            boundary_crease=0.92, expected_normal_t3d=(sx * 0.30, 0.08, -1.0)
        )
        tl_parts.append(tl_case)

        # Glowing Audi A5 LED Perimeter Light-Guide Ribbon proud on outer lens
        tl_loop = [
            (sx * 0.310, 0.762, -2.334),
            (sx * 0.756, 0.760, -2.202),
            (sx * 0.750, 0.842, -2.196),
            (sx * 0.318, 0.836, -2.326),
        ]
        tl_parts.append(make_tube_curve_t3d(f"tl_rib_{side}", tl_loop, 0.0072, M["TAIL_LED"], cyclic=True, res_u=12))
        # Inner High-Intensity LED Brake Matrix + Amber Turn Bar following curved rear fascia (-sx * 0.24)
        tl_parts.append(make_box_t3d(f"tl_brk_{side}", (sx * 0.525, 0.806, -2.288), (0.28, 0.042, 0.016), M["BRAKE_LED"], bevel_width=0.003, rot_t3d=(0, -sx * 0.24, 0)))
        tl_parts.append(make_box_t3d(f"tl_trn_{side}", (sx * 0.615, 0.774, -2.256), (0.18, 0.016, 0.016), M["TURN_LED"], bevel_width=0.002, rot_t3d=(0, -sx * 0.26, 0)))

    tl_parts.append(make_box_t3d("tl_third_stop", (0.0, 1.242, -1.12), (0.48, 0.014, 0.022), M["BRAKE_LED"], bevel_width=0.002))
    join_into_single_part("taillights_led_coupe", tl_parts)

    # --------------------------------------------------------------------------
    # 9. coupe_glazing_set — Flush Curved Windshield, Fastback Backlight,
    #    Frameless Comma Side Windows, Gloss-Black B-Pillar & Polished Chrome Loop
    # --------------------------------------------------------------------------
    ws_obj = build_loft_cage(
        "ws_glass",
        [
            [(-0.690, 0.884, 0.88), (-0.35, 0.906, 0.91), (0.0, 0.916, 0.922), (0.35, 0.906, 0.91), (0.690, 0.884, 0.88)],
            [(-0.625, 1.115, 0.56), (-0.31, 1.138, 0.58), (0.0, 1.146, 0.588), (0.31, 1.138, 0.58), (0.625, 1.115, 0.56)],
            [(-0.555, 1.322, 0.26), (-0.28, 1.352, 0.275), (0.0, 1.362, 0.282), (0.28, 1.352, 0.275), (0.555, 1.322, 0.26)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.005,
        boundary_crease=0.92,
        expected_normal_t3d=(0.0, 0.75, 0.65),
    )
    rg_obj = build_loft_cage(
        "rg_glass",
        [
            [(-0.535, 1.246, -1.06), (0.0, 1.284, -1.06), (0.535, 1.246, -1.06)],
            [(-0.580, 1.078, -1.45), (0.0, 1.106, -1.46), (0.580, 1.078, -1.45)],
            [(-0.635, 0.908, -1.83), (0.0, 0.928, -1.85), (0.635, 0.908, -1.83)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.005,
        boundary_crease=0.92,
        expected_normal_t3d=(0.0, 0.80, -0.60),
    )
    glass_parts = [ws_obj, rg_obj]

    for side, sx in (("left", 1), ("right", -1)):
        sg = build_loft_cage(
            f"sg_{side}",
            [
                [(sx * 0.735, 0.882, 0.75), (sx * 0.780, 0.896, 0.12), (sx * 0.792, 0.906, -0.52), (sx * 0.768, 0.916, -1.36)],
                [(sx * 0.575, 1.305, 0.25), (sx * 0.580, 1.326, -0.22), (sx * 0.572, 1.300, -0.66), (sx * 0.628, 1.105, -1.28)],
            ],
            M["GLASS"],
            subsurf_levels=2,
            solidify_thickness=0.005,
            boundary_crease=0.92,
            expected_normal_t3d=(sx, 0.35, 0.0),
        )
        # Flush Gloss-Black Interior B-Pillar Trim Divider tucked strictly inside the chrome arch
        b_trim = make_box_t3d(f"b_trim_{side}", (sx * 0.694, 1.068, -0.52), (0.012, 0.315, 0.046), M["GLOSS_BLACK"], rot_t3d=(0, 0, -sx * 0.46))
        # Iconic Audi A5 Coupé Polished Aluminum Comma Greenhouse Window Surround!
        chrome_loop = make_tube_curve_t3d(
            f"gh_chrome_{side}",
            [
                (sx * 0.742, 0.882, 0.76),
                (sx * 0.580, 1.308, 0.25),
                (sx * 0.584, 1.330, -0.22),
                (sx * 0.576, 1.302, -0.68),
                (sx * 0.632, 1.105, -1.29),
                (sx * 0.774, 0.916, -1.37),
                (sx * 0.798, 0.906, -0.52),
                (sx * 0.785, 0.896, 0.12),
            ],
            0.0072,
            M["CHROME"],
            cyclic=True,
            res_u=14,
        )
        glass_parts.extend([sg, b_trim, chrome_loop])
    join_into_single_part("coupe_glazing_set", glass_parts)

    # --------------------------------------------------------------------------
    # 10. wheelhouse_liners_underbody — 4 Hollow Acoustic Wheelhouse Arch Shells
    #     + Full Flat Underbody Aero Shield (Never blocks open alloy wheel spokes!)
    # --------------------------------------------------------------------------
    liner_parts = [
        make_box_t3d("undertray_front", (0.0, 0.168, 1.56), (1.22, 0.016, 1.36), M["FELT_LINER"]),
        make_box_t3d("undertray_mid", (0.0, 0.168, 0.0), (1.56, 0.016, 1.88), M["FELT_LINER"]),
        make_box_t3d("undertray_rear", (0.0, 0.195, -1.86), (1.22, 0.016, 0.82), M["FELT_LINER"]),
    ]
    for side, sx in (("l", 1), ("r", -1)):
        for ax_lbl, az in (("f", FRONT_AXLE_Z), ("r", REAR_AXLE_Z)):
            # Hollow upper wheel-arch liner shell (r_outer=0.358 minus r_inner=0.342) + inboard chassis wall at X=±0.59
            drum = make_cyl_t3d(f"wh_drum_{side}_{ax_lbl}", (sx * 0.725, WHEEL_Y, az), 0.358, 0.358, 0.25, axis="X", segments=40, mat=M["FELT_LINER"])
            cut_hollow = make_cyl_t3d(f"wh_hol_{side}_{ax_lbl}", (sx * 0.74, WHEEL_Y, az), 0.342, 0.342, 0.34, axis="X", segments=40)
            cut_low = make_box_t3d(f"wh_cut_{side}_{ax_lbl}", (sx * 0.74, 0.08, az), (0.42, 0.22, 0.82))
            apply_boolean_diff(drum, cut_hollow, solver="FAST")
            apply_boolean_diff(drum, cut_low, solver="FAST")
            bake_and_remove_cutters([drum], [cut_hollow, cut_low])
            inner_wall = make_box_t3d(f"wh_wall_{side}_{ax_lbl}", (sx * 0.595, WHEEL_Y + 0.08, az), (0.014, 0.44, 0.68), M["FELT_LINER"])
            liner_parts.extend([drum, inner_wall])
    join_into_single_part("wheelhouse_liners_underbody", liner_parts)

    # --------------------------------------------------------------------------
    # 11. v6_tdi_acoustic_cover — Sculpted Audi V6 TDI Acoustic Engine Shield
    #     Seated cleanly over V6 valve covers (Y = 0.775, Z = 1.58) below closed hood!
    # --------------------------------------------------------------------------
    ENG_Y = 0.44
    ENG_Z = 1.58
    COV_Y = ENG_Y + 0.335  # 0.775 m (95 mm clearance beneath closed hood at Y = 0.875!)
    cov_parts = [
        make_box_t3d("v6_cov_core", (0.0, COV_Y, ENG_Z), (0.44, 0.036, 0.46), M["BLACK_TRIM"], bevel_width=0.014),
        make_box_t3d("v6_cov_rib_l", (0.142, COV_Y + 0.006, ENG_Z), (0.092, 0.034, 0.40), M["ALLOY_RIM"], bevel_width=0.008),
        make_box_t3d("v6_cov_rib_r", (-0.142, COV_Y + 0.006, ENG_Z), (0.092, 0.034, 0.40), M["ALLOY_RIM"], bevel_width=0.008),
        make_box_t3d("v6_cov_plaque", (0.0, COV_Y + 0.019, ENG_Z - 0.05), (0.16, 0.008, 0.055), M["PLATINUM_GREY"], bevel_width=0.002),
        make_cyl_t3d("v6_oil_cap", (0.142, COV_Y + 0.024, ENG_Z + 0.13), 0.023, 0.023, 0.016, axis="Y", segments=20, mat=M["GLOSS_BLACK"], bevel_width=0.003),
    ]
    for r in range(4):
        cov_parts.append(make_torus_ring_t3d(f"v6_cov_ring_{r}", ((r - 1.5) * 0.026, COV_Y + 0.022, ENG_Z + 0.12), 0.018, 0.0032, "Y", M["CHROME"]))
    join_into_single_part("v6_tdi_acoustic_cover", cov_parts)

    # --------------------------------------------------------------------------
    # 12. mlb_platform_chassis — Audi B8 MLB Structural Platform (UHSS Frame
    #     Rails, Extruded Aluminum Crash Beams, Die-Cast AlSi10Mg Front Subframe
    #     8K0 399 315 G, Cast Strut Towers, Ribbed Floorpan & Rear Axle Carrier)
    # --------------------------------------------------------------------------
    mlb_parts = []
    for side_lbl, sx in (("l", 1), ("r", -1)):
        # Hydroformed UHSS Longitudinal Frame Rails (Longerons principaux avant -> arrière)
        rail_pts = [
            (sx * 0.45, 0.435, 2.04),
            (sx * 0.45, 0.415, 1.42),
            (sx * 0.50, 0.235, 0.82),
            (sx * 0.50, 0.215, -0.82),
            (sx * 0.46, 0.365, -1.38),
            (sx * 0.45, 0.445, -2.08),
        ]
        mlb_parts.append(make_tube_curve_t3d(f"mlb_rail_{side_lbl}", rail_pts, 0.033, M["DARK_ALU"], cyclic=False, res_u=16))

        # Inner Structural Box Rocker Sills (Bas de caisse structurels UHSS)
        mlb_parts.append(make_box_t3d(f"mlb_sill_{side_lbl}", (sx * 0.755, 0.225, 0.0), (0.072, 0.092, 1.80), M["DARK_ALU"], bevel_width=0.006))

        # Front & Rear Octagonal Aluminum Crash-Boxes
        mlb_parts.append(make_box_t3d(f"mlb_fcsh_{side_lbl}", (sx * 0.45, 0.435, 2.09), (0.080, 0.090, 0.14), M["CAST_ALU"], bevel_width=0.005))
        mlb_parts.append(make_box_t3d(f"mlb_rcsh_{side_lbl}", (sx * 0.45, 0.445, -2.14), (0.080, 0.090, 0.14), M["CAST_ALU"], bevel_width=0.005))

        # Die-Cast AlSi10Mg MLB Front 5-Link Shock-Absorber Strut Domes + Upper Link Clevis Ears + Firewall Brace
        mlb_parts.append(make_cyl_t3d(f"mlb_dome_{side_lbl}", (sx * 0.49, 0.585, 1.365), 0.086, 0.074, 0.35, axis="Y", segments=24, mat=M["CAST_ALU"], bevel_width=0.006))
        mlb_parts.append(make_box_t3d(f"mlb_ucf_{side_lbl}", (sx * 0.455, 0.58, 1.495), (0.044, 0.038, 0.042), M["CAST_ALU"], bevel_width=0.003))
        mlb_parts.append(make_box_t3d(f"mlb_ucr_{side_lbl}", (sx * 0.455, 0.58, 1.255), (0.044, 0.038, 0.042), M["CAST_ALU"], bevel_width=0.003))
        mlb_parts.append(make_tube_curve_t3d(f"mlb_brc_{side_lbl}", [(sx * 0.49, 0.755, 1.365), (sx * 0.36, 0.77, 1.14), (sx * 0.22, 0.78, 0.90)], 0.012, M["ALLOY_RIM"], cyclic=False, res_u=8))

        # Electro-Hydraulic V6 TDI Engine Mounts (8K0 199 381) + Subframe Vertical Chassis Towers + Lower 5-Link Clevises
        mlb_parts.append(make_cyl_t3d(f"mlb_emnt_{side_lbl}", (sx * 0.27, 0.295, 1.52), 0.046, 0.040, 0.11, axis="Y", segments=20, mat=M["BLACK_TRIM"], bevel_width=0.004))
        mlb_parts.append(make_cyl_t3d(f"mlb_sfp1_{side_lbl}", (sx * 0.37, 0.32, 1.60), 0.030, 0.025, 0.18, axis="Y", segments=16, mat=M["CAST_ALU"]))
        mlb_parts.append(make_cyl_t3d(f"mlb_sfp2_{side_lbl}", (sx * 0.37, 0.32, 1.15), 0.030, 0.025, 0.18, axis="Y", segments=16, mat=M["CAST_ALU"]))
        mlb_parts.append(make_box_t3d(f"mlb_lcf_{side_lbl}", (sx * 0.34, 0.24, 1.395), (0.048, 0.038, 0.050), M["CAST_ALU"], bevel_width=0.003))
        mlb_parts.append(make_box_t3d(f"mlb_lcr_{side_lbl}", (sx * 0.32, 0.245, 1.135), (0.048, 0.038, 0.050), M["CAST_ALU"], bevel_width=0.003))

        # Stamped Steel Floorpan Bays + 3 Longitudinal Stiffening Beads
        mlb_parts.append(make_box_t3d(f"mlb_flr_{side_lbl}", (sx * 0.43, 0.188, -0.04), (0.60, 0.016, 1.76), M["DARK_ALU"], bevel_width=0.003))
        for bi in range(3):
            mlb_parts.append(make_box_t3d(f"mlb_rib_{side_lbl}_{bi}", (sx * (0.27 + bi * 0.14), 0.198, -0.04), (0.026, 0.010, 1.64), M["PLATINUM_GREY"], bevel_width=0.002))

        # Rear Subframe Bonded Rubber-Metal Bushings + Inboard Trapezoidal Arm Pickups
        mlb_parts.append(make_cyl_t3d(f"mlb_rb1_{side_lbl}", (sx * 0.38, 0.305, -1.24), 0.028, 0.028, 0.11, axis="Y", segments=16, mat=M["CAST_ALU"]))
        mlb_parts.append(make_cyl_t3d(f"mlb_rb2_{side_lbl}", (sx * 0.38, 0.305, -1.52), 0.028, 0.028, 0.11, axis="Y", segments=16, mat=M["CAST_ALU"]))
        mlb_parts.append(make_box_t3d(f"mlb_rl1_{side_lbl}", (sx * 0.26, 0.25, -1.295), (0.046, 0.036, 0.048), M["PLATINUM_GREY"], bevel_width=0.003))
        mlb_parts.append(make_box_t3d(f"mlb_rl2_{side_lbl}", (sx * 0.26, 0.25, -1.495), (0.046, 0.036, 0.048), M["PLATINUM_GREY"], bevel_width=0.003))

    # Front & Rear Curved Extruded Aluminum Crash Cross-Beams
    mlb_parts.append(make_tube_curve_t3d(
        "mlb_f_beam",
        [(-0.58, 0.435, 2.13), (-0.30, 0.435, 2.185), (0.0, 0.435, 2.202), (0.30, 0.435, 2.185), (0.58, 0.435, 2.13)],
        0.030, M["ALLOY_RIM"], cyclic=False, res_u=12
    ))
    mlb_parts.append(make_tube_curve_t3d(
        "mlb_r_beam",
        [(-0.58, 0.445, -2.19), (-0.30, 0.445, -2.235), (0.0, 0.445, -2.250), (0.30, 0.445, -2.235), (0.58, 0.445, -2.19)],
        0.030, M["ALLOY_RIM"], cyclic=False, res_u=12
    ))

    # Die-Cast Hollow AlSi10Mg Front Engine & Suspension Subframe Cradle (Berceau aluminium MLB 8K0 399 315 G)
    mlb_parts.append(make_tube_curve_t3d(
        "mlb_subf_f",
        [(-0.34, 0.225, 1.64), (0.34, 0.225, 1.64), (0.35, 0.225, 1.38), (0.32, 0.225, 1.12), (-0.32, 0.225, 1.12), (-0.35, 0.225, 1.38)],
        0.024, M["CAST_ALU"], cyclic=True, res_u=12
    ))
    mlb_parts.append(make_box_t3d("mlb_subf_web", (0.0, 0.222, 1.38), (0.64, 0.022, 0.26), M["CAST_ALU"], bevel_width=0.004))

    # Transverse Seat-Mount Crossmembers, Central Transmission/Exhaust Tunnel & Front Firewall Bulkhead
    for ci, cz in enumerate((0.26, -0.34)):
        mlb_parts.append(make_box_t3d(f"mlb_xm_{ci}", (0.0, 0.212, cz), (1.44, 0.036, 0.064), M["DARK_ALU"], bevel_width=0.004))
    mlb_parts.append(make_box_t3d("mlb_tunnel", (0.0, 0.275, -0.04), (0.26, 0.175, 1.84), M["DARK_ALU"], bevel_width=0.032))
    mlb_parts.append(make_box_t3d("mlb_firewall", (0.0, 0.52, 0.89), (1.40, 0.56, 0.024), M["DARK_ALU"], bevel_width=0.004))

    # Rear Multi-Link Tubular Steel Axle Carrier Subframe (Berceau arrière multibras 8K0 505 235)
    mlb_parts.append(make_tube_curve_t3d(
        "mlb_subf_r",
        [(-0.36, 0.25, -1.24), (0.36, 0.25, -1.24), (0.38, 0.25, -1.52), (-0.38, 0.25, -1.52)],
        0.022, M["PLATINUM_GREY"], cyclic=True, res_u=12
    ))
    mlb_parts.append(make_box_t3d("mlb_subf_rxm", (0.0, 0.25, -1.38), (0.68, 0.026, 0.075), M["PLATINUM_GREY"], bevel_width=0.004))

    join_into_single_part("mlb_platform_chassis", mlb_parts)

    # --------------------------------------------------------------------------
    # 13. Left & Right 18" Audi S-Line 5-Twin-Spoke Concave Alloy Wheels
    # --------------------------------------------------------------------------
    build_sline_5twin_wheel("wheel_sline_left", 1, M)
    build_sline_5twin_wheel("wheel_sline_right", -1, M)

    export_glb(os.path.join(MODELS_DIR, "audi_a5_8t_blender.glb"))


# ==============================================================================
# 3. VW GOLF VI GTI (5K) — SUBDIVIDED HATCHBACK + CSG BOOLEAN DETROIT 18" WHEELS
# ==============================================================================

def generate_vw_golf6_gti_glb():
    reset_scene()
    M = create_standard_palette((0.725, 0.110, 0.110, 1.0))  # Tornado Red LY3D

    FRONT_AXLE_Z = 1.29
    REAR_AXLE_Z = -1.29
    WHEEL_Y = 0.320

    gti_hood = build_loft_cage(
        "gti_front_hood",
        [
            [(-0.70, 0.892, 0.86), (-0.36, 0.918, 0.875), (0.0, 0.930, 0.882), (0.36, 0.918, 0.875), (0.70, 0.892, 0.86)],
            [(-0.66, 0.832, 1.44), (-0.34, 0.854, 1.455), (0.0, 0.864, 1.462), (0.34, 0.854, 1.455), (0.66, 0.832, 1.44)],
            [(-0.50, 0.718, 1.96), (-0.26, 0.734, 2.00),  (0.0, 0.742, 2.025), (0.26, 0.734, 2.00),  (0.50, 0.718, 1.96)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.006,
        crease_cols={1: 0.65, 3: 0.65},
        boundary_crease=0.72,
        expected_normal_t3d=(0.0, 1.0, 0.2),
    )
    join_into_single_part("gti_front_hood", [gti_hood])

    gti_fb = build_loft_cage(
        "gti_fb_skin",
        [
            [(-0.83, 0.19, 1.62), (-0.75, 0.19, 1.95), (-0.45, 0.185, 2.06), (0.0, 0.185, 2.10), (0.45, 0.185, 2.06), (0.75, 0.19, 1.95), (0.83, 0.19, 1.62)],
            [(-0.84, 0.42, 1.63), (-0.76, 0.43, 1.97), (-0.45, 0.44,  2.07), (0.0, 0.445, 2.11), (0.45, 0.44,  2.07), (0.76, 0.43, 1.97), (0.84, 0.42, 1.63)],
            [(-0.82, 0.64, 1.65), (-0.72, 0.65, 1.96), (-0.44, 0.70,  2.04), (0.0, 0.712, 2.07), (0.44, 0.70,  2.04), (0.72, 0.65, 1.96), (0.82, 0.64, 1.65)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.014,
        boundary_crease=0.72,
        expected_normal_t3d=(0.0, 0.1, 1.0),
    )
    c_fl = make_wheel_arch_cutter("gti_fb_arch_l", 1, FRONT_AXLE_Z, WHEEL_Y, radius=0.356)
    c_fr = make_wheel_arch_cutter("gti_fb_arch_r", -1, FRONT_AXLE_Z, WHEEL_Y, radius=0.356)
    low_cut = make_box_t3d("gti_low_intake", (0.0, 0.285, 2.08), (0.92, 0.135, 0.14))
    for c in (c_fl, c_fr, low_cut):
        apply_boolean_diff(gti_fb, c, solver="EXACT")
    bake_and_remove_cutters([gti_fb], [c_fl, c_fr, low_cut])

    fb_pieces = [
        gti_fb,
        make_box_t3d("gti_honeycomb_low", (0.0, 0.285, 2.045), (0.96, 0.14, 0.025), M["BLACK_TRIM"]),
        make_box_t3d("gti_upper_grille", (0.0, 0.665, 2.052), (0.86, 0.062, 0.028), M["GLOSS_BLACK"]),
        make_box_t3d("gti_red_stripe_top", (0.0, 0.696, 2.065), (0.85, 0.011, 0.026), M["GTI_RED"]),
        make_box_t3d("gti_red_stripe_bot", (0.0, 0.635, 2.068), (0.85, 0.011, 0.026), M["GTI_RED"]),
        make_box_t3d("gti_chin_lip", (0.0, 0.175, 2.085), (0.98, 0.020, 0.055), M["BLACK_TRIM"], bevel_width=0.004),
        make_torus_ring_t3d("vw_emblem_ring", (0.0, 0.668, 2.082), 0.046, 0.0065, "Z", M["CHROME"]),
    ]
    join_into_single_part("gti_honeycomb_bumper", fb_pieces)

    gti_roof = build_loft_cage(
        "gti_roof",
        [
            [(-0.58, 1.42, 0.24), (0.0, 1.462, 0.25), (0.58, 1.42, 0.24)],
            [(-0.58, 1.43, -0.70), (0.0, 1.472, -0.70), (0.58, 1.43, -0.70)],
            [(-0.56, 1.39, -1.64), (0.0, 1.422, -1.68), (0.56, 1.39, -1.64)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.008,
        boundary_crease=0.68,
        expected_normal_t3d=(0.0, 1.0, 0.0),
    )
    gti_spoiler = make_box_t3d("gti_roof_spoiler", (0.0, 1.41, -1.73), (1.06, 0.032, 0.16), M["BODY_PAINT"], bevel_width=0.008)
    gti_tailgate = build_loft_cage(
        "gti_tailgate",
        [
            [(-0.56, 1.38, -1.66), (0.0, 1.41, -1.68), (0.56, 1.38, -1.66)],
            [(-0.68, 0.92, -1.98), (0.0, 0.945, -2.02), (0.68, 0.92, -1.98)],
            [(-0.75, 0.56, -2.02), (0.0, 0.58, -2.06), (0.75, 0.56, -2.02)],
            [(-0.76, 0.23, -2.00), (0.0, 0.23, -2.04), (0.76, 0.23, -2.00)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.008,
        crease_rows={1: 0.72},
        boundary_crease=0.70,
        expected_normal_t3d=(0.0, 0.2, -1.0),
    )
    gti_diff = make_box_t3d("gti_rear_diffuser", (0.0, 0.255, -2.03), (1.12, 0.10, 0.05), M["BLACK_TRIM"], bevel_width=0.006)
    shell_pieces = [gti_roof, gti_spoiler, gti_tailgate, gti_diff]

    for side, sx in (("left", 1), ("right", -1)):
        side_profs = [
            [(sx * 0.80, 0.20, -1.96), (sx * 0.83, 0.20, -1.29), (sx * 0.82, 0.20, 0.0), (sx * 0.83, 0.20, 1.29), (sx * 0.79, 0.20, 1.74)],
            [(sx * 0.84, 0.52, -1.96), (sx * 0.86, 0.53, -1.29), (sx * 0.85, 0.52, 0.0), (sx * 0.86, 0.53, 1.29), (sx * 0.81, 0.50, 1.74)],
            [(sx * 0.83, 0.79, -1.96), (sx * 0.85, 0.81, -1.29), (sx * 0.84, 0.81, 0.0), (sx * 0.84, 0.80, 1.29), (sx * 0.75, 0.73, 1.74)],
            [(sx * 0.73, 0.94, -1.94), (sx * 0.77, 0.93, -1.29), (sx * 0.77, 0.92, 0.0), (sx * 0.74, 0.90, 0.92), (sx * 0.67, 0.84, 1.72)],
        ]
        s_panel = build_loft_cage(
            f"gti_side_{side}",
            side_profs,
            M["BODY_PAINT"],
            subsurf_levels=2,
            solidify_thickness=0.012,
            crease_rows={2: 0.82},
            boundary_crease=0.68,
            expected_normal_t3d=(sx, 0.1, 0.0),
        )
        cf = make_wheel_arch_cutter(f"gti_cf_{side}", sx, FRONT_AXLE_Z, WHEEL_Y, radius=0.356)
        cr = make_wheel_arch_cutter(f"gti_cr_{side}", sx, REAR_AXLE_Z, WHEEL_Y, radius=0.356)
        apply_boolean_diff(s_panel, cf, solver="EXACT")
        apply_boolean_diff(s_panel, cr, solver="EXACT")
        bake_and_remove_cutters([s_panel], [cf, cr])

        a_pil = make_tube_curve_t3d(f"gti_apil_{side}", [(sx * 0.70, 0.89, 0.86), (sx * 0.63, 1.18, 0.54), (sx * 0.58, 1.42, 0.24)], 0.026, M["BODY_PAINT"])
        c_pil = make_tube_curve_t3d(f"gti_cpil_{side}", [(sx * 0.56, 1.39, -1.62), (sx * 0.66, 1.16, -1.80), (sx * 0.73, 0.94, -1.94)], 0.052, M["BODY_PAINT"])
        skirt = make_box_t3d(f"gti_skirt_{side}", (sx * 0.825, 0.205, 0.0), (0.032, 0.042, 1.78), M["BLACK_TRIM"], bevel_width=0.004)
        mir = make_box_t3d(f"gti_mir_{side}", (sx * 0.87, 0.95, 0.68), (0.13, 0.085, 0.10), M["BODY_PAINT"], bevel_width=0.022)
        shell_pieces.extend([s_panel, a_pil, c_pil, skirt, mir])

    join_into_single_part("gti_hatchback_body_shell", shell_pieces)

    gti_ws = build_loft_cage(
        "gti_ws",
        [
            [(-0.68, 0.892, 0.86), (0.0, 0.922, 0.88), (0.68, 0.892, 0.86)],
            [(-0.56, 1.420, 0.24), (0.0, 1.452, 0.25), (0.56, 1.420, 0.24)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.004,
        boundary_crease=0.75,
        expected_normal_t3d=(0.0, 0.7, 0.7),
    )
    gti_rg = build_loft_cage(
        "gti_rg",
        [
            [(-0.54, 1.38, -1.66), (0.0, 1.40, -1.68), (0.54, 1.38, -1.66)],
            [(-0.64, 0.94, -1.98), (0.0, 0.96, -2.01), (0.64, 0.94, -1.98)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.004,
        boundary_crease=0.75,
        expected_normal_t3d=(0.0, 0.5, -0.85),
    )
    gti_gl_parts = [gti_ws, gti_rg]
    for side, sx in (("left", 1), ("right", -1)):
        gti_gl_parts.append(
            build_loft_cage(
                f"gti_sg_{side}",
                [
                    [(sx * 0.74, 0.90, 0.78), (sx * 0.77, 0.93, -0.50), (sx * 0.73, 0.94, -1.66)],
                    [(sx * 0.58, 1.40, 0.22), (sx * 0.58, 1.41, -0.50), (sx * 0.56, 1.38, -1.58)],
                ],
                M["GLASS"],
                subsurf_levels=2,
                solidify_thickness=0.004,
                boundary_crease=0.75,
                expected_normal_t3d=(sx, 0.25, 0.0),
            )
        )
    join_into_single_part("gti_tinted_glazing", gti_gl_parts)

    build_gti_detroit_5hole_wheel("wheel_detroit_left", 1, M)
    build_gti_detroit_5hole_wheel("wheel_detroit_right", -1, M)

    export_glb(os.path.join(MODELS_DIR, "vw_golf6_gti_blender.glb"))


# ==============================================================================
# 4. AUDI R8 5.2 FSI V10 QUATTRO (TYP 42) — FULL STANDALONE 56-PART BLENDER .GLB
# ==============================================================================

def generate_audi_r8_v10_full_glb():
    reset_scene()
    M = create_standard_palette((0.80, 0.84, 0.89, 1.0))  # Suzuka Grey Metallic

    FRONT_Z = 1.33
    REAR_Z = -1.32
    WHEEL_Y = 0.330
    TRACK_X = 0.835

    sill_l = make_box_t3d("asf_l", (0.76, 0.18, 0.0), (0.10, 0.09, 2.55), M["CAST_ALU"], bevel_width=0.008)
    sill_r = make_box_t3d("asf_r", (-0.76, 0.18, 0.0), (0.10, 0.09, 2.55), M["CAST_ALU"], bevel_width=0.008)
    floor_p = make_box_t3d("asf_flr", (0.0, 0.15, 0.05), (1.46, 0.025, 2.40), M["DARK_ALU"])
    cradle = make_box_t3d("asf_cradle", (0.0, 0.22, -0.92), (0.86, 0.04, 1.05), M["CAST_ALU"])
    join_into_single_part("body_Châssis_Audi_Space_Frame_Aluminium_ASF", [sill_l, sill_r, floor_p, cradle])

    v10_blk = make_box_t3d("v10_blk", (0.0, 0.38, -0.76), (0.34, 0.24, 0.62), M["CAST_ALU"], bevel_width=0.015)
    join_into_single_part("engine_Bloc_Moteur_Central_V10_5.2_FSI_525ch", [v10_blk])

    make_box_t3d("engine_Culasse_DOHC_20V_V10_Banc_Gauche", (0.17, 0.50, -0.76), (0.16, 0.11, 0.60), M["CAST_ALU"], bevel_width=0.010)
    make_box_t3d("engine_Culasse_DOHC_20V_V10_Banc_Droit", (-0.17, 0.50, -0.76), (0.16, 0.11, 0.60), M["CAST_ALU"], bevel_width=0.010)
    make_box_t3d("engine_Plénum_Admission_FSI_Rouge_V10_Gauche", (0.13, 0.61, -0.76), (0.14, 0.075, 0.58), M["GTI_RED"], bevel_width=0.014)
    make_box_t3d("engine_Plénum_Admission_FSI_Rouge_V10_Droit", (-0.13, 0.61, -0.76), (0.14, 0.075, 0.58), M["GTI_RED"], bevel_width=0.014)
    make_box_t3d("oil_Carter_Sec_Magnésium_et_Réservoir_Huile_V10", (0.0, 0.23, -0.76), (0.32, 0.06, 0.58), M["DARK_ALU"], bevel_width=0.008)
    make_cyl_t3d("engine_Boîte_Auto_R_tronic_6_Rapports_Quattro", (0.0, 0.36, -1.34), 0.14, 0.12, 0.54, axis="Z", segments=28, mat=M["CAST_ALU"], bevel_width=0.008)
    make_box_t3d("timing_Distribution_Arrière_Chaînes_Simplex_V10", (0.0, 0.44, -0.43), (0.36, 0.24, 0.055), M["DARK_ALU"], bevel_width=0.006)

    hdr_l = make_tube_curve_t3d("hdr_l", [(0.24, 0.45, -0.55), (0.32, 0.35, -0.95), (0.28, 0.34, -1.55)], 0.032, M["BRONZE_EXHAUST"])
    hdr_r = make_tube_curve_t3d("hdr_r", [(-0.24, 0.45, -0.55), (-0.32, 0.35, -0.95), (-0.28, 0.34, -1.55)], 0.032, M["BRONZE_EXHAUST"])
    join_into_single_part("turbo_Collecteurs_Échappement_Inox_5_en_1_V10", [hdr_l, hdr_r])

    muf = make_box_t3d("r8_muf", (0.0, 0.36, -1.78), (0.86, 0.16, 0.24), M["CAST_ALU"], bevel_width=0.02)
    t1 = make_cyl_t3d("r8_tip_l1", (0.52, 0.30, -2.06), 0.042, 0.042, 0.14, axis="Z", mat=M["CHROME"])
    t2 = make_cyl_t3d("r8_tip_l2", (0.42, 0.30, -2.06), 0.042, 0.042, 0.14, axis="Z", mat=M["CHROME"])
    t3 = make_cyl_t3d("r8_tip_r1", (-0.52, 0.30, -2.06), 0.042, 0.042, 0.14, axis="Z", mat=M["CHROME"])
    t4 = make_cyl_t3d("r8_tip_r2", (-0.42, 0.30, -2.06), 0.042, 0.042, 0.14, axis="Z", mat=M["CHROME"])
    join_into_single_part("exhaust_Silencieux_Sport_Titane_et_Quadruple_Sortie_R8", [muf, t1, t2, t3, t4])

    rad_l = make_box_t3d("rad_l", (0.52, 0.36, 1.88), (0.28, 0.24, 0.05), M["CAST_ALU"])
    rad_r = make_box_t3d("rad_r", (-0.52, 0.36, 1.88), (0.28, 0.24, 0.05), M["CAST_ALU"])
    join_into_single_part("coolant_Double_Radiateur_Frontal_G12_Gauche_Droit", [rad_l, rad_r])
    make_box_t3d("ac_Condenseur_et_Compresseur_Climatisation_R134a", (0.0, 0.36, 1.92), (0.56, 0.24, 0.035), M["DARK_ALU"])
    make_box_t3d("elec_Batterie_Avant_et_Double_Calculateur_Bosch_MED9.1", (0.0, 0.38, 1.56), (0.34, 0.18, 0.22), M["BLACK_TRIM"], bevel_width=0.008)

    for lbl, sx in (("Gauche", 1), ("Droit", -1)):
        r8_hl_h = make_box_t3d(f"r8_hlh_{lbl}", (sx * 0.62, 0.54, 1.90), (0.28, 0.085, 0.18), M["GLOSS_BLACK"], bevel_width=0.014, rot_t3d=(0, -sx * 0.22, 0))
        r8_hl_p1 = make_cyl_t3d(f"r8_hlp1_{lbl}", (sx * 0.66, 0.548, 1.93), 0.026, 0.022, 0.028, axis="Z", segments=22, mat=M["DRL_LED"])
        r8_hl_p2 = make_cyl_t3d(f"r8_hlp2_{lbl}", (sx * 0.56, 0.545, 1.97), 0.024, 0.020, 0.028, axis="Z", segments=22, mat=M["DRL_LED"])
        r8_hl_drl = make_tube_curve_t3d(
            f"r8_hldrl_{lbl}",
            [(sx * 0.48, 0.515, 2.02), (sx * 0.62, 0.508, 1.97), (sx * 0.75, 0.535, 1.88)],
            0.0055,
            M["DRL_LED"],
        )
        r8_hl_lens = make_box_t3d(f"r8_hll_{lbl}", (sx * 0.62, 0.542, 1.92), (0.286, 0.090, 0.16), M["GLASS_CLEAR"], bevel_width=0.018, rot_t3d=(0, -sx * 0.22, 0))
        join_into_single_part(f"phare_Projecteur_Full_LED_Audi_R8_{lbl}", [r8_hl_h, r8_hl_p1, r8_hl_p2, r8_hl_drl, r8_hl_lens])

    for lbl, sx in (("Gauche", 1), ("Droit", -1)):
        r8_tl_b = make_box_t3d(f"r8_tlb_{lbl}", (sx * 0.56, 0.64, -2.01), (0.34, 0.16, 0.06), M["GLOSS_BLACK"], bevel_width=0.010)
        r8_tl_r = make_box_t3d(f"r8_tlr_{lbl}", (sx * 0.56, 0.69, -2.035), (0.32, 0.065, 0.025), M["TAIL_LED"], bevel_width=0.008)
        join_into_single_part(f"feu_Optique_Arrière_LED_et_Grille_Thermique_{lbl}", [r8_tl_b, r8_tl_r])

    # R8 Sport Cockpit (2 Nappa Leather Bucket Seats + Center Tunnel + Flat-Bottom Steering Wheel)
    r8_dash = make_box_t3d("r8_dash", (0.0, 0.66, 0.68), (1.26, 0.24, 0.34), M["BLACK_TRIM"], bevel_width=0.02)
    r8_sw = make_torus_ring_t3d("r8_sw", (0.36, 0.72, 0.44), 0.155, 0.016, "Z", M["BLACK_TRIM"])
    r8_s1 = make_box_t3d("r8_seat_l", (0.36, 0.48, -0.08), (0.44, 0.56, 0.42), M["BLACK_TRIM"], bevel_width=0.03, rot_t3d=(-0.22, 0, 0))
    r8_s2 = make_box_t3d("r8_seat_r", (-0.36, 0.48, -0.08), (0.44, 0.56, 0.42), M["BLACK_TRIM"], bevel_width=0.03, rot_t3d=(-0.22, 0, 0))
    join_into_single_part("body_Habitacle_Baquets_Sport_et_Cockpit_Audi_R8", [r8_dash, r8_sw, r8_s1, r8_s2])

    for code, lbl, sx, az in (("AVG", "AVG", 1, FRONT_Z), ("AVD", "AVD", -1, FRONT_Z), ("ARG", "ARG", 1, REAR_Z), ("ARD", "ARD", -1, REAR_Z)):
        wb1 = make_tube_curve_t3d(f"wb1_{code}", [(sx * 0.36, 0.26, az + 0.12), (sx * 0.74, 0.27, az), (sx * 0.36, 0.26, az - 0.12)], 0.014, M["CAST_ALU"])
        wb2 = make_tube_curve_t3d(f"wb2_{code}", [(sx * 0.38, 0.44, az + 0.10), (sx * 0.72, 0.43, az), (sx * 0.38, 0.44, az - 0.10)], 0.013, M["CAST_ALU"])
        dmp = make_cyl_t3d(f"dmp_{code}", (sx * 0.54, 0.44, az), 0.024, 0.024, 0.34, axis="Y", mat=M["GTI_RED"])
        join_into_single_part(f"susp_Double_Triangulation_Magnetic_Ride_{lbl}", [wb1, wb2, dmp])

        disc = make_cyl_t3d(f"cer_{code}", (sx * (TRACK_X - 0.03), WHEEL_Y, az), 0.190, 0.190, 0.034, axis="X", segments=36, mat=M["CERAMIC_DISC"], bevel_width=0.002)
        cal = make_box_t3d(f"cal_{code}", (sx * (TRACK_X - 0.02), WHEEL_Y + 0.06, az - 0.12), (0.075, 0.13, 0.09), M["GTI_RED"], bevel_width=0.008)
        join_into_single_part(f"brake_Disque_Carbone_Céramique_380mm_{lbl}", [disc, cal])

        whl = build_sline_5twin_wheel(f"wheel_Roue_Forgée_19p_Audi_R8_V10_{lbl}", sx, M)
        whl.location = bco(sx * TRACK_X, WHEEL_Y, az)

        for b in range(5):
            la = (b / 5.0) * math.pi * 2.0 + math.pi / 5.0
            by = WHEEL_Y + math.sin(la) * 0.056
            bz = az + math.cos(la) * 0.056
            make_cyl_t3d(
                f"bolt_Boulon_Titane_M14_Roue_{lbl}_{b+1}",
                (sx * (TRACK_X + 0.088), by, bz),
                0.009,
                0.009,
                0.026,
                axis="X",
                segments=6,
                mat=M["DARK_ALU"],
            )

    r8_hood = build_loft_cage(
        "body_Capot_Coffre_Avant_Profilé_Audi_R8",
        [
            [(-0.74, 0.785, 0.92), (-0.37, 0.802, 0.94), (0.0, 0.812, 0.95), (0.37, 0.802, 0.94), (0.74, 0.785, 0.92)],
            [(-0.70, 0.720, 1.48), (-0.35, 0.735, 1.51), (0.0, 0.742, 1.53), (0.35, 0.735, 1.51), (0.70, 0.720, 1.48)],
            [(-0.50, 0.585, 2.02), (-0.25, 0.595, 2.06), (0.0, 0.600, 2.08), (0.25, 0.595, 2.06), (0.50, 0.585, 2.02)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.006,
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 1.0, 0.2),
    )
    join_into_single_part("body_Capot_Coffre_Avant_Profilé_Audi_R8", [r8_hood])

    r8_fb = build_loft_cage(
        "r8_fb_raw",
        [
            [(-0.90, 0.15, 1.66), (-0.56, 0.14, 2.06), (0.0, 0.14, 2.16), (0.56, 0.14, 2.06), (0.90, 0.15, 1.66)],
            [(-0.91, 0.52, 1.66), (-0.54, 0.57, 2.05), (0.0, 0.585, 2.12), (0.54, 0.57, 2.05), (0.91, 0.52, 1.66)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.014,
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 0.1, 1.0),
    )
    c_r8_fl = make_wheel_arch_cutter("c_r8_fl", 1, FRONT_Z, WHEEL_Y, radius=0.368)
    c_r8_fr = make_wheel_arch_cutter("c_r8_fr", -1, FRONT_Z, WHEEL_Y, radius=0.368)
    apply_boolean_diff(r8_fb, c_r8_fl, solver="EXACT")
    apply_boolean_diff(r8_fb, c_r8_fr, solver="EXACT")
    bake_and_remove_cutters([r8_fb], [c_r8_fl, c_r8_fr])
    r8_sf = make_box_t3d("r8_sf", (0.0, 0.35, 2.11), (0.64, 0.32, 0.03), M["GLOSS_BLACK"], bevel_width=0.006)
    r8_intake_l = make_box_t3d("r8_int_l", (0.60, 0.31, 2.03), (0.30, 0.18, 0.04), M["GLOSS_BLACK"], bevel_width=0.005, rot_t3d=(0, -0.22, 0))
    r8_intake_r = make_box_t3d("r8_int_r", (-0.60, 0.31, 2.03), (0.30, 0.18, 0.04), M["GLOSS_BLACK"], bevel_width=0.005, rot_t3d=(0, 0.22, 0))
    r8_lip = make_box_t3d("r8_lip", (0.0, 0.135, 2.14), (1.16, 0.022, 0.08), M["CARBON"], bevel_width=0.004)
    r8_fb_parts = [r8_fb, r8_sf, r8_intake_l, r8_intake_r, r8_lip]
    for r in range(4):
        r8_fb_parts.append(make_torus_ring_t3d(f"r8_ring_{r}", ((r - 1.5) * 0.042, 0.598, 2.065), 0.028, 0.0045, "Y", M["CHROME"]))
    join_into_single_part("body_Bouclier_Avant_R8_Singleframe_et_Lame_Carbone", r8_fb_parts)

    r8_roof = build_loft_cage(
        "r8_roof",
        [
            [(-0.56, 1.22, 0.32), (0.0, 1.252, 0.34), (0.56, 1.22, 0.32)],
            [(-0.56, 1.23, -0.25), (0.0, 1.258, -0.25), (0.56, 1.23, -0.25)],
            [(-0.52, 1.12, -0.95), (0.0, 1.15, -0.95), (0.52, 1.12, -0.95)],
        ],
        M["BODY_PAINT"],
        subsurf_levels=2,
        solidify_thickness=0.008,
        boundary_crease=0.95,
        expected_normal_t3d=(0.0, 1.0, 0.0),
    )
    r8_shell_parts = [r8_roof]
    for side, sx in (("G", 1), ("D", -1)):
        flank = build_loft_cage(
            f"r8_flank_{side}",
            [
                [(sx * 0.88, 0.16, -2.02), (sx * 0.92, 0.16, -1.32), (sx * 0.90, 0.16, 0.0), (sx * 0.91, 0.16, 0.92), (sx * 0.92, 0.16, 1.48), (sx * 0.86, 0.16, 1.88)],
                [(sx * 0.93, 0.52, -2.02), (sx * 0.95, 0.55, -1.32), (sx * 0.92, 0.50, 0.0), (sx * 0.92, 0.52, 0.92), (sx * 0.94, 0.54, 1.48), (sx * 0.84, 0.52, 1.92)],
                [(sx * 0.84, 0.78, -2.00), (sx * 0.90, 0.82, -1.32), (sx * 0.86, 0.80, 0.0), (sx * 0.74, 0.785, 0.92), (sx * 0.70, 0.720, 1.48), (sx * 0.76, 0.585, 1.90)],
            ],
            M["BODY_PAINT"],
            subsurf_levels=2,
            solidify_thickness=0.012,
            crease_rows={1: 0.82},
            boundary_crease=0.95,
            expected_normal_t3d=(sx, 0.18, 0.0),
        )
        c1 = make_wheel_arch_cutter(f"r8_c1_{side}", sx, FRONT_Z, WHEEL_Y, radius=0.370)
        c2 = make_wheel_arch_cutter(f"r8_c2_{side}", sx, REAR_Z, WHEEL_Y, radius=0.370)
        apply_boolean_diff(flank, c1, solver="EXACT")
        apply_boolean_diff(flank, c2, solver="EXACT")
        bake_and_remove_cutters([flank], [c1, c2])
        ap = make_tube_curve_t3d(f"r8_ap_{side}", [(sx * 0.73, 0.785, 0.92), (sx * 0.64, 1.04, 0.60), (sx * 0.56, 1.22, 0.32)], 0.024, M["BODY_PAINT"])
        roof_rail = make_tube_curve_t3d(f"r8_rr_{side}", [(sx * 0.56, 1.22, 0.32), (sx * 0.56, 1.23, -0.25), (sx * 0.52, 1.12, -0.95)], 0.022, M["BODY_PAINT"])
        buttress = make_tube_curve_t3d(f"r8_bt_{side}", [(sx * 0.52, 1.12, -0.95), (sx * 0.62, 0.96, -1.55), (sx * 0.70, 0.79, -2.00)], 0.032, M["BODY_PAINT"])
        mir = make_box_t3d(f"r8_mir_{side}", (sx * 0.92, 0.86, 0.64), (0.14, 0.075, 0.10), M["CARBON"], bevel_width=0.02)
        r8_shell_parts.extend([flank, ap, roof_rail, buttress, mir])
    r8_rear_diff = make_box_t3d("r8_rdiff", (0.0, 0.24, -2.05), (1.36, 0.14, 0.08), M["CARBON"], bevel_width=0.008)
    r8_shell_parts.append(r8_rear_diff)
    join_into_single_part("body_Carrosserie_Coupé_Supercar_Audi_R8_et_Diffuseur_Carbone", r8_shell_parts)

    for lbl, sx in (("Gauche", 1), ("Droite", -1)):
        sb = build_loft_cage(
            f"body_Sideblade_Carbone_Sigma_Écope_Admission_R8_{lbl}",
            [
                [(sx * 0.915, 0.20, -0.86), (sx * 0.925, 0.20, -0.34)],
                [(sx * 0.955, 0.62, -0.88), (sx * 0.935, 0.62, -0.38)],
                [(sx * 0.740, 1.04, -0.94), (sx * 0.580, 1.18, -0.44)],
            ],
            M["CARBON"],
            subsurf_levels=2,
            solidify_thickness=0.012,
            boundary_crease=0.95,
            expected_normal_t3d=(sx, 0.2, 0.0),
        )
        join_into_single_part(f"body_Sideblade_Carbone_Sigma_Écope_Admission_R8_{lbl}", [sb])

    r8_ws = build_loft_cage(
        "r8_ws",
        [
            [(-0.71, 0.785, 0.92), (0.0, 0.815, 0.95), (0.71, 0.785, 0.92)],
            [(-0.55, 1.22, 0.32), (0.0, 1.25, 0.34), (0.55, 1.22, 0.32)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.004,
        boundary_crease=0.92,
        expected_normal_t3d=(0.0, 0.75, 0.65),
    )
    r8_vitrine = build_loft_cage(
        "r8_v10_vitrine",
        [
            [(-0.50, 1.12, -0.95), (0.0, 1.145, -0.95), (0.50, 1.12, -0.95)],
            [(-0.54, 0.80, -1.96), (0.0, 0.82, -1.98), (0.54, 0.80, -1.96)],
        ],
        M["GLASS"],
        subsurf_levels=2,
        solidify_thickness=0.004,
        boundary_crease=0.92,
        expected_normal_t3d=(0.0, 0.85, -0.5),
    )
    r8_gl_parts = [r8_ws, r8_vitrine]
    for side, sx in (("G", 1), ("D", -1)):
        r8_sg = build_loft_cage(
            f"r8_sg_{side}",
            [
                [(sx * 0.73, 0.79, 0.82), (sx * 0.85, 0.80, 0.10), (sx * 0.87, 0.81, -0.42)],
                [(sx * 0.56, 1.21, 0.32), (sx * 0.56, 1.22, -0.18), (sx * 0.58, 1.17, -0.46)],
            ],
            M["GLASS"],
            subsurf_levels=2,
            solidify_thickness=0.004,
            boundary_crease=0.92,
            expected_normal_t3d=(sx, 0.35, 0.0),
        )
        r8_gl_parts.append(r8_sg)
    join_into_single_part("body_Pare_Brise_et_Vitrine_Panoramique_Moteur_V10", r8_gl_parts)

    export_glb(os.path.join(MODELS_DIR, "audi_r8_v10_blender.glb"))


if __name__ == "__main__":
    generate_audi_a5_coupe_glb()
    generate_vw_golf6_gti_glb()
    generate_audi_r8_v10_full_glb()
    print("[BLENDER GLB] All 3 VAG fleet .GLB assets generated successfully.")
