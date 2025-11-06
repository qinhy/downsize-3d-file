import os
import argparse
from pathlib import Path

# Default backend: Open3D
import open3d as o3d

def _clean_mesh(m):
    # Optional cleanup to avoid writer warnings and tiny artifacts
    m.remove_degenerate_triangles()
    m.remove_duplicated_triangles()
    m.remove_duplicated_vertices()
    m.remove_non_manifold_edges()
    m.remove_unreferenced_vertices()
    return m

def simplify_obj_open3d(input_obj: str, output_obj: str, reduction_ratio: float = 0.5, target_faces: int | None = None):
    """Simplify OBJ using Open3D (fast, simple). May not fully preserve per-face materials/groups."""
    mesh = o3d.io.read_triangle_mesh(input_obj)
    if not mesh.has_triangles():
        raise ValueError(f"'{input_obj}' has no triangles.")

    tri_count = len(mesh.triangles)
    if tri_count == 0:
        raise ValueError(f"'{input_obj}' has 0 triangles.")

    if target_faces is None:
        target_faces = max(4, int(tri_count * float(reduction_ratio)))
    else:
        target_faces = max(4, int(target_faces))

    # Decimate
    simplified = mesh.simplify_quadric_decimation(target_faces)
    _clean_mesh(simplified)

    if not simplified.has_vertex_normals():
        simplified.compute_vertex_normals()

    # Write OBJ
    ok = o3d.io.write_triangle_mesh(output_obj, simplified)
    if not ok:
        raise RuntimeError(f"Failed to write '{output_obj}'")

    print(f"[Open3D] '{input_obj}' : {tri_count} -> {len(simplified.triangles)} faces -> '{output_obj}'")

def simplify_obj_pymeshlab(input_obj: str, output_obj: str, reduction_ratio: float = 0.5, target_faces: int | None = None):
    """
    Simplify OBJ using pymeshlab (MeshLab engine). Better at preserving UVs/materials.
    pip install pymeshlab
    """
    try:
        import pymeshlab as ml
    except Exception as e:
        raise RuntimeError("pymeshlab not installed. Install with 'pip install pymeshlab' "
                           "or use the Open3D backend.") from e

    ms = ml.MeshSet()
    ms.load_new_mesh(input_obj)
    m = ms.current_mesh()
    tri_count = m.face_number()

    if tri_count == 0:
        raise ValueError(f"'{input_obj}' has 0 faces.")

    if target_faces is None:
        target_faces = max(4, int(tri_count * float(reduction_ratio)))
    else:
        target_faces = max(4, int(target_faces))

    # Quadric edge collapse with texture/attrib preservation when possible
    ms.meshing_decimation_quadric_edge_collapse(
        targetfacenum=target_faces,
        preserveboundary=True,
        preservenormal=True,
        preservetopology=True,
        optimalplacement=True,
        planarquadric=True,
        qualitythr=0.3  # adjust if needed
    )

    # Save. By default MeshLab will keep mtllib/vt if present.
    ms.save_current_mesh(output_obj, save_face_color=True, save_wedge_texcoord=True, save_vertex_normal=True)
    print(f"[pymeshlab] '{input_obj}' : {tri_count} -> {ms.current_mesh().face_number()} faces -> '{output_obj}'")

def simplify_obj(input_obj: str,
                 output_obj: str | None = None,
                 reduction_ratio: float = 0.5,
                 target_faces: int | None = None,
                 prefer_pymeshlab: bool = False):
    """
    High-level API. Uses pymeshlab if requested & available, otherwise Open3D.
    """
    input_obj = str(input_obj)
    if output_obj is None:
        stem = os.path.splitext(input_obj)[0]
        output_obj = f"{stem}.reduced.obj"

    if prefer_pymeshlab:
        try:
            simplify_obj_pymeshlab(input_obj, output_obj, reduction_ratio, target_faces)
            return output_obj
        except Exception as e:
            print(f"[pymeshlab] Falling back to Open3D due to: {e}")

    simplify_obj_open3d(input_obj, output_obj, reduction_ratio, target_faces)
    return output_obj

def simplify_objs(folder: str,
                  reduction_ratio: float = 0.5,
                  target_faces: int | None = None,
                  suffix: str = ".reduced.obj",
                  prefer_pymeshlab: bool = False):
    """
    Batch-simplify every .obj in a folder (non-recursive).
    """
    folder = Path(folder)
    for entry in sorted(folder.iterdir()):
        if entry.is_file() and entry.suffix.lower() == ".obj":
            out = entry.with_name(entry.stem + suffix)
            try:
                simplify_obj(str(entry), str(out), reduction_ratio, target_faces, prefer_pymeshlab)
            except Exception as e:
                print(f"[ERROR] {entry.name}: {e}")

def _cli():
    p = argparse.ArgumentParser(description="Reduce/decimate Wavefront OBJ meshes.")
    p.add_argument("input", help="Input .obj file OR a folder of .obj files")
    p.add_argument("-o", "--output", help="Output .obj file (single-file mode).")
    p.add_argument("-r", "--ratio", type=float, default=0.5, help="Target reduction ratio (0..1).")
    p.add_argument("-f", "--faces", type=int, default=None, help="Target face count (overrides --ratio).")
    p.add_argument("--pymeshlab", action="store_true", help="Prefer pymeshlab backend if available.")
    p.add_argument("--batch", action="store_true", help="Treat 'input' as a folder and process all .obj files.")
    p.add_argument("--suffix", default=".reduced.obj", help="Output suffix for batch mode.")
    args = p.parse_args()

    if args.batch:
        simplify_objs(args.input, args.ratio, args.faces, args.suffix, args.pymeshlab)
    else:
        simplify_obj(args.input, args.output, args.ratio, args.faces, args.pymeshlab)

if __name__ == "__main__":
    _cli()


# # 10% of original triangles
# python simplifyOBJ.py your_model.obj -r 0.10

# # Or target an absolute face count
# python simplifyOBJ.py your_model.obj --faces 25000

# # Reduce every .obj in the current folder to 1% faces
# python simplifyOBJ.py . --batch -r 0.01

# # Prefer pymeshlab for better UV/material preservation
# python simplifyOBJ.py . --batch -r 0.1 --pymeshlab
