from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        if block.users == 0:
            bpy.data.materials.remove(block)


def import_glb(path: str) -> None:
    bpy.ops.import_scene.gltf(filepath=path)


def scene_bounds() -> tuple[Vector, Vector]:
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, world.x)
            mins.y = min(mins.y, world.y)
            mins.z = min(mins.z, world.z)
            maxs.x = max(maxs.x, world.x)
            maxs.y = max(maxs.y, world.y)
            maxs.z = max(maxs.z, world.z)
    return mins, maxs


def center_objects() -> None:
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mins, maxs = scene_bounds()
    center = (mins + maxs) * 0.5
    floor = mins.z
    for obj in objects:
        obj.location.x -= center.x
        obj.location.y -= center.y
        obj.location.z -= floor


def add_ground() -> None:
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0.0, 0.0, -0.025))
    plane = bpy.context.active_object
    material = bpy.data.materials.new("Ground")
    material.use_nodes = True
    bsdf = material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.78, 0.8, 0.84, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92
    plane.data.materials.append(material)


def apply_clay_material() -> None:
    material = bpy.data.materials.new("Clay")
    material.use_nodes = True
    bsdf = material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.46, 0.48, 0.54, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    bsdf.inputs["Specular IOR Level"].default_value = 0.28
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        if obj.name.lower().startswith("plane"):
            continue
        obj.data.materials.clear()
        obj.data.materials.append(material)


def add_camera_and_lights() -> None:
    camera_data = bpy.data.cameras.new("PreviewCamera")
    camera = bpy.data.objects.new("PreviewCamera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (2.9, -3.15, 2.1)
    camera.rotation_euler = (math.radians(67), 0.0, math.radians(38))
    bpy.context.scene.camera = camera

    for name, energy, location, rotation in (
        ("KeyLight", 850, (2.2, -2.4, 3.0), (58, 0, 28)),
        ("FillLight", 250, (-2.2, -1.6, 2.4), (68, 0, -45)),
        ("RimLight", 420, (-1.0, 2.1, 2.7), (115, 0, 180)),
    ):
        light_data = bpy.data.lights.new(name, type="AREA")
        light_data.energy = energy
        light = bpy.data.objects.new(name, light_data)
        bpy.context.scene.collection.objects.link(light)
        light.location = location
        light.rotation_euler = tuple(math.radians(angle) for angle in rotation)


def configure_render(output_path: str) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = output_path
    scene.render.film_transparent = False
    scene.view_settings.exposure = -1.2
    scene.view_settings.gamma = 1.0
    world = bpy.data.worlds["World"]
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs[0].default_value = (0.56, 0.58, 0.63, 1.0)
    background.inputs[1].default_value = 0.18


def main() -> None:
    args = sys.argv
    if "--" not in args:
        raise SystemExit("Usage: blender --python blender_mesh_preview.py -- <input.glb> <output.png>")
    extra = args[args.index("--") + 1 :]
    if len(extra) != 2:
        raise SystemExit("Expected input and output paths")
    input_path, output_path = extra
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    reset_scene()
    import_glb(input_path)
    center_objects()
    add_ground()
    apply_clay_material()
    add_camera_and_lights()
    configure_render(output_path)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
