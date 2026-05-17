import bpy
from mathutils import Vector
from bpy.types import Operator


# ============================================================
# Module 3 — Utility Tools Operators
# ============================================================

class TOOLKIT_OT_MakeSingleUser(Operator):
    """Make object data and materials single-user for selected objects."""
    bl_idname = "toolkit.make_single_user"
    bl_label = "取消关联 (Make Single User)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not context.selected_objects:
            self.report({'WARNING'}, "请先选中物体")
            return {'CANCELLED'}

        count = 0
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                continue
            if obj.data.users > 1:
                obj.data = obj.data.copy()
                count += 1

        if count == 0:
            self.report({'INFO'}, "所有选中物体已是单用户状态")
        else:
            self.report({'INFO'}, f"已为 {count} 个物体取消网格数据关联")
        return {'FINISHED'}


class TOOLKIT_OT_ApplyModifiersSafe(Operator):
    """Apply modifiers via depsgraph evaluation — no bpy.ops loops."""
    bl_idname = "toolkit.apply_modifiers_safe"
    bl_label = "安全应用修改器 (Apply Modifiers)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not context.selected_objects:
            self.report({'WARNING'}, "请先选中物体")
            return {'CANCELLED'}

        depsgraph = context.evaluated_depsgraph_get()
        applied = 0

        for obj in context.selected_objects:
            if obj.type != 'MESH':
                continue
            if len(obj.modifiers) == 0:
                continue

            # 评估图提取最终网格
            eval_obj = obj.evaluated_get(depsgraph)
            new_mesh = bpy.data.meshes.new_from_object(eval_obj)

            # 清空修改器并替换网格数据
            obj.modifiers.clear()
            old_mesh = obj.data
            obj.data = new_mesh

            # 旧数据无用户则清理
            if old_mesh.users == 0:
                bpy.data.meshes.remove(old_mesh)

            applied += 1

        if applied == 0:
            self.report({'INFO'}, "选中的物体没有修改器")
        else:
            self.report({'INFO'}, f"已安全应用 {applied} 个物体的修改器")
        return {'FINISHED'}


class TOOLKIT_OT_OriginAlign(Operator):
    """Shift origin to bounding-box extents while preserving world-space position."""
    bl_idname = "toolkit.origin_align"
    bl_label = "原点对齐 (Origin Aligner)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        mode = context.scene.toolkit_origin_align_mode

        if not context.selected_objects:
            self.report({'WARNING'}, "请先选中物体")
            return {'CANCELLED'}

        aligned = 0

        for obj in context.selected_objects:
            if obj.type != 'MESH' or not obj.data:
                continue

            bbox = obj.bound_box

            # --- 计算目标中心点（局部坐标） ---
            if mode == 'CENTER':
                target = Vector((0.0, 0.0, 0.0))
                for corner in bbox:
                    target += Vector(corner)
                target /= 8.0

            elif mode == 'BOTTOM':
                xs = [c[0] for c in bbox]
                ys = [c[1] for c in bbox]
                zs = [c[2] for c in bbox]
                target = Vector(
                    ((min(xs) + max(xs)) / 2.0,
                     (min(ys) + max(ys)) / 2.0,
                     min(zs))
                )

            elif mode == 'TOP':
                xs = [c[0] for c in bbox]
                ys = [c[1] for c in bbox]
                zs = [c[2] for c in bbox]
                target = Vector(
                    ((min(xs) + max(xs)) / 2.0,
                     (min(ys) + max(ys)) / 2.0,
                     max(zs))
                )
            else:
                continue

            # --- 数据安全：共享网格先独立化 ---
            if obj.data.users > 1:
                obj.data = obj.data.copy()

            # --- 底层算法：移动顶点 → 反向补偿世界位移 ---
            for v in obj.data.vertices:
                v.co.x -= target.x
                v.co.y -= target.y
                v.co.z -= target.z

            # 补偿量 = rotation @ scale @ target (取 matrix_world 的 3x3 部分)
            world_offset = obj.matrix_world.to_3x3() @ target
            obj.location += world_offset

            aligned += 1

        mode_names = {'CENTER': "几何中心", 'BOTTOM': "底面中心", 'TOP': "顶面中心"}
        self.report(
            {'INFO'},
            f"已将 {aligned} 个物体的原点对齐到: {mode_names.get(mode, mode)}"
        )
        return {'FINISHED'}


class TOOLKIT_OT_ClearMaterials(Operator):
    """Remove all material slots from selected objects."""
    bl_idname = "toolkit.clear_materials"
    bl_label = "清空材质槽 (Clear Materials)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not context.selected_objects:
            self.report({'WARNING'}, "请先选中物体")
            return {'CANCELLED'}

        count = 0
        for obj in context.selected_objects:
            if not hasattr(obj.data, 'materials'):
                continue
            if len(obj.data.materials) > 0:
                obj.data.materials.clear()
                count += 1

        if count == 0:
            self.report({'INFO'}, "选中的物体没有材质槽")
        else:
            self.report({'INFO'}, f"已清空 {count} 个物体的材质槽")
        return {'FINISHED'}


# ============================================================
# Registration
# ============================================================

classes = [
    TOOLKIT_OT_MakeSingleUser,
    TOOLKIT_OT_ApplyModifiersSafe,
    TOOLKIT_OT_OriginAlign,
    TOOLKIT_OT_ClearMaterials,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
