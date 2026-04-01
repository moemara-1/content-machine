from __future__ import annotations

import textwrap
from pathlib import Path


def build_blender_driver_script(scene_name: str) -> str:
    safe_scene_name = sanitize_comment(scene_name)
    return (
        f"# Auto-generated Blender driver for: {safe_scene_name}\n"
        + textwrap.dedent(
            """
            from __future__ import annotations

            import argparse
            import json
            import math
            import sys
            from pathlib import Path


            def parse_args() -> argparse.Namespace:
                parser = argparse.ArgumentParser(description="TikTok content engine Blender driver")
                parser.add_argument("--payload", required=True, help="Path to the render payload JSON")
                cli_args = sys.argv
                if "--" in cli_args:
                    cli_args = cli_args[cli_args.index("--") + 1 :]
                else:
                    cli_args = []
                return parser.parse_args(cli_args)


            def rgba(values, alpha=1.0):
                if not values:
                    return (1.0, 1.0, 1.0, alpha)
                if len(values) == 4:
                    return tuple(values)
                return (float(values[0]), float(values[1]), float(values[2]), alpha)


            def clear_scene(bpy_module) -> None:
                bpy_module.ops.object.select_all(action="SELECT")
                bpy_module.ops.object.delete(use_global=False)
                for datablock in list(bpy_module.data.meshes):
                    bpy_module.data.meshes.remove(datablock)
                for datablock in list(bpy_module.data.materials):
                    if datablock.users == 0:
                        bpy_module.data.materials.remove(datablock)


            def set_world_background(bpy_module, color):
                world = bpy_module.context.scene.world
                world.use_nodes = True
                background = world.node_tree.nodes.get("Background")
                if background is not None:
                    background.inputs[0].default_value = rgba(color)
                    background.inputs[1].default_value = 0.35


            def make_principled_material(
                bpy_module,
                name,
                color,
                roughness=0.2,
                metallic=0.0,
                emission_strength=0.0,
                coat=0.0,
            ):
                material = bpy_module.data.materials.new(name=name)
                material.use_nodes = True
                nodes = material.node_tree.nodes
                links = material.node_tree.links
                for node in list(nodes):
                    nodes.remove(node)

                output = nodes.new(type="ShaderNodeOutputMaterial")
                output.location = (400, 0)
                shader = nodes.new(type="ShaderNodeBsdfPrincipled")
                shader.location = (120, 0)
                shader.inputs["Base Color"].default_value = rgba(color)
                shader.inputs["Roughness"].default_value = roughness
                shader.inputs["Metallic"].default_value = metallic
                shader.inputs["Specular IOR Level"].default_value = 0.6
                if "Coat Weight" in shader.inputs:
                    shader.inputs["Coat Weight"].default_value = coat
                if "Coat Roughness" in shader.inputs:
                    shader.inputs["Coat Roughness"].default_value = max(roughness * 0.65, 0.03)

                if emission_strength > 0:
                    shader.inputs["Emission Color"].default_value = rgba(color)
                    shader.inputs["Emission Strength"].default_value = emission_strength

                links.new(shader.outputs["BSDF"], output.inputs["Surface"])
                return material


            def make_backdrop_material(bpy_module, name, top_color, bottom_color):
                material = bpy_module.data.materials.new(name=name)
                material.use_nodes = True
                nodes = material.node_tree.nodes
                links = material.node_tree.links
                for node in list(nodes):
                    nodes.remove(node)

                output = nodes.new(type="ShaderNodeOutputMaterial")
                output.location = (520, 0)
                shader = nodes.new(type="ShaderNodeBsdfPrincipled")
                shader.location = (260, 0)
                shader.inputs["Roughness"].default_value = 0.16
                shader.inputs["Specular IOR Level"].default_value = 0.55

                gradient = nodes.new(type="ShaderNodeTexGradient")
                gradient.location = (-240, 30)
                texcoord = nodes.new(type="ShaderNodeTexCoord")
                texcoord.location = (-620, 30)
                mapping = nodes.new(type="ShaderNodeMapping")
                mapping.location = (-430, 30)
                mapping.inputs["Rotation"].default_value[2] = math.radians(90)
                ramp = nodes.new(type="ShaderNodeValToRGB")
                ramp.location = (0, 30)
                ramp.color_ramp.elements[0].color = rgba(bottom_color)
                ramp.color_ramp.elements[1].color = rgba(top_color)

                links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])
                links.new(mapping.outputs["Vector"], gradient.inputs["Vector"])
                links.new(gradient.outputs["Color"], ramp.inputs["Fac"])
                links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
                links.new(shader.outputs["BSDF"], output.inputs["Surface"])
                return material


            def assign_material(obj, material):
                if obj.data.materials:
                    obj.data.materials[0] = material
                else:
                    obj.data.materials.append(material)


            def smooth(obj):
                try:
                    if hasattr(obj.data, "polygons"):
                        for polygon in obj.data.polygons:
                            polygon.use_smooth = True
                except Exception:
                    pass


            def add_bevel_modifier(obj, width=0.03, segments=3):
                try:
                    modifier = obj.modifiers.new(name="Bevel", type="BEVEL")
                    modifier.width = width
                    modifier.segments = segments
                except Exception:
                    pass


            def add_camera_and_lights(bpy_module, scene_profile):
                focus_height = float(scene_profile.get("focus_height", 2.25))
                camera_distance = float(scene_profile.get("camera_distance", 6.6))
                lens = float(scene_profile.get("camera_lens", 64))
                target = create_root(bpy_module, "CameraTarget", (0.0, 0.0, focus_height))

                bpy_module.ops.object.camera_add(location=(0.0, -camera_distance, focus_height + 0.18))
                camera = bpy_module.context.object
                bpy_module.context.scene.camera = camera
                camera.data.lens = lens
                constraint = camera.constraints.new(type="TRACK_TO")
                constraint.target = target
                constraint.track_axis = "TRACK_NEGATIVE_Z"
                constraint.up_axis = "UP_Y"

                bpy_module.ops.object.light_add(type="AREA", location=(-3.8, -3.4, 5.4))
                key = bpy_module.context.object
                key.data.energy = 1300
                key.data.shape = "RECTANGLE"
                key.data.size = 4.8
                key.data.size_y = 3.8
                key.data.color = (1.0, 0.8, 0.62)

                bpy_module.ops.object.light_add(type="AREA", location=(3.4, -2.4, 3.9))
                fill = bpy_module.context.object
                fill.data.energy = 260
                fill.data.shape = "RECTANGLE"
                fill.data.size = 5.0
                fill.data.size_y = 4.0
                fill.data.color = tuple(scene_profile.get("fill_light_color", [0.78, 0.89, 1.0])[:3])

                bpy_module.ops.object.light_add(type="AREA", location=(0.0, -1.55, 2.95))
                face_fill = bpy_module.context.object
                face_fill.data.energy = 170
                face_fill.data.shape = "RECTANGLE"
                face_fill.data.size = 3.4
                face_fill.data.size_y = 3.4
                face_fill.data.color = (1.0, 0.97, 0.92)

                bpy_module.ops.object.light_add(type="POINT", location=(0.0, 2.8, 4.1))
                rim = bpy_module.context.object
                rim.data.energy = 240
                rim.data.color = tuple(scene_profile.get("rim_light_color", [1.0, 0.72, 0.36])[:3])

                bpy_module.ops.object.light_add(type="SUN", location=(0.0, 0.0, 6.0))
                sun = bpy_module.context.object
                sun.data.energy = 0.6
                sun.rotation_euler = (math.radians(42), 0.0, math.radians(16))
                return camera, target


            def create_floor_and_backdrop(bpy_module, scene_profile):
                top = scene_profile.get("backdrop_color_top", [0.98, 0.62, 0.78, 1.0])
                bottom = scene_profile.get("backdrop_color_bottom", [0.98, 0.84, 0.86, 1.0])
                floor_color = scene_profile.get("floor_color", [0.99, 0.86, 0.92, 1.0])

                bpy_module.ops.mesh.primitive_plane_add(size=20, location=(0.0, 0.0, 0.0))
                floor = bpy_module.context.object
                assign_material(
                    floor,
                    make_principled_material(
                        bpy_module,
                        "FloorMaterial",
                        floor_color,
                        roughness=0.1,
                    ),
                )

                bpy_module.ops.mesh.primitive_plane_add(size=22, location=(0.0, 5.2, 6.2), rotation=(math.radians(90), 0.0, 0.0))
                backdrop = bpy_module.context.object
                assign_material(
                    backdrop,
                    make_backdrop_material(
                        bpy_module,
                        "BackdropGradient",
                        top,
                        bottom,
                    ),
                )

                bpy_module.ops.mesh.primitive_uv_sphere_add(location=(0.0, 6.5, 6.0), scale=(9.5, 1.1, 6.8))
                glow = bpy_module.context.object
                assign_material(
                    glow,
                    make_principled_material(
                        bpy_module,
                        "BackdropGlow",
                        top,
                        roughness=0.45,
                        emission_strength=0.15,
                    ),
                )
                smooth(glow)


            def create_root(bpy_module, name, location):
                root = bpy_module.data.objects.new(name, None)
                root.empty_display_type = "PLAIN_AXES"
                root.location = location
                bpy_module.context.collection.objects.link(root)
                return root


            def add_uv_sphere(bpy_module, location, scale, material, parent):
                bpy_module.ops.mesh.primitive_uv_sphere_add(location=location, scale=scale)
                obj = bpy_module.context.object
                assign_material(obj, material)
                smooth(obj)
                obj.parent = parent
                return obj


            def add_cylinder(bpy_module, location, scale, rotation, material, parent):
                bpy_module.ops.mesh.primitive_cylinder_add(location=location, scale=scale, rotation=rotation)
                obj = bpy_module.context.object
                assign_material(obj, material)
                smooth(obj)
                obj.parent = parent
                return obj


            def add_cube(bpy_module, location, scale, rotation, material, parent, bevel=0.04):
                bpy_module.ops.mesh.primitive_cube_add(location=location, scale=scale, rotation=rotation)
                obj = bpy_module.context.object
                assign_material(obj, material)
                add_bevel_modifier(obj, width=bevel, segments=4)
                smooth(obj)
                obj.parent = parent
                return obj


            def add_torus(bpy_module, location, major_radius, minor_radius, rotation, material, parent):
                bpy_module.ops.mesh.primitive_torus_add(
                    location=location,
                    major_radius=major_radius,
                    minor_radius=minor_radius,
                    rotation=rotation,
                )
                obj = bpy_module.context.object
                assign_material(obj, material)
                smooth(obj)
                obj.parent = parent
                return obj


            def add_smile(bpy_module, location, scale, material, parent, smile_depth):
                bpy_module.ops.curve.primitive_bezier_curve_add(location=location, rotation=(math.radians(90), 0.0, 0.0))
                curve = bpy_module.context.object
                curve.data.dimensions = "3D"
                curve.data.bevel_depth = 0.024
                curve.data.resolution_u = 18
                bezier = curve.data.splines[0].bezier_points
                bezier[0].co = (-0.16 * scale, -0.05 * smile_depth, 0.0)
                bezier[1].co = (0.16 * scale, -0.05 * smile_depth, 0.0)
                bezier[0].handle_right = (-0.05 * scale, -0.17 * smile_depth, 0.0)
                bezier[1].handle_left = (0.05 * scale, -0.17 * smile_depth, 0.0)
                curve.parent = parent
                curve.data.materials.append(material)
                return curve


            def add_eye_cluster(bpy_module, center, eye_style, eye_scale, white_material, iris_material, pupil_material, parent):
                if eye_style in {"wide_round", "round", "soft_round"}:
                    white_scale = (0.125 * eye_scale, 0.058 * eye_scale, 0.095 * eye_scale)
                    iris_scale = (0.05, 0.024, 0.05)
                else:
                    white_scale = (0.14 * eye_scale, 0.045 * eye_scale, 0.085 * eye_scale)
                    iris_scale = (0.048, 0.018, 0.045)

                add_uv_sphere(bpy_module, center, white_scale, white_material, parent)
                add_uv_sphere(bpy_module, (center[0], center[1] - 0.045, center[2] - 0.006), iris_scale, iris_material, parent)
                add_uv_sphere(bpy_module, (center[0], center[1] - 0.065, center[2] - 0.009), (0.022, 0.012, 0.022), pupil_material, parent)
                add_uv_sphere(bpy_module, (center[0] - 0.016, center[1] - 0.076, center[2] + 0.02), (0.008, 0.005, 0.008), white_material, parent)


            def add_torso_shell(bpy_module, outfit_shape, width, height, outfit, accent, parent):
                if outfit_shape == "dress":
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.02, 1.46 * height),
                        scale=(0.36 * width, 0.24 * width, 0.46 * height),
                        rotation=(math.radians(2), 0.0, 0.0),
                        material=outfit,
                        parent=parent,
                        bevel=0.08,
                    )
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.02, 0.96 * height),
                        scale=(0.42 * width, 0.24 * width, 0.24 * height),
                        rotation=(0.0, 0.0, 0.0),
                        material=accent,
                        parent=parent,
                        bevel=0.06,
                    )
                elif outfit_shape in {"blazer", "tailored_jacket", "cardigan"}:
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.01, 1.44 * height),
                        scale=(0.38 * width, 0.24 * width, 0.42 * height),
                        rotation=(0.0, 0.0, 0.0),
                        material=outfit,
                        parent=parent,
                        bevel=0.08,
                    )
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.27 * width, 1.42 * height),
                        scale=(0.14 * width, 0.045 * width, 0.36 * height),
                        rotation=(math.radians(6), 0.0, 0.0),
                        material=accent,
                        parent=parent,
                        bevel=0.02,
                    )
                else:
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.01, 1.38 * height),
                        scale=(0.42 * width, 0.28 * width, 0.44 * height),
                        rotation=(0.0, 0.0, 0.0),
                        material=outfit,
                        parent=parent,
                        bevel=0.09,
                    )
                    add_cube(
                        bpy_module,
                        location=(0.0, -0.24 * width, 1.22 * height),
                        scale=(0.24 * width, 0.035 * width, 0.12 * height),
                        rotation=(0.0, 0.0, 0.0),
                        material=accent,
                        parent=parent,
                        bevel=0.01,
                    )


            def add_eyebrow(bpy_module, location, scale, tilt, material, parent):
                brow = add_cube(
                    bpy_module,
                    location=location,
                    scale=(0.09 * scale, 0.018 * scale, 0.018 * scale),
                    rotation=(0.0, 0.0, tilt),
                    material=material,
                    parent=parent,
                    bevel=0.01,
                )
                return brow


            def add_face_details(bpy_module, parent, face, head_scale, eye_white, eye_iris, skin, palette):
                cheek_material = make_principled_material(
                    bpy_module,
                    "CheekMaterial",
                    palette.get("blush", [1.0, 0.78, 0.84, 1.0]),
                    roughness=0.35,
                    emission_strength=0.02,
                )
                nose_material = make_principled_material(
                    bpy_module,
                    "NoseMaterial",
                    palette.get("skin", [0.99, 0.82, 0.74, 1.0]),
                    roughness=0.32,
                )
                highlight_material = make_principled_material(
                    bpy_module,
                    "FaceHighlight",
                    palette.get("highlight", [1.0, 1.0, 1.0, 1.0]),
                    roughness=0.02,
                    emission_strength=0.15,
                )

                cheek_depth = face.get("cheek_depth", 0.06)
                cheek_height = face.get("cheek_height", 2.29 * head_scale)
                cheek_width = face.get("cheek_width", 0.2 * head_scale)
                add_uv_sphere(
                    bpy_module,
                    (-0.22 * head_scale, -0.34 * head_scale, cheek_height),
                    (cheek_width, cheek_depth, cheek_width),
                    cheek_material,
                    parent,
                )
                add_uv_sphere(
                    bpy_module,
                    (0.22 * head_scale, -0.34 * head_scale, cheek_height),
                    (cheek_width, cheek_depth, cheek_width),
                    cheek_material,
                    parent,
                )
                add_uv_sphere(
                    bpy_module,
                    (0.0, -0.38 * head_scale, 2.28 * head_scale),
                    (0.06 * head_scale, 0.045 * head_scale, 0.06 * head_scale),
                    nose_material,
                    parent,
                )
                add_uv_sphere(
                    bpy_module,
                    (-0.16 * head_scale, -0.37 * head_scale, 2.57 * head_scale),
                    (0.022, 0.018, 0.022),
                    highlight_material,
                    parent,
                )
                add_uv_sphere(
                    bpy_module,
                    (0.16 * head_scale, -0.37 * head_scale, 2.57 * head_scale),
                    (0.022, 0.018, 0.022),
                    highlight_material,
                    parent,
                )


            def add_hair(bpy_module, parent, silhouette, palette):
                hair_style = silhouette.get("hair_style", "swoop")
                hair_material = make_principled_material(
                    bpy_module,
                    "HairMaterial",
                    palette.get("hair", [0.17, 0.80, 0.63, 1.0]),
                    roughness=0.22,
                )
                if hair_style in {"swoop", "executive_wave"}:
                    add_uv_sphere(bpy_module, (0.0, 0.0, 2.83), (0.48, 0.4, 0.32), hair_material, parent)
                    add_uv_sphere(bpy_module, (-0.33, -0.02, 2.68), (0.18, 0.11, 0.12), hair_material, parent)
                    add_uv_sphere(bpy_module, (0.32, -0.02, 2.68), (0.16, 0.11, 0.12), hair_material, parent)
                elif hair_style == "sleek_bob":
                    add_uv_sphere(bpy_module, (0.0, 0.02, 2.76), (0.5, 0.42, 0.34), hair_material, parent)
                    add_uv_sphere(bpy_module, (-0.4, -0.02, 2.42), (0.14, 0.08, 0.26), hair_material, parent)
                    add_uv_sphere(bpy_module, (0.4, -0.02, 2.42), (0.14, 0.08, 0.26), hair_material, parent)
                elif hair_style == "soft_puff":
                    add_uv_sphere(bpy_module, (0.0, 0.0, 2.82), (0.52, 0.46, 0.34), hair_material, parent)
                elif hair_style == "rounded_flip":
                    add_uv_sphere(bpy_module, (0.0, 0.02, 2.8), (0.48, 0.4, 0.3), hair_material, parent)
                    add_uv_sphere(bpy_module, (-0.31, -0.03, 2.52), (0.12, 0.08, 0.16), hair_material, parent)
                    add_uv_sphere(bpy_module, (0.31, -0.03, 2.52), (0.12, 0.08, 0.16), hair_material, parent)
                else:
                    for x in (-0.22, 0.0, 0.22):
                        bpy_module.ops.mesh.primitive_cone_add(location=(x, -0.04, 2.82), scale=(0.11, 0.11, 0.25))
                        cone = bpy_module.context.object
                        assign_material(cone, hair_material)
                        smooth(cone)
                        cone.parent = parent


            def add_accessory(bpy_module, parent, silhouette, palette):
                accessory = silhouette.get("accessory", "chain")
                accent_material = make_principled_material(
                    bpy_module,
                    "AccentMaterial",
                    palette.get("accent", [0.98, 0.76, 0.18, 1.0]),
                    roughness=0.12,
                    metallic=0.1,
                )
                if accessory == "chain":
                    add_torus(
                        bpy_module,
                        location=(0.0, -0.18, 1.95),
                        major_radius=0.18,
                        minor_radius=0.014,
                        rotation=(math.radians(90), 0.0, 0.0),
                        material=accent_material,
                        parent=parent,
                    )
                elif accessory == "glasses":
                    add_torus(bpy_module, (-0.12, -0.28, 2.43), 0.075, 0.012, (math.radians(90), 0.0, 0.0), accent_material, parent)
                    add_torus(bpy_module, (0.12, -0.28, 2.43), 0.075, 0.012, (math.radians(90), 0.0, 0.0), accent_material, parent)
                    add_cube(bpy_module, (0.0, -0.28, 2.43), (0.03, 0.008, 0.008), (0.0, 0.0, 0.0), accent_material, parent, bevel=0.004)
                elif accessory == "hoops":
                    add_torus(bpy_module, (-0.38, -0.02, 2.37), 0.06, 0.01, (math.radians(90), 0.0, 0.0), accent_material, parent)
                    add_torus(bpy_module, (0.38, -0.02, 2.37), 0.06, 0.01, (math.radians(90), 0.0, 0.0), accent_material, parent)
                elif accessory == "headset":
                    add_torus(bpy_module, (0.0, -0.02, 2.58), 0.36, 0.018, (math.radians(90), 0.0, 0.0), accent_material, parent)
                    add_cylinder(
                        bpy_module,
                        location=(0.24, -0.2, 2.3),
                        scale=(0.01, 0.01, 0.12),
                        rotation=(math.radians(78), 0.0, math.radians(-12)),
                        material=accent_material,
                        parent=parent,
                    )
                elif accessory == "visor":
                    add_cube(bpy_module, (0.0, -0.25, 2.62), (0.24, 0.02, 0.07), (math.radians(8), 0.0, 0.0), accent_material, parent, bevel=0.01)


            def create_toy_character(bpy_module, binding, location, scale_factor):
                metadata = binding.get("metadata", {})
                profile = metadata.get("visual_profile", {})
                palette = profile.get("palette", {})
                silhouette = profile.get("silhouette", {})
                face = profile.get("face", {})
                pose = profile.get("pose", {})
                materials = profile.get("materials", {})

                root = create_root(bpy_module, binding.get("name", "CharacterRoot"), location)
                root.rotation_euler[0] = pose.get("pitch", 0.02)
                root.rotation_euler[1] = pose.get("roll", -0.02)
                root.rotation_euler[2] = pose.get("lean", 0.0)
                root.location.x += pose.get("hip_shift", 0.0)

                skin = make_principled_material(
                    bpy_module,
                    f"{binding.get('name', 'Character')}_Skin",
                    palette.get("skin", [0.98, 0.86, 0.73, 1.0]),
                    roughness=materials.get("skin_roughness", 0.42),
                    coat=0.04,
                )
                outfit = make_principled_material(
                    bpy_module,
                    f"{binding.get('name', 'Character')}_Outfit",
                    palette.get("outfit", [0.95, 0.34, 0.54, 1.0]),
                    roughness=materials.get("outfit_roughness", 0.18),
                    coat=materials.get("coat_strength", 0.28),
                )
                accent = make_principled_material(
                    bpy_module,
                    f"{binding.get('name', 'Character')}_Accent",
                    palette.get("accent", [0.98, 0.76, 0.18, 1.0]),
                    roughness=materials.get("accent_roughness", 0.12),
                    metallic=0.06,
                    coat=0.14,
                )
                shoe = make_principled_material(
                    bpy_module,
                    f"{binding.get('name', 'Character')}_Shoe",
                    palette.get("shoe", [0.98, 0.66, 0.17, 1.0]),
                    roughness=materials.get("shoe_roughness", 0.2),
                    coat=0.18,
                )
                brow = make_principled_material(
                    bpy_module,
                    f"{binding.get('name', 'Character')}_Brow",
                    palette.get("line", [0.22, 0.13, 0.18, 1.0]),
                    roughness=0.16,
                )
                eye_white = make_principled_material(bpy_module, "EyeWhite", [0.99, 0.99, 0.99, 1.0], roughness=0.1)
                eye_iris = make_principled_material(bpy_module, "EyeIris", palette.get("eye", palette.get("accent", [0.16, 0.28, 0.58, 1.0])), roughness=0.08)
                eye_pupil = make_principled_material(bpy_module, "EyePupil", palette.get("line", [0.10, 0.08, 0.12, 1.0]), roughness=0.05)
                lip = make_principled_material(bpy_module, "Lip", palette.get("lip", palette.get("accent", [0.88, 0.29, 0.55, 1.0])), roughness=0.14, coat=0.08)

                height = silhouette.get("body_height", 1.12) * scale_factor
                width = silhouette.get("body_width", 0.9) * scale_factor
                head_scale = silhouette.get("head_scale", 1.0) * scale_factor
                head_roundness = silhouette.get("head_roundness", 1.0)
                outfit_shape = silhouette.get("outfit_shape", "tailored_jacket")
                leg_length = silhouette.get("leg_length", 1.0)
                arm_length = silhouette.get("arm_length", 1.0)
                arm_spread = pose.get("arm_spread", 0.24)
                stance = pose.get("stance_width", 0.6)
                eye_scale = face.get("eye_scale", 1.12)
                eye_style = face.get("eye_style", "soft_round")
                nose_style = face.get("nose_style", "button")
                smile_depth = face.get("smile_depth", 0.16)
                brow_tilt = face.get("brow_tilt", 0.14)
                cheek_scale = face.get("cheek_scale", 1.0)

                add_uv_sphere(bpy_module, (0.0, 0.0, 0.84 * height), (0.34 * width, 0.24 * width, 0.28 * height), accent, root)
                add_torso_shell(bpy_module, outfit_shape, width, height, outfit, accent, root)
                add_cylinder(
                    bpy_module,
                    location=(0.0, -0.01, 1.92 * height),
                    scale=(0.08 * width, 0.08 * width, 0.12 * height),
                    rotation=(0.0, 0.0, 0.0),
                    material=skin,
                    parent=root,
                )
                add_uv_sphere(
                    bpy_module,
                    (0.0, -0.02, 2.48 * height),
                    (0.52 * head_scale, 0.42 * head_scale, 0.48 * head_scale * head_roundness),
                    skin,
                    root,
                )
                add_uv_sphere(bpy_module, (-0.22 * head_scale, -0.24 * head_scale, 2.34 * height), (0.11 * cheek_scale, 0.07, 0.08), skin, root)
                add_uv_sphere(bpy_module, (0.22 * head_scale, -0.24 * head_scale, 2.34 * height), (0.11 * cheek_scale, 0.07, 0.08), skin, root)

                add_hair(bpy_module, root, silhouette, palette)
                add_accessory(bpy_module, root, silhouette, palette)

                eye_y = -0.39 * head_scale
                eye_z = 2.50 * height
                eye_spacing = 0.16 * head_scale
                add_eye_cluster(bpy_module, (-eye_spacing, eye_y, eye_z), eye_style, eye_scale, eye_white, eye_iris, eye_pupil, root)
                add_eye_cluster(bpy_module, (eye_spacing, eye_y, eye_z), eye_style, eye_scale, eye_white, eye_iris, eye_pupil, root)
                add_eyebrow(bpy_module, (-eye_spacing, eye_y - 0.08, eye_z + 0.13), head_scale, -brow_tilt, brow, root)
                add_eyebrow(bpy_module, (eye_spacing, eye_y - 0.08, eye_z + 0.13), head_scale, brow_tilt, brow, root)
                nose_scale = 0.055 if nose_style in {"button", "petite"} else 0.075
                add_uv_sphere(bpy_module, (0.0, -0.46 * head_scale, 2.31 * height), (nose_scale, 0.09, nose_scale), accent, root)
                add_smile(bpy_module, (0.0, -0.43 * head_scale, 2.12 * height), head_scale * 1.08, lip, root, smile_depth)
                add_face_details(bpy_module, root, face, head_scale, eye_white, eye_iris, skin, palette)

                shoulder_y = -0.02 * width
                shoulder_z = 1.66 * height
                arm_angle = math.radians(38 + (arm_spread * 42))
                add_cylinder(
                    bpy_module,
                    location=(-0.52 * width, shoulder_y, shoulder_z),
                    scale=(0.07 * width, 0.07 * width, 0.32 * height * arm_length),
                    rotation=(math.radians(58), math.radians(-2), arm_angle),
                    material=outfit,
                    parent=root,
                )
                add_cylinder(
                    bpy_module,
                    location=(0.52 * width, shoulder_y, shoulder_z),
                    scale=(0.07 * width, 0.07 * width, 0.32 * height * arm_length),
                    rotation=(math.radians(58), math.radians(2), -arm_angle),
                    material=outfit,
                    parent=root,
                )
                add_uv_sphere(bpy_module, (-0.78 * width, -0.14, 1.18 * height), (0.10, 0.08, 0.12), skin, root)
                add_uv_sphere(bpy_module, (0.78 * width, -0.14, 1.18 * height), (0.10, 0.08, 0.12), skin, root)

                add_cylinder(
                    bpy_module,
                    location=(-0.18 * stance, 0.0, 0.44 * height),
                    scale=(0.09 * width, 0.09 * width, 0.42 * height * leg_length),
                    rotation=(0.0, 0.0, 0.0),
                    material=outfit,
                    parent=root,
                )
                add_cylinder(
                    bpy_module,
                    location=(0.18 * stance, 0.0, 0.44 * height),
                    scale=(0.09 * width, 0.09 * width, 0.42 * height * leg_length),
                    rotation=(0.0, 0.0, 0.0),
                    material=outfit,
                    parent=root,
                )
                add_cube(bpy_module, (-0.18 * stance, -0.02, 0.07 * height), (0.20, 0.24, 0.11), (0.0, 0.0, 0.0), shoe, root, bevel=0.03)
                add_cube(bpy_module, (0.18 * stance, -0.02, 0.07 * height), (0.20, 0.24, 0.11), (0.0, 0.0, 0.0), shoe, root, bevel=0.03)
                return root


            def layout_characters(bpy_module, characters):
                count = max(len(characters), 1)
                if count == 1:
                    positions = [(0.0, 0.0, 0.0)]
                elif count == 2:
                    positions = [(-1.05, 0.14, 0.0), (1.05, -0.02, 0.0)]
                elif count == 3:
                    positions = [(-1.55, 0.16, 0.0), (0.0, -0.08, 0.0), (1.55, 0.16, 0.0)]
                else:
                    positions = [(-2.0, 0.26, 0.0), (-0.68, -0.06, 0.0), (0.68, -0.06, 0.0), (2.0, 0.26, 0.0)]

                roots = {}
                for binding, position in zip(characters[:4], positions):
                    role = binding.get("role_in_episode", "supporting")
                    scale_factor = 1.04 if role == "primary" else 0.94
                    root = create_toy_character(bpy_module, binding, position, scale_factor)
                    roots[binding.get("character_asset_id")] = root
                return roots


            def animate_scene(scene, camera, target, roots, motion_profile, shots):
                frame = scene.frame_start
                push = motion_profile.get("camera_push_strength", 0.55)
                speaker_pop = motion_profile.get("speaker_pop", 0.16)
                idle_bob = motion_profile.get("idle_bob", 0.05)
                base_y = camera.location.y
                base_z = camera.location.z
                base_target_z = target.location.z

                target.keyframe_insert(data_path="location", frame=scene.frame_start)

                for root in roots.values():
                    root.keyframe_insert(data_path="location", frame=scene.frame_start)
                    root.keyframe_insert(data_path="rotation_euler", frame=scene.frame_start)

                for shot in shots or [{"duration_seconds": max((scene.frame_end - scene.frame_start) / scene.render.fps, 1.0)}]:
                    duration_frames = max(int(float(shot.get("duration_seconds", 1.0)) * scene.render.fps), 4)
                    end_frame = min(frame + duration_frames, scene.frame_end)

                    focus_x = 0.0
                    speaker_asset_id = shot.get("speaker_asset_id")
                    if speaker_asset_id and speaker_asset_id in roots:
                        focus_x = roots[speaker_asset_id].location.x * 0.55

                    target.location.x = focus_x
                    target.location.z = base_target_z + 0.04
                    target.keyframe_insert(data_path="location", frame=frame)

                    camera.location.x = focus_x * 0.18
                    camera.location.y = base_y + 0.16
                    camera.location.z = base_z
                    camera.keyframe_insert(data_path="location", frame=frame)

                    target.location.x = focus_x * 0.85
                    target.location.z = base_target_z
                    target.keyframe_insert(data_path="location", frame=end_frame)

                    camera.location.y = base_y + 0.16 + push
                    camera.location.z = base_z + 0.03
                    camera.keyframe_insert(data_path="location", frame=end_frame)

                    for asset_id, root in roots.items():
                        root.location.y = speaker_pop if asset_id == speaker_asset_id else 0.0
                        root.location.z = idle_bob if asset_id == speaker_asset_id else 0.0
                        root.rotation_euler[2] = 0.035 if asset_id == speaker_asset_id else 0.0
                        root.keyframe_insert(data_path="location", frame=frame)
                        root.keyframe_insert(data_path="rotation_euler", frame=frame)
                        root.location.y = 0.0
                        root.location.z = 0.0
                        root.rotation_euler[2] = 0.0
                        root.keyframe_insert(data_path="location", frame=end_frame)
                        root.keyframe_insert(data_path="rotation_euler", frame=end_frame)

                    frame = end_frame
                    if frame >= scene.frame_end:
                        break


            def main() -> None:
                args = parse_args()
                payload_path = Path(args.payload)
                payload = json.loads(payload_path.read_text(encoding="utf-8"))

                try:
                    import bpy  # type: ignore
                except Exception as exc:  # pragma: no cover - Blender runtime only
                    raise SystemExit(f"bpy is unavailable: {exc}") from exc

                render_settings = payload.get("render", {})
                resolution = render_settings.get("resolution", {})
                fps = int(render_settings.get("fps", 24))
                output_path = Path(payload["output_video_path"])
                asset_bundle = payload.get("asset_bundle", {}) or {}
                scene_binding = asset_bundle.get("scene") or {}
                scene_profile = (scene_binding.get("metadata") or {}).get("visual_profile", {})
                motion_binding = asset_bundle.get("motion") or {}
                motion_profile = (motion_binding.get("metadata") or {}).get("visual_profile", {})
                shots = asset_bundle.get("shots") or payload.get("shot_sequence", [])

                scene = bpy.context.scene
                scene.render.engine = render_settings.get("engine", "BLENDER_EEVEE_NEXT")
                scene.render.resolution_x = int(resolution.get("width", 720))
                scene.render.resolution_y = int(resolution.get("height", 1280))
                scene.render.fps = fps
                scene.render.image_settings.file_format = "FFMPEG"
                scene.render.ffmpeg.format = "MPEG4"
                scene.render.ffmpeg.codec = "H264"
                scene.render.ffmpeg.audio_codec = "AAC"
                scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
                scene.render.ffmpeg.ffmpeg_preset = "GOOD"
                scene.eevee.taa_render_samples = int(render_settings.get("samples", 16))
                if hasattr(scene.eevee, "use_gtao"):
                    scene.eevee.use_gtao = True
                if hasattr(scene.eevee, "use_bloom"):
                    scene.eevee.use_bloom = True
                scene.frame_start = 1
                scene.frame_end = max(int(payload.get("duration_seconds", 1.0) * fps), fps)
                scene.view_settings.exposure = float(scene_profile.get("exposure", -0.55))
                scene.view_settings.gamma = 0.96
                try:
                    scene.view_settings.look = "Medium Contrast"
                except Exception:
                    pass

                clear_scene(bpy)
                set_world_background(bpy, scene_profile.get("backdrop_color_bottom", [0.98, 0.84, 0.86, 1.0]))
                create_floor_and_backdrop(bpy, scene_profile)
                camera, target = add_camera_and_lights(bpy, scene_profile)
                roots = layout_characters(bpy, asset_bundle.get("characters", []))
                animate_scene(scene, camera, target, roots, motion_profile, shots)

                scene.render.filepath = str(output_path)
                bpy.ops.render.render(animation=True)


            if __name__ == "__main__":  # pragma: no cover - Blender runtime only
                main()
            """
        ).strip()
        + "\n"
    )


def sanitize_comment(text: str) -> str:
    normalized = " ".join(text.split())
    if not normalized:
        return "TikTok Scene"
    return normalized[:80]


def write_blender_driver_script(scene_name: str, output_path: Path) -> Path:
    output_path.write_text(build_blender_driver_script(scene_name), encoding="utf-8")
    return output_path
