"""EdgeWear: procedural edge wear for Blender 5.3."""

import bmesh
import bpy
from bpy.types import Operator, Panel


GROUP_NAME = "EdgeWear Node Group"
MODIFIER_NAME = "Edge Wear"

STRENGTH = "Strength"
WEAR_RANGE = "Wear Range"
NOISE_SIZE = "Noise Size"
ANGLE = "Angle Threshold"
ROUNDNESS = "Roundness"
ALL_FLOAT_INPUTS = (STRENGTH, WEAR_RANGE, NOISE_SIZE, ANGLE, ROUNDNESS)


def _add_float_socket(interface, name, default, minimum, maximum, description):
    socket = interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
    socket.default_value = default
    socket.min_value = minimum
    socket.max_value = maximum
    socket.description = description


def create_node_group():
    group = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    group.use_fake_user = True
    group.description = "Angle-based edge wear with rounded corners and noise-driven dents."

    interface = group.interface
    interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    _add_float_socket(
        interface, STRENGTH, 0.06, 0.0, 0.5,
        "Depth pushed inward at an edge. Very high values can fold faces at tight corners.",
    )
    _add_float_socket(
        interface, WEAR_RANGE, 0.25, 0.02, 2.0,
        "How far from sharp edges the dents can appear.",
    )
    _add_float_socket(
        interface, NOISE_SIZE, 0.35, 0.05, 2.0,
        "Approximate size of the dents. Larger values give broader damage.",
    )
    _add_float_socket(
        interface, ANGLE, 30.0, 1.0, 180.0,
        "Only edges with a face angle above this value are affected (degrees).",
    )
    _add_float_socket(
        interface, ROUNDNESS, 0.08, 0.0, 0.3,
        "Position smoothing applied before the wear. Higher is rounder; 0 turns it off.",
    )

    nodes = group.nodes
    links = group.links

    group_in = nodes.new("NodeGroupInput")
    group_in.location = (-1400, 420)
    group_in.label = "Settings and input mesh"

    group_out = nodes.new("NodeGroupOutput")
    group_out.location = (950, 420)

    subdivide = nodes.new("GeometryNodeSubdivideMesh")
    subdivide.location = (-1170, 420)
    subdivide.label = "Subdivide (level 4)"
    subdivide.inputs["Level"].default_value = 4
    links.new(group_in.outputs["Geometry"], subdivide.inputs["Mesh"])

    edge_angle = nodes.new("GeometryNodeInputMeshEdgeAngle")
    edge_angle.location = (-1170, 760)
    edge_angle.label = "Face angle"

    to_radians = nodes.new("ShaderNodeMath")
    to_radians.operation = "RADIANS"
    to_radians.location = (-1170, 1010)
    to_radians.label = "Degrees to radians"
    links.new(group_in.outputs[ANGLE], to_radians.inputs[0])

    compare = nodes.new("FunctionNodeCompare")
    compare.data_type = "FLOAT"
    compare.operation = "GREATER_THAN"
    compare.location = (-870, 810)
    compare.label = "Angle above threshold"
    links.new(edge_angle.outputs["Unsigned Angle"], compare.inputs[0])
    links.new(to_radians.outputs["Value"], compare.inputs[1])

    # Pull the sharp edges out as their own geometry so distances can be measured.
    sharp_edges = nodes.new("GeometryNodeSeparateGeometry")
    sharp_edges.domain = "EDGE"
    sharp_edges.location = (-620, 1130)
    sharp_edges.label = "Extract sharp edges"
    links.new(group_in.outputs["Geometry"], sharp_edges.inputs["Geometry"])
    links.new(compare.outputs["Result"], sharp_edges.inputs["Selection"])

    proximity = nodes.new("GeometryNodeProximity")
    proximity.target_element = "EDGES"
    proximity.location = (-360, 1130)
    proximity.label = "Distance to sharp edges"
    links.new(sharp_edges.outputs["Selection"], proximity.inputs["Geometry"])

    range_mask = nodes.new("ShaderNodeMapRange")
    range_mask.data_type = "FLOAT"
    range_mask.interpolation_type = "SMOOTHSTEP"
    range_mask.clamp = True
    range_mask.location = (-90, 1080)
    range_mask.label = "Falloff from edges"
    links.new(proximity.outputs["Distance"], range_mask.inputs["Value"])
    range_mask.inputs["From Min"].default_value = 0.0
    links.new(group_in.outputs[WEAR_RANGE], range_mask.inputs["From Max"])
    range_mask.inputs["To Min"].default_value = 1.0
    range_mask.inputs["To Max"].default_value = 0.0

    range_valid = nodes.new("ShaderNodeMath")
    range_valid.operation = "MULTIPLY"
    range_valid.location = (180, 1080)
    range_valid.label = "Off when no edges are selected"
    links.new(range_mask.outputs["Result"], range_valid.inputs[0])
    links.new(proximity.outputs["Is Valid"], range_valid.inputs[1])

    position = nodes.new("GeometryNodeInputPosition")
    position.location = (-1400, -340)
    position.label = "Local position"

    # Smooth vertex positions a couple of times to take the point off sharp corners.
    # This only moves vertices; it adds no faces and leaves the topology intact.
    radius_to_iterations = nodes.new("ShaderNodeMath")
    radius_to_iterations.operation = "MULTIPLY"
    radius_to_iterations.location = (-1400, -600)
    radius_to_iterations.label = "Roundness to smoothing steps"
    radius_to_iterations.inputs[1].default_value = 12.5
    links.new(group_in.outputs[ROUNDNESS], radius_to_iterations.inputs[0])

    iteration_count = nodes.new("FunctionNodeFloatToInt")
    iteration_count.rounding_mode = "ROUND"
    iteration_count.location = (-1160, -620)
    iteration_count.label = "Round to integer"
    links.new(radius_to_iterations.outputs["Value"], iteration_count.inputs["Float"])

    blur_positions = nodes.new("GeometryNodeBlurAttribute")
    blur_positions.data_type = "FLOAT_VECTOR"
    blur_positions.location = (-850, -520)
    blur_positions.label = "Smooth positions to round corners"
    links.new(position.outputs["Position"], blur_positions.inputs["Value"])
    links.new(iteration_count.outputs["Integer"], blur_positions.inputs["Iterations"])
    # With no selected sharp edges the weight is zero, so nothing is smoothed.
    links.new(proximity.outputs["Is Valid"], blur_positions.inputs["Weight"])

    rounded_positions = nodes.new("GeometryNodeSetPosition")
    rounded_positions.location = (-620, 420)
    rounded_positions.label = "Rounded positions (no topology change)"
    links.new(subdivide.outputs["Mesh"], rounded_positions.inputs["Geometry"])
    links.new(blur_positions.outputs["Value"], rounded_positions.inputs["Position"])

    inverse_size = nodes.new("ShaderNodeMath")
    inverse_size.operation = "DIVIDE"
    inverse_size.location = (-1130, -120)
    inverse_size.label = "Frequency = 1 / size"
    inverse_size.inputs[0].default_value = 1.0
    links.new(group_in.outputs[NOISE_SIZE], inverse_size.inputs[1])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "3D"
    noise.location = (-870, -250)
    noise.label = "3D noise"
    noise.inputs["Detail"].default_value = 2.0
    noise.inputs["Roughness"].default_value = 0.55
    noise.inputs["Distortion"].default_value = 0.0
    links.new(position.outputs["Position"], noise.inputs["Vector"])
    links.new(inverse_size.outputs["Value"], noise.inputs["Scale"])

    # Only part of the noise range becomes damage, which gives separate dents
    # with untouched areas between them instead of an even shrink.
    chip_mask = nodes.new("ShaderNodeMapRange")
    chip_mask.data_type = "FLOAT"
    chip_mask.interpolation_type = "LINEAR"
    chip_mask.clamp = True
    chip_mask.location = (-580, -250)
    chip_mask.label = "Sparse dent mask"
    chip_mask.inputs["From Min"].default_value = 0.50
    chip_mask.inputs["From Max"].default_value = 0.74
    chip_mask.inputs["To Min"].default_value = 0.0
    chip_mask.inputs["To Max"].default_value = -1.0
    links.new(noise.outputs["Factor"], chip_mask.inputs["Value"])

    masked_amount = nodes.new("ShaderNodeMath")
    masked_amount.operation = "MULTIPLY"
    masked_amount.location = (-290, -250)
    masked_amount.label = "Dent mask x range"
    links.new(chip_mask.outputs["Result"], masked_amount.inputs[0])
    links.new(range_valid.outputs["Value"], masked_amount.inputs[1])

    amount = nodes.new("ShaderNodeMath")
    amount.operation = "MULTIPLY"
    amount.location = (-30, -250)
    amount.label = "Apply strength"
    links.new(masked_amount.outputs["Value"], amount.inputs[0])
    links.new(group_in.outputs[STRENGTH], amount.inputs[1])

    normal = nodes.new("GeometryNodeInputNormal")
    normal.location = (-590, -850)
    normal.label = "Surface normal"

    offset = nodes.new("ShaderNodeVectorMath")
    offset.operation = "SCALE"
    offset.location = (250, -220)
    offset.label = "Inward offset"
    links.new(normal.outputs["Normal"], offset.inputs[0])
    links.new(amount.outputs["Value"], offset.inputs[3])

    set_position = nodes.new("GeometryNodeSetPosition")
    set_position.location = (560, 420)
    set_position.label = "Move vertices"
    links.new(rounded_positions.outputs["Geometry"], set_position.inputs["Geometry"])
    links.new(offset.outputs["Vector"], set_position.inputs["Offset"])
    links.new(set_position.outputs["Geometry"], group_out.inputs["Geometry"])

    return group


def get_node_group():
    group = bpy.data.node_groups.get(GROUP_NAME)
    if group is not None and group.bl_idname == "GeometryNodeTree":
        return group
    return create_node_group()


def find_modifier(obj):
    for modifier in obj.modifiers:
        if modifier.type == "NODES" and modifier.node_group:
            if modifier.node_group.name == GROUP_NAME:
                return modifier
    return None


def parameter_ids(group):
    wanted = set(ALL_FLOAT_INPUTS)
    ids = {}
    for item in group.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name in wanted:
            ids[item.name] = item.identifier
    return ids


def closed_mesh_problem(obj):
    mesh = obj.data
    if len(mesh.polygons) == 0:
        return "The mesh has no faces"

    check = bmesh.new()
    check.from_mesh(mesh)
    try:
        bad_edges = sum(1 for edge in check.edges if not edge.is_manifold)
        bad_verts = sum(1 for vert in check.verts if not vert.is_manifold)
    finally:
        check.free()

    if bad_edges or bad_verts:
        return (
            f"Input must be a closed manifold mesh "
            f"({bad_edges} bad edges, {bad_verts} bad vertices). "
            f"Weld vertices or fill holes first"
        )
    return None


class EDGEWEAR_OT_add(Operator):
    bl_idname = "object.edgewear_add"
    bl_label = "Add Edge Wear"
    bl_description = "Add an EdgeWear Geometry Nodes modifier to the active mesh"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == "OBJECT"
            and context.active_object is not None
            and context.active_object.type == "MESH"
        )

    def execute(self, context):
        obj = context.active_object
        existing = find_modifier(obj)
        if existing is not None:
            obj.modifiers.active = existing
            self.report({"INFO"}, "This object already has an EdgeWear modifier")
            return {"CANCELLED"}

        problem = closed_mesh_problem(obj)
        if problem:
            self.report({"ERROR"}, problem)
            return {"CANCELLED"}

        modifier = obj.modifiers.new(name=MODIFIER_NAME, type="NODES")
        modifier.node_group = get_node_group()
        obj.modifiers.active = modifier
        self.report({"INFO"}, "EdgeWear modifier added")
        return {"FINISHED"}


class EDGEWEAR_OT_remove(Operator):
    bl_idname = "object.edgewear_remove"
    bl_label = "Remove Edge Wear"
    bl_description = "Remove the EdgeWear modifier from the active object"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == "OBJECT"
            and context.active_object is not None
            and find_modifier(context.active_object) is not None
        )

    def execute(self, context):
        obj = context.active_object
        modifier = find_modifier(obj)
        if modifier is not None:
            obj.modifiers.remove(modifier)
        return {"FINISHED"}


class EDGEWEAR_PT_panel(Panel):
    bl_label = "EdgeWear"
    bl_idname = "EDGEWEAR_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "EdgeWear"

    def draw(self, context):
        layout = self.layout
        obj = context.active_object

        if obj is None or obj.type != "MESH":
            layout.label(text="Select a mesh object first", icon="INFO")
            return

        modifier = find_modifier(obj)
        if modifier is None:
            layout.operator(EDGEWEAR_OT_add.bl_idname, icon="ADD")
            if context.mode != "OBJECT":
                layout.label(text="Switch to Object Mode first", icon="INFO")
            return

        if modifier.node_group is None:
            layout.label(text="Node group is missing. Remove and add it again.", icon="ERROR")
            layout.operator(EDGEWEAR_OT_remove.bl_idname, icon="X")
            return

        ids = parameter_ids(modifier.node_group)
        if any(name not in ids for name in ALL_FLOAT_INPUTS):
            layout.label(text="Node group inputs are incomplete. Remove and add it again.", icon="ERROR")
            layout.operator(EDGEWEAR_OT_remove.bl_idname, icon="X")
            return

        inputs = modifier.properties.inputs
        column = layout.column(align=True)
        column.prop(getattr(inputs, ids[STRENGTH]), "value", text="Strength")
        column.prop(getattr(inputs, ids[WEAR_RANGE]), "value", text="Wear Range")
        column.prop(getattr(inputs, ids[NOISE_SIZE]), "value", text="Noise Size")
        column.prop(getattr(inputs, ids[ANGLE]), "value", text="Angle Threshold (°)")
        column.prop(getattr(inputs, ids[ROUNDNESS]), "value", text="Roundness")

        layout.separator()
        if getattr(inputs, ids[STRENGTH]).value > 0.08 or getattr(inputs, ids[WEAR_RANGE]).value > 0.5:
            layout.label(text="High values can fold faces at tight corners", icon="INFO")
        layout.label(text="Toggle the modifier to compare", icon="INFO")
        layout.operator(EDGEWEAR_OT_remove.bl_idname, icon="X")


CLASSES = (EDGEWEAR_OT_add, EDGEWEAR_OT_remove, EDGEWEAR_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
