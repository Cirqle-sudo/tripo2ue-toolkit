bl_info = {
    "name": "Tripo to UE Toolkit",
    "author": "Circle",
    "version": (1, 0, 0),
    "blender": (5, 2, 0), 
    "location": "View3D > Sidebar > Tripo2UE",
    "category": "Object",
}
import bpy
import math
import os 
from mathutils import Vector, Matrix


class TRIPO2UE_PG_Settings(bpy.types.PropertyGroup):
    asset_name: bpy.props.StringProperty(
        name="Asset Name",
        description="Target Unreal Engine asset name (e.g. SM_GothicLamp)",
        default="SM_GothicLamp",
    )
    target_height: bpy.props.FloatProperty(
        name="Target Height",
        description="Target asset height in meters",
        default=2.4,
        min=0.01,
        max=100.0,
        unit='LENGTH',
    )
    target_polys: bpy.props.IntProperty(
        name="Target Polygons",
        description="Target polygon count for the game-ready low-poly mesh",
        default=8000,
        min=100,
        max=500000,
    )
    uv_margin: bpy.props.FloatProperty(
        name="UV Island Margin",
        description="Space between UV islands to prevent texture bleeding in UE5",
        default=0.003,
        min=0.0,
        max=0.05,
        step=0.1,
        precision=4,
    )
    uv_angle: bpy.props.FloatProperty(
        name="UV Angle Limit",
        description="Higher angle produces fewer, larger UV islands (max 89 deg)",
        default=85.0,
        min=30.0,
        max=89.0,
    )
    bake_res:bpy.props.EnumProperty(
        name="Bake Resolution",
        description="Texture resolution for Cycles baking",
        items=[
            ('1024', "1K (1024)", "Fast preview baking"),
            ('2048', "2K (2048)", "Standard UE5 prop resolution"),
            ('4096', "4K (4096)", "Hero asset resolution"),
        ],
        default='2048',
    )
    cage_extrusion: bpy.props.FloatProperty(
        name="Cage Extrusion",
        description="Ray cast start distance from low-poly surface",
        default=0.02,
        min=0.001,
        max=0.5,
        unit='LENGTH',
    )
    
    export_dir: bpy.props.StringProperty(
        name="Export Folder",
        description="Folder to export FBX and PNG textures for UE5",
        default="//UE5_Export/",
        subtype='DIR_PATH',
    )


class TRIPO2UE_OT_Normalize(bpy.types.Operator):
    bl_idname = "tripo2ue.normalize_asset"
    bl_label = "Normalize for UE"
    bl_description = "Rename, apply transforms, scale to target height, and set bottom pivot"
    bl_options = {'REGISTER', 'UNDO'}
    
    
    def execute(self, context):
        props = context.scene.tripo2ue_props
        obj = context.active_object
        obj.name = props.asset_name
        obj.data.name = props.asset_name
        obj.rotation_mode = 'XYZ'
        print("Polygons:", len(obj.data.polygons), "| Height(m):", obj.dimensions.z)

        target_height = props.target_height
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        scale_factor = target_height / obj.dimensions.z
        obj.scale = (scale_factor, scale_factor, scale_factor)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        context.view_layer.update()
        print("New Height: ", obj.dimensions.z)

        bbox = [Vector(corner) for corner in obj.bound_box]
        min_x = min(v.x for v in bbox)
        max_x = max(v.x for v in bbox)
        min_y = min(v.y for v in bbox)
        max_y = max(v.y for v in bbox)
        min_z = min(v.z for v in bbox)
        bottom_center = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, min_z))
        obj.data.transform(Matrix.Translation(-bottom_center))
        obj.data.update()
        obj.location = (0.0, 0.0, 0.0)
        print("FINISHED, ", "Bottom Center: ", bottom_center)
        
        return {'FINISHED'}
    
    
class TRIPO2UE_OT_GenerateLowPoly(bpy.types.Operator):
    bl_idname = "tripo2ue.generate_lowpoly"
    bl_label = "Backup High & Decimate"
    bl_description = "Duplicate an intact high-poly backup and decimate active mesh to target poly count"
    bl_options = {'REGISTER', 'UNDO'}
    
    
    def execute(self, context):
        props = context.scene.tripo2ue_props
        obj = context.active_object
        
        
        high_obj = obj.copy()
        high_obj.data = obj.data.copy()
        high_obj.name = f"{obj.name}_High"
        high_obj.data.name = f"{obj.name}_High"
        context.collection.objects.link(high_obj)
        high_obj.hide_set(True)
        
        
        weld_mod = obj.modifiers.new(name="Tripo2UE_Weld", type='WELD')
        weld_mod.merge_threshold = 0.0001
        bpy.ops.object.modifier_apply(modifier=weld_mod.name)
            
        
        current_polys = len(obj.data.polygons)
        if current_polys > props.target_polys:
            ratio = props.target_polys / current_polys 
            dec_mod = obj.modifiers.new(name="Tripo2UE_Decimate", type='DECIMATE')
            dec_mod.decimate_type = 'COLLAPSE'
            dec_mod.ratio = ratio
            bpy.ops.object.modifier_apply(modifier=dec_mod.name)
           
           
        try:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        except RuntimeError:
            pass
        bpy.ops.object.shade_smooth()
           
           
        print("Low-Poly Ready | Polygons", len(obj.data.polygons))
        return {'FINISHED'}
    
    
class TRIPO2UE_OT_AutoUV(bpy.types.Operator):
    bl_idname = "tripo2ue.auto_uv"
    bl_label = "Auto Smart UV"
    bl_description = "Generate clean, non-overlapping UVs for baking and UE5"
    bl_options = {'REGISTER', 'UNDO'}
    
    
    def execute(self, context):
        props = context.scene.tripo2ue_props
        obj = context.active_object
        
        
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name="UVMap")
            
            
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        
        
        bpy.ops.mesh.tris_convert_to_quads(
            face_threshold=math.radians(40.0),
            shape_threshold=math.radians(40.0),
        )
        
            
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(props.uv_angle),
            margin_method='SCALED',
            island_margin=props.uv_margin,
            area_weight=0.5,
            correct_aspect=True,
            scale_to_bounds=False,
        )
        bpy.ops.object.mode_set(mode='OBJECT')
        
        
        print("Auto UV Finished | Angle:", props.uv_angle, "| Margin:", props.uv_margin)
        return {'FINISHED'}
    
    
class TRIPO2UE_OT_BakeMaps(bpy.types.Operator):
    bl_idname = "tripo2ue.bake_maps"
    bl_label = "Bake PBR Maps"
    bl_description = "Triangulate low-poly and bake high-poly details to a normal map via Cycles"
    bl_options = {'REGISTER', 'UNDO'}
    
    
    def create_bake_image(self, name, res, colorspace):
        old_img = bpy.data.images.get(name)
        if old_img:
            bpy.data.images.remove(old_img)
        img = bpy.data.images.new(name=name, width=res, height=res, alpha=False)
        img.colorspace_settings.name = colorspace
        return img
    
    
    def execute(self, context):
        props = context.scene.tripo2ue_props
        scene = context.scene
        low_obj = context.active_object
        
        
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
            
            
        high_name = f"{low_obj.name}_High"
        high_obj = bpy.data.objects.get(high_name)
        if high_obj is None:
            self.report({'ERROR'}, f"High-poly '{high_name}' not found!")
            return {'CANCELLED'}
        
        
        tri_mod = low_obj.modifiers.new(name="Tripo2UE_Triangulate", type='TRIANGULATE')
        bpy.ops.object.modifier_apply(modifier=tri_mod.name)
        
        
        res = int(props.bake_res)
        norm_img = self.create_bake_image(f"T_{low_obj.name}_Normal", res, 'Non-Color')
        
        
        mat_name = f"M_{low_obj.name}"
        low_obj.data.materials.clear()
        old_mat = bpy.data.materials.get(mat_name)
        if old_mat:
            bpy.data.materials.remove(old_mat)
        mat = bpy.data.materials.new(name=mat_name)
        if not mat.node_tree:
            mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        
        
        tex_node = nodes.new(type='ShaderNodeTexImage')
        tex_node.image = norm_img
        tex_node.location = (-600, -600)
        nodes.active = tex_node
        
        
        low_obj.data.materials.append(mat)
        
        
        prev_engine = scene.render.engine
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 16
        
        
        bake = scene.render.bake
        bake.use_selected_to_active = True
        bake.cage_extrusion = props.cage_extrusion
        bake.max_ray_distance = 0.03
        bake.margin = 16
        
        
        high_obj.hide_set(False)
        bpy.ops.object.select_all(action='DESELECT')
        high_obj.select_set(True)
        low_obj.select_set(True)
        context.view_layer.objects.active = low_obj
        
        
        bpy.ops.object.bake(type='NORMAL')
        norm_img.pack()
        
        
        norm_node = nodes.new(type='ShaderNodeNormalMap')
        norm_node.location = (-300, -600)
        links.new(tex_node.outputs['Color'], norm_node.inputs['Color'])
        links.new(norm_node.outputs['Normal'], bsdf.inputs['Normal'])
        
        high_backups = []
        for h_mat in high_obj.data.materials:
            if not h_mat or not h_mat.node_tree:
                continue
            h_nodes = h_mat.node_tree.nodes
            h_links = h_mat.node_tree.links
            h_out = h_nodes.get("Material Output")
            h_bsdf = h_nodes.get("Principled BSDF")
            if not h_out or not h_bsdf:
                continue
            
            surface_links = h_out.inputs['Surface'].links
            orig_socket = surface_links[0].from_socket if surface_links else None
            
            emit_node = h_nodes.new(type='ShaderNodeEmission')
            h_links.new(emit_node.outputs['Emission'], h_out.inputs['Surface'])
            
            high_backups.append((h_nodes, h_links, h_out, h_bsdf, emit_node, orig_socket))
        
        pbr_channels = [
            ('Base Color', 'BaseColor', 'sRGB', 300),
            ('Metallic','Metallic', 'Non-Color', 0),
            ('Roughness', 'Roughness', 'Non-Color', -300),
        ]
        
        try:
            scene.cycles.samples = 4
            for socket_name, suffix, colorspace, pos_y in pbr_channels:
                for h_nodes, h_links, h_out, h_bsdf, emit_node, _ in high_backups:
                    for lk in list(emit_node.inputs['Color'].links):
                        h_links.remove(lk)
                        
                    inp = h_bsdf.inputs.get(socket_name)
                    if inp and inp.is_linked:
                        h_links.new(inp.links[0].from_socket, emit_node.inputs['Color'])
                    elif inp:
                        val = inp.default_value
                        if isinstance(val, (float, int)):
                            emit_node.inputs['Color'].default_value = (val, val, val, 1.0)
                        else:
                            emit_node.inputs['Color'].default_value = val
                            
                img = self.create_bake_image(f"T_{low_obj.name}_{suffix}", res, colorspace)
                pbr_tex = nodes.new(type='ShaderNodeTexImage')
                pbr_tex.image = img
                pbr_tex.location = (-600, pos_y)
                nodes.active = pbr_tex
                
                bpy.ops.object.bake(type='EMIT')
                img.pack()
                links.new(pbr_tex.outputs['Color'], bsdf.inputs[socket_name])
                
        finally:
            for h_nodes, h_links, h_out, h_bsdf, emit_node, orig_socket in high_backups:
                h_nodes.remove(emit_node)
                if orig_socket:
                    h_links.new(orig_socket, h_out.inputs['Surface'])
                    
            high_obj.hide_set(True)
            high_obj.select_set(False)
            scene.render.engine = prev_engine
        
        
        print("Full PBR Bake Finished | resolution:", res)
        return {'FINISHED'}
    
    
class TRIPO2UE_OT_GenerateCollision(bpy.types.Operator):
    bl_idname = "tripo2ue.generate_collision"
    bl_label = "Generate UCX Collision"
    bl_description = "Generate a low_poly convex hull collision mesh following UE5 UCX_ naming"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        obj = context.active_object
        
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
            
        col_name = f"UCX_{obj.name}"
        old_col = bpy.data.objects.get(col_name)
        if old_col:
            bpy.data.objects.remove(old_col, do_unlink=True)
            
        col_obj = obj.copy()
        col_obj.data = obj.data.copy()
        col_obj.name = col_name
        col_obj.data.name = col_name
        col_obj.data.materials.clear()
        col_obj.display_type = 'WIRE'
        context.collection.objects.link(col_obj)
        
        bpy.ops.object.select_all(action='DESELECT')
        col_obj.select_set(True)
        context.view_layer.objects.active = col_obj
        
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.convex_hull()
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.dissolve_limited(angle_limit=math.radians(20.0))
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.convex_hull()
        bpy.ops.object.mode_set(mode='OBJECT')
        
        col_obj.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        
        print("UCX Collision Ready | Polygons:", len(col_obj.data.polygons))
        return {'FINISHED'}
    
    
class TRIPO2UE_OT_ExportUE5(bpy.types.Operator):
    bl_idname = "tripo2ue.export_ue5"
    bl_label = "Export FBX & Textures"
    bl_description = "Export active mesh, UCX collision, and PBR textures ready for UE5"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        props = context.scene.tripo2ue_props
        obj = context.active_object
        
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
            
        export_path = bpy.path.abspath(props.export_dir)
        os.makedirs(export_path, exist_ok=True)
        
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        context.view_layer.objects.active = obj
        
        col_obj = bpy.data.objects.get(f"UCX_{obj.name}")
        if col_obj:
            col_obj.hide_set(False)
            col_obj.select_set(True)
        
        fbx_file = os.path.join(export_path, f"{obj.name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=fbx_file,
            use_selection=True,
            object_types={'MESH'},
            mesh_smooth_type='FACE',
            add_leaf_bones=False,
            bake_anim=False,
            axis_forward='-Y',
            axis_up='Z',
        )
        
        saved_count = 0
        for mat in obj.data.materials:
            if not mat or not mat.node_tree:
                continue
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_IMAGE' and node.image:
                    img = node.image
                    clean_name = img.name.replace(".png", "").replace(".jpg", "")
                    tex_file = os.path.join(export_path, f"{clean_name}.png")
                    img.filepath_raw = tex_file
                    img.file_format = 'PNG'
                    img.save()
                    saved_count += 1
        
        if col_obj:
            col_obj.select_set(False)
            
        self.report({'INFO'}, f"Exported {obj.name}.fbx + {saved_count} textures!")
        print("UE5 Export Finished:", fbx_file)
        return {'FINISHED'}
            
    
class TRIPO2UE_PT_MainPanel(bpy.types.Panel):
    bl_label = "Tripo to UE"
    bl_idname = "TRIPO2UE_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Tripo2UE"
    
    
    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        props = context.scene.tripo2ue_props
        
        
        if obj is None or obj.type != 'MESH':
            layout.label(text="Select a Mesh object", icon='INFO')
            return 
    
    
        box = layout.box()
        box.label(text="Asset Inspection", icon='VIEWZOOM')
        box.label(text=f"Name: {obj.name}")
        box.label(text=f"Poly Count: {len(obj.data.polygons)}")
        box.label(text=f"Height: {obj.dimensions.z:.2f} m")
        box.label(text=f"Rotation Mode: {obj.rotation_mode}")
        
        layout.separator()
        col = layout.column(align=True)
        col.prop(props, "asset_name")
        col.prop(props, "target_height")
        
        layout.separator()
        layout.operator("tripo2ue.normalize_asset", icon='CHECKMARK')
        
        layout.separator()
        box_low = layout.box()
        box_low.label(text="Low-Poly Generation", icon='MOD_DECIM')
        box_low.prop(props, "target_polys")
        box_low.operator("tripo2ue.generate_lowpoly", icon='MESH_DATA')
        
        layout.separator()
        box_uv = layout.box()
        box_uv.label(text="UV Unwrapping",icon='UV')
        box_uv.prop(props, "uv_angle") 
        box_uv.prop(props, "uv_margin") 
        box_uv.operator("tripo2ue.auto_uv", icon='GROUP_UVS')
        
        layout.separator()
        box_bake = layout.box()
        box_bake.label(text="Cycles Baking",icon='RENDER_STILL')
        box_bake.prop(props, "bake_res") 
        box_bake.prop(props, "cage_extrusion") 
        box_bake.operator("tripo2ue.bake_maps", icon='IMAGE_DATA')
        
        layout.separator()
        box_export = layout.box()
        box_export.label(text="Collision & UE5 Export", icon='EXPORT')
        box_export.operator("tripo2ue.generate_collision", icon='MESH_CUBE') 
        box_export.prop(props, "export_dir")
        box_export.operator("tripo2ue.export_ue5", icon='EXPORT')
        
    
classes = (
    TRIPO2UE_PG_Settings,
    TRIPO2UE_OT_Normalize,
    TRIPO2UE_OT_GenerateLowPoly,
    TRIPO2UE_OT_AutoUV,
    TRIPO2UE_OT_BakeMaps,
    TRIPO2UE_OT_GenerateCollision,
    TRIPO2UE_OT_ExportUE5,
    TRIPO2UE_PT_MainPanel,
)

    
def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.tripo2ue_props = bpy.props.PointerProperty(type=TRIPO2UE_PG_Settings)
    
    
def unregister():
    del bpy.types.Scene.tripo2ue_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    
    
if __name__ == "__main__":
    register()