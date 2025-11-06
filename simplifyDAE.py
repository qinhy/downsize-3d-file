import xml.etree.ElementTree as ET
import random
import xml.etree.ElementTree as ET
import numpy as np
from stl import mesh as stlmesh
import os
import open3d as o3d


def simplify_dae(file_path, output_path, vertex_reduction_ratio=0.1, triangle_reduction_ratio=0.1, by_stls=None,
                 namespaces = {'': 'http://www.collada.org/2008/03/COLLADASchema'}):
    # Parse the XML tree from the DAE file
    tree = ET.parse(file_path)
    root = tree.getroot()

    # Find all geometry nodes
    geometries = root.findall(".//geometry", namespaces)

    # Iterate through each geometry node
    for geom_index, geometry in enumerate(geometries):
        geometry_id = geometry.get('id')
        mesh = geometry.find(".//mesh", namespaces)

        
        if mesh is not None:
            # Simplify float_array (vertices)
            positions_source = mesh.find(".//source[@id]", namespaces)
            float_array = positions_source.find(".//float_array", namespaces)
            triangles = mesh.find(".//triangles", namespaces)
            if len(triangles)==0: continue

            print(mesh)

            # Simplify the triangles section
            p_element = triangles.find(".//p", namespaces)
            # Get original triangle indices
            triangle_indices = list(map(int, p_element.text.strip().split()))

            # Get the original vertex positions
            positions = list(map(float, float_array.text.strip().split()))
            
            if by_stls:

                simplified_file = f'{by_stls}/simplified_geometry_{geom_index}_{geometry_id}.stl'

                # Read the triangle mesh
                reduced_mesh = o3d.io.read_triangle_mesh(simplified_file)
                if not reduced_mesh.has_vertices():
                    raise ValueError(f"Failed to read vertices from {simplified_file}")

                # Extract vertices and triangles
                reduced_vertex = np.asarray(reduced_mesh.vertices)
                reduced_triangles = np.asarray(reduced_mesh.triangles).flatten().tolist()

                # Count vertices and triangles
                reduced_vertex_count = int(len(reduced_vertex))
                reduced_positions = reduced_vertex.flatten().tolist()

                # Use actual triangle indices from the mesh
                reduced_triangle_indices = reduced_triangles
                reduced_triangle_count = len(reduced_triangle_indices) // 3

            else:
                raise ValueError('only support by stl files!')

            # Update the float_array text and count
            float_array.text = ' '.join(map(lambda p:f'{p:.3f}', reduced_positions))
            float_array.attrib['count'] = str(len(reduced_positions))

            # Update the <p> element and triangle count
            p_element.text = ' '.join(map(str, reduced_triangle_indices))
            triangles.attrib['count'] = str(reduced_triangle_count)

            # Update the accessor count to 303039 if it exists
            accessor_node = positions_source.find(".//technique_common", namespaces
                                              ).find(".//accessor", namespaces)
            if accessor_node is not None:
                accessor_node.attrib['count'] = float_array.attrib['count']

    # Write the modified XML tree to a new DAE file
    tree.write(output_path, xml_declaration=True, encoding='utf-8')
    with open(output_path,'r') as f:data = f.read()
    with open(output_path,'w') as f:f.write(data.replace("ns0:","").replace(" />","/>"))

def simplify_dae_to_stl(dae_file = 'path_to_your_file.dae', namespaces = {'': 'http://www.collada.org/2008/03/COLLADASchema'}):
    tree = ET.parse(dae_file)
    root = tree.getroot()

    # Define namespaces (COLLADA typically uses namespaces)

    # Find all geometry nodes
    geometries = root.findall(".//geometry", namespaces)

    # Iterate through each geometry node
    for geom_index, geometry in enumerate(geometries):
        geometry_id = geometry.get('id')
        mesh = geometry.find(".//mesh", namespaces)        
        if mesh is None:continue

        # Simplify float_array (vertices)
        positions_source = mesh.find(".//source[@id]", namespaces)
        float_array = positions_source.find(".//float_array", namespaces)
        
        positions = np.fromstring(float_array.text, sep=' ')

        # Reshape the positions into (x, y, z) triplets
        vertices = positions.reshape((-1, 3))

        # Extract the triangle indices
        triangles_element = geometry.find('.//triangles', namespaces)
        if triangles_element is None:
            print(f"No triangles found for geometry {geometry_id}")
            continue

        triangle_indices_text = triangles_element.find('.//p', namespaces).text
        triangle_indices = np.fromstring(triangle_indices_text, sep=' ', dtype=int)

        # Reshape the indices into groups of 3 (triangles)
        triangles = triangle_indices.reshape((-1, 3))

        # Create an empty mesh for the STL
        geom_mesh = stlmesh.Mesh(np.zeros(triangles.shape[0], dtype=stlmesh.Mesh.dtype))

        # Fill the mesh data
        for i, triangle in enumerate(triangles):
            for j in range(3):
                geom_mesh.vectors[i][j] = vertices[triangle[j]]

        # Save the mesh to an STL file, using the geometry ID or index
        output_file = f'geometry_{geom_index}_{geometry_id}.stl'
        geom_mesh.save(output_file)

        print(f"STL file has been saved as '{output_file}'")

    print("All geometries have been processed.")

# Function to simplify an STL file and save the simplified version
def simplify_stl(input_stl, output_stl, target_reduction=0.5):
    # Load the STL file using Open3D
    mesh = o3d.io.read_triangle_mesh(input_stl)
    
    # Check if the mesh has triangles
    if not mesh.has_triangles():
        print(f"Mesh '{input_stl}' does not have triangles and cannot be simplified.")
        return
    
    # Compute the target number of triangles after simplification
    original_triangle_count = len(mesh.triangles)
    target_triangle_count = int(original_triangle_count * target_reduction)

    # Perform simplification (decimation)
    simplified_mesh = mesh.simplify_quadric_decimation(target_triangle_count)
    simplified_mesh = o3d.geometry.TriangleMesh.compute_triangle_normals(simplified_mesh)
    
    # Save the simplified mesh back to an STL file
    o3d.io.write_triangle_mesh(output_stl, simplified_mesh)
    
    print(f"Simplified '{input_stl}' from {original_triangle_count} to {target_triangle_count} triangles and saved as '{output_stl}'")


# Directory where your STL files are stored

def simplify_stls(stl_directory = 'path_to_your_stl_files_directory', target_reduction=0.1):
    # Iterate through all STL files in the directory
    for filename in os.listdir(stl_directory):
        if filename.endswith('.stl'):
            input_stl_path = os.path.join(stl_directory, filename)
            output_stl_path = os.path.join(stl_directory, f'simplified_{filename}')

            # Simplify the STL file
            simplify_stl(input_stl_path, output_stl_path, target_reduction=target_reduction)


# Example usage
target_reduction=0.01
simplify_dae_to_stl('zx75us_5b_real.ver2.dae',namespaces = {'': 'http://www.collada.org/2008/03/COLLADASchema'})
simplify_stls('./', target_reduction=target_reduction)
simplify_dae('zx75us_5b_real.ver2.dae', 'zx75us_5b_real.dae', by_stls='./',
             vertex_reduction_ratio=target_reduction, triangle_reduction_ratio=target_reduction,
             namespaces = {'': 'http://www.collada.org/2008/03/COLLADASchema'})
# simplify_dae_to_stl('zx75us_5b_real.small.dae',namespaces = {'': 'http://www.collada.org/2008/03/COLLADASchema'})
# simplify_stls('./')
