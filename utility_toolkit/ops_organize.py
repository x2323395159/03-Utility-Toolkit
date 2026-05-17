import bpy
import hashlib
from mathutils import Vector
from collections import defaultdict
from bpy.types import Operator


# ============================================================
# Helpers
# ============================================================


def _get_mesh_hash_simple(mesh):
    """归一化顶点 Hash。"""
    verts = [(v.co.x, v.co.y, v.co.z) for v in mesh.vertices]
    if not verts:
        return "EMPTY:" + str(len(mesh.polygons))

    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    ex, ey, ez = max_x - min_x, max_y - min_y, max_z - min_z

    norm = []
    for x, y, z in verts:
        nx = round((x - min_x) / ex, 4) if ex > 1e-8 else 0.0
        ny = round((y - min_y) / ey, 4) if ey > 1e-8 else 0.0
        nz = round((z - min_z) / ez, 4) if ez > 1e-8 else 0.0
        norm.append(f"{nx:.4f},{ny:.4f},{nz:.4f}")
    norm.sort()
    return hashlib.md5("|".join(norm).encode()).hexdigest()


def _get_material_slots_key(obj):
    """返回物体材质槽的签名，用于重叠判定时的材质一致性校验。"""
    names = []
    for slot in obj.material_slots:
        names.append(slot.material.name if slot.material else "__EMPTY__")
    return tuple(names)


def _has_name_suffix(name):
    """判断名称是否以 .001, .002 等后缀结尾。"""
    parts = name.rsplit('.', 1)
    return len(parts) == 2 and parts[1].isdigit()


def _is_referenced(obj):
    """
    检查物体是否被其他物体的修改器或约束引用。
    遍历 bpy.data.objects 中所有物体（排除自身），
    检查每个修改器的 .object/.target 和每个约束的 .target。
    """
    for other in bpy.data.objects:
        if other == obj:
            continue
        for mod in other.modifiers:
            if hasattr(mod, "object") and mod.object == obj:
                return True
            if hasattr(mod, "target") and mod.target == obj:
                return True
        for con in other.constraints:
            if hasattr(con, "target") and con.target == obj:
                return True
    return False


def _is_protected_empty(obj):
    """
    检查 Empty 物体是否应被保护（不被清理）。
    规则：名称以 ref/SYS/Geo 开头，或携带自定义属性（排除系统键）。
    """
    name_lower = obj.name.lower()
    for prefix in ('ref', 'sys', 'geo'):
        if name_lower.startswith(prefix):
            return True
    # 排除 _RNA_UI 等系统属性后检查自定义属性
    custom_count = sum(1 for k in obj.keys() if k not in {'_RNA_UI', 'cycles', 'cycles_visibility'})
    if custom_count > 0:
        return True
    return False



# ============================================================
# Module 2 — File Organization Operators
# ============================================================

class TOOLKIT_OT_BatchRename(Operator):
    """Find-and-replace rename across object names, collection names, and/or materials."""
    bl_idname = "toolkit.batch_rename"
    bl_label = "批量重命名 (Batch Rename)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        find = scene.toolkit_rename_find
        replace = scene.toolkit_rename_replace

        if not find:
            self.report({'WARNING'}, "查找内容不能为空")
            return {'CANCELLED'}

        do_objects = scene.toolkit_rename_objects
        do_collections = scene.toolkit_rename_collections
        do_materials = scene.toolkit_rename_materials
        selected_only = scene.toolkit_rename_selected_only

        renamed = 0

        # --- 物体名称 ---
        if do_objects:
            targets = context.selected_objects if selected_only else list(bpy.data.objects)
            for obj in targets:
                try:
                    if find in obj.name:
                        obj.name = obj.name.replace(find, replace)
                        renamed += 1
                except Exception:
                    continue

        # --- 集合名称 ---
        if do_collections:
            if selected_only:
                cols = set()
                for obj in context.selected_objects:
                    for col in obj.users_collection:
                        cols.add(col)
                targets = list(cols)
            else:
                targets = list(bpy.data.collections)
            for col in targets:
                try:
                    if find in col.name:
                        col.name = col.name.replace(find, replace)
                        renamed += 1
                except Exception:
                    continue

        # --- 材质名称 ---
        if do_materials:
            if selected_only:
                mats = set()
                for obj in context.selected_objects:
                    for slot in obj.material_slots:
                        if slot.material:
                            mats.add(slot.material)
                targets = list(mats)
            else:
                targets = list(bpy.data.materials)
            for mat in targets:
                try:
                    if find in mat.name:
                        mat.name = mat.name.replace(find, replace)
                        renamed += 1
                except Exception:
                    continue

        self.report({'INFO'}, f"已重命名 {renamed} 个元素")
        return {'FINISHED'}


class TOOLKIT_OT_SelectByType(Operator):
    """Select all objects of the chosen type in the scene."""
    bl_idname = "toolkit.select_by_type"
    bl_label = "按类型选择 (Select by Type)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        target_type = context.scene.toolkit_select_type

        # 清空选区（Data API）
        for obj in context.scene.objects:
            obj.select_set(False)
        context.view_layer.objects.active = None

        count = 0
        first = None

        for obj in context.scene.objects:
            if obj.type != target_type:
                continue
            # 严防操作隐藏/不可见物体导致 Context 崩溃
            if not obj.visible_get():
                continue
            obj.select_set(True)
            if first is None:
                first = obj
            count += 1

        if first:
            context.view_layer.objects.active = first

        type_names = {
            'LIGHT': "灯光",
            'CAMERA': "相机",
            'EMPTY': "空物体",
            'CURVE': "曲线",
        }

        if count == 0:
            self.report({'WARNING'}, f"场景中没有可见的{type_names.get(target_type, target_type)}")
        else:
            self.report({'INFO'}, f"已选中 {count} 个{type_names.get(target_type, target_type)}")
        return {'FINISHED'}


class TOOLKIT_OT_SmartPurge(Operator):
    """Purge orphan data-blocks and safely remove unreferenced empty objects."""
    bl_idname = "toolkit.smart_purge"
    bl_label = "智能清理 (Smart Purge)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        mode = context.scene.toolkit_purge_mode

        if mode == 'UNUSED_AND_EMPTY':
            return self._execute_mode_unused_and_empty(context)
        elif mode == 'HIDDEN_ALL':
            return self._execute_mode_hidden_all(context)
        else:
            self.report({'WARNING'}, f"未知清理模式: {mode}")
            return {'CANCELLED'}

    def _execute_mode_unused_and_empty(self, context):
        removed_empty = 0
        removed_zero = 0
        purge_passes = 0
        skipped_protected = 0

        # 1. 清理孤立数据 — 循环至无新孤儿
        while purge_passes < 10:
            before = sum(len(getattr(bpy.data, attr)) for attr in (
                'meshes', 'materials', 'images', 'textures', 'actions', 'lights', 'curves'
            ))
            bpy.ops.outliner.orphans_purge(
                do_local_ids=True, do_linked_ids=False, do_recursive=True
            )
            after = sum(len(getattr(bpy.data, attr)) for attr in (
                'meshes', 'materials', 'images', 'textures', 'actions', 'lights', 'curves'
            ))
            purge_passes += 1
            if after == before:
                break

        # 2. 删除面数为 0 的网格物体
        for obj in list(context.scene.objects):
            if obj.type != 'MESH':
                continue
            if not obj.data or len(obj.data.polygons) == 0:
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                removed_zero += 1
                if mesh.users == 0 and mesh.name in bpy.data.meshes:
                    bpy.data.meshes.remove(mesh)

        # 3. 删除安全的空物体（无父级、无子级、无修改器/约束引用、非节点保护名）
        for obj in list(context.scene.objects):
            if obj.type != 'EMPTY':
                continue
            if obj.parent is not None:
                continue
            if len(obj.children) > 0:
                continue
            if _is_referenced(obj):
                continue
            # 防节点误杀：名称前缀保护 + 自定义属性保护
            if _is_protected_empty(obj):
                skipped_protected += 1
                continue
            bpy.data.objects.remove(obj, do_unlink=True)
            removed_empty += 1

        # 4. 二次清理（删除物体后可能产生新孤儿）
        bpy.ops.outliner.orphans_purge(
            do_local_ids=True, do_linked_ids=False, do_recursive=True
        )

        msg = f"清理完成: 删除 {removed_zero} 个零面网格, {removed_empty} 个孤立空物体"
        if skipped_protected:
            msg += f" (跳过 {skipped_protected} 个受保护空物体)"
        msg += f" (orphan 清理 {purge_passes} 轮)"
        self.report({'INFO'}, msg)
        return {'FINISHED'}

    def _execute_mode_hidden_all(self, context):
        removed = 0

        for obj in list(context.scene.objects):
            # 必须视口和渲染均不可见
            if not obj.hide_get():
                continue
            if not obj.hide_render:
                continue
            # 安全红线：无父子关系
            if obj.parent is not None:
                continue
            if len(obj.children) > 0:
                continue
            # 安全红线：无修改器/约束引用
            if _is_referenced(obj):
                continue
            # 防节点误杀
            if obj.type == 'EMPTY' and _is_protected_empty(obj):
                continue
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1

        self.report({'INFO'}, f"已清理 {removed} 个全局隐藏且无绑定的物体")
        return {'FINISHED'}


class TOOLKIT_OT_RemoveExactDuplicates(Operator):
    """Remove overlapping objects with identical hash and world-space transform."""
    bl_idname = "toolkit.remove_exact_duplicates"
    bl_label = "绝对重叠清除 (Remove Duplicates)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # 分组 key 综合（终极算法）:
        #   1. 顶点数 + 面数 + 材质槽名称序列 — 基础几何与材质身份
        #   2. 世界空间 8 点包围盒 — 将 bound_box 8 角点通过 matrix_world
        #      变换到世界坐标后全部 round(3) 组装为 tuple。
        #      此方案同时捕获位置/旋转/缩放，且无视原点偏移，杜绝归一化
        #      导致的跨缩放误判。
        #   3. 修改器类型序列 — 挂着不同修改器的物体绝不合并
        groups = defaultdict(list)
        for obj in context.scene.objects:
            if obj.type != 'MESH' or not obj.data:
                continue

            mesh = obj.data
            mw = obj.matrix_world

            # 世界空间 8 点包围盒 (24 个坐标值, tolerance 0.001)
            bbox_world = []
            for corner in obj.bound_box:
                wp = mw @ Vector(corner)
                bbox_world.append(round(wp.x, 3))
                bbox_world.append(round(wp.y, 3))
                bbox_world.append(round(wp.z, 3))

            key = (
                len(mesh.vertices),
                len(mesh.polygons),
                _get_material_slots_key(obj),
                tuple(bbox_world),
                tuple(mod.type for mod in obj.modifiers),
            )
            groups[key].append(obj)

        removed = 0
        skipped_groups = 0

        for candidates in groups.values():
            if len(candidates) < 2:
                continue

            # --- 防弑父惨剧：带子级的物体必须优先保留 ---
            parents = [o for o in candidates if len(o.children) > 0]
            if len(parents) >= 2:
                # 两个以上带子级，无法安全抉择，跳过整组
                print(
                    f"[Toolkit] 跳过重叠组 (含 {len(parents)} 个父级物体): "
                    f"{[o.name for o in parents]}"
                )
                skipped_groups += 1
                continue

            if len(parents) == 1:
                # 唯一父级 = 绝对幸存者
                ref = parents[0]
            else:
                # 无父级：按名称后缀+长度排序，保留最优者
                candidates.sort(key=lambda o: (_has_name_suffix(o.name), len(o.name)))
                ref = candidates[0]

            for obj in candidates:
                if obj == ref:
                    continue
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1

        msg = f"已清除 {removed} 个绝对重叠物体"
        if skipped_groups:
            msg += f" (跳过 {skipped_groups} 组含多父级的冲突组)"
        self.report({'INFO'}, msg)
        return {'FINISHED'}


# ============================================================
# Registration
# ============================================================

classes = [
    TOOLKIT_OT_BatchRename,
    TOOLKIT_OT_SelectByType,
    TOOLKIT_OT_SmartPurge,
    TOOLKIT_OT_RemoveExactDuplicates,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
