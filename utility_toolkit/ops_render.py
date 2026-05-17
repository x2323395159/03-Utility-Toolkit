import bpy
import hashlib

from collections import defaultdict
from bpy.types import Operator


# ============================================================
# Helpers
# ============================================================

def _safe_get_attr(obj, attr, default=None):
    """安全获取属性，防止 Blender 版本差异导致属性缺失报错。"""
    return getattr(obj, attr, default)


def _get_mesh_hash(mesh):
    """
    归一化顶点 Hash。
    将顶点坐标归一化到局部包围盒 [0,1] 区间，排序后取 MD5，
    确保 hash 不受世界位移/旋转/顶点顺序影响。
    """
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


def _get_mesh_extent(mesh):
    """返回网格包围盒在各轴上的尺寸 (x, y, z)。"""
    verts = [(v.co.x, v.co.y, v.co.z) for v in mesh.vertices]
    if not verts:
        return (0.0, 0.0, 0.0)
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def _get_material_slots_key(obj):
    """返回物体材质槽的签名 (材质名称元组)，用于实例去重时的材质一致性校验。"""
    names = []
    for slot in obj.material_slots:
        names.append(slot.material.name if slot.material else "__EMPTY__")
    return tuple(names)


def _get_material_signature(mat):
    """
    生成材质的完整特征签名。
    包含：基础属性 + 节点列表（类型/位置/参数）+ 连线拓扑（from_node/socket → to_node/socket）。
    连线部分遍历 tree.links 提取完整四元组，确保拓扑 100% 一致才合并。
    """
    base = (
        _safe_get_attr(mat, "blend_method", "OPAQUE"),
        _safe_get_attr(mat, "shadow_method", "UNKNOWN"),
        _safe_get_attr(mat, "use_backface_culling", False),
    )

    if not mat.use_nodes or not mat.node_tree:
        color = tuple(mat.diffuse_color) if hasattr(mat, "diffuse_color") else (0, 0, 0, 1)
        return ("NO_NODES", color, getattr(mat, "roughness", 0.5), base)

    tree = mat.node_tree

    # --- 节点签名 ---
    sorted_nodes = sorted(tree.nodes, key=lambda n: (n.type, n.location.x, n.location.y))
    nodes_sig = []
    for node in sorted_nodes:
        nd = [node.type]

        if node.type == 'TEX_IMAGE':
            if node.image:
                nd.append(node.image.name)
                cs = _safe_get_attr(node.image.colorspace_settings, "name", "sRGB")
                nd.append(cs)
            else:
                nd.append("NO_IMAGE")

        elif hasattr(node, "inputs"):
            if node.type == 'VALUE':
                nd.append(round(node.outputs[0].default_value, 4))
            elif node.type == 'RGB':
                col = node.outputs[0].default_value
                nd.append(tuple(round(c, 4) for c in col))

            for sock in node.inputs:
                if not sock.is_linked and hasattr(sock, "default_value"):
                    val = sock.default_value
                    if isinstance(val, (float, int)):
                        nd.append(round(val, 4))
                    elif isinstance(val, str):
                        nd.append(val)
                    elif hasattr(val, "__len__"):
                        try:
                            nd.append(tuple(round(x, 4) for x in val))
                        except Exception:
                            nd.append(str(val))

        nodes_sig.append(tuple(nd))

    # --- 连线签名（致命漏洞修复） ---
    link_sigs = []
    for link in tree.links:
        entry = (
            link.from_node.name if link.from_node else "?",
            link.from_socket.name if link.from_socket else "?",
            link.to_node.name if link.to_node else "?",
            link.to_socket.name if link.to_socket else "?",
        )
        link_sigs.append(entry)
    link_sigs.sort()

    return (tuple(nodes_sig), tuple(link_sigs), base)


def _sync_layer_collection_recursive(lc, counter):
    """递归遍历 layer_collection 树，将小眼睛状态同步到 collection.hide_render。"""
    try:
        val = lc.hide_viewport
        if lc.collection.hide_render != val:
            lc.collection.hide_render = val
            counter[0] += 1
    except Exception:
        pass
    for child in lc.children:
        _sync_layer_collection_recursive(child, counter)


# ============================================================
# Module 1 — Render Optimization Operators
# ============================================================

class TOOLKIT_OT_SyncVisibility(Operator):
    """Sync viewport visibility to render visibility for selected or all objects."""
    bl_idname = "toolkit.sync_visibility"
    bl_label = "同步视图渲染状态 (Sync Visibility)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        objects = bpy.data.objects

        # 1. 物体可见性同步
        synced_obj = 0
        for obj in objects:
            try:
                val = obj.hide_get()
                if obj.hide_render != val:
                    obj.hide_render = val
                    synced_obj += 1
            except Exception:
                continue

        # 2. 集合可见性同步 — 递归遍历 layer_collection 树（小眼睛图标）
        synced_col = [0]
        for lc in context.view_layer.layer_collection.children:
            _sync_layer_collection_recursive(lc, synced_col)

        # 3. 修改器可见性同步
        synced_mod = 0
        for obj in objects:
            try:
                for mod in obj.modifiers:
                    if mod.show_render != mod.show_viewport:
                        mod.show_render = mod.show_viewport
                        synced_mod += 1
            except Exception:
                continue

        msg = f"已同步 {synced_obj} 个物体"
        if synced_col[0]:
            msg += f", {synced_col[0]} 个集合"
        if synced_mod:
            msg += f", {synced_mod} 个修改器"
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class TOOLKIT_OT_MergeDuplicateMaterials(Operator):
    """Merge duplicate materials (e.g. Mat.001 → Mat) by naming convention."""
    bl_idname = "toolkit.merge_duplicate_materials"
    bl_label = "合并重复材质 (Merge Duplicate Mtl)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # Smart scope: 有选中 → 只处理选中物体关联的材质；无选中 → 全场景
        if context.selected_objects:
            materials_set = set()
            for obj in context.selected_objects:
                for slot in obj.material_slots:
                    if slot.material and not slot.material.is_grease_pencil:
                        materials_set.add(slot.material)
            candidates = sorted(materials_set, key=lambda m: len(m.name))
        else:
            mats = list(bpy.data.materials)
            candidates = [m for m in mats if not m.is_grease_pencil]
            candidates.sort(key=lambda m: len(m.name))

        unique = {}
        merged = 0

        for mat in candidates:
            if mat.name.startswith("."):
                continue
            try:
                sig = _get_material_signature(mat)
            except Exception:
                continue

            if sig in unique:
                master = unique[sig]
                if mat != master:
                    mat.user_remap(master)
                    bpy.data.materials.remove(mat)
                    merged += 1
            else:
                unique[sig] = mat

        self.report({'INFO'}, f"已合并 {merged} 个重复材质")
        return {'FINISHED'}



class TOOLKIT_OT_StrictInstancing(Operator):
    """Replace identical mesh+material combos with shared data instances."""
    bl_idname = "toolkit.strict_instancing"
    bl_label = "物体关联/实例去重 (Strict Instancing)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # Smart scope: 有选中 → 只处理选中网格；无选中 → 全场景网格
        if context.selected_objects:
            meshes = [obj for obj in context.selected_objects if obj.type == 'MESH' and obj.data]
        else:
            meshes = [obj for obj in context.scene.objects if obj.type == 'MESH' and obj.data]

        # 第一层分组：顶点数 + 边数 + 面数 + 环数 + 包围盒（1 位小数）
        pre_groups = defaultdict(list)
        for obj in meshes:
            m = obj.data
            ext = _get_mesh_extent(m)
            key = (
                len(m.vertices),
                len(m.edges),
                len(m.polygons),
                len(m.loops),
                round(ext[0], 1),
                round(ext[1], 1),
                round(ext[2], 1),
            )
            pre_groups[key].append(obj)

        master_count = 0
        instanced_count = 0

        for group in pre_groups.values():
            if len(group) < 2:
                continue

            # 第二层分组：顶点 Hash + 材质槽签名
            hash_groups = defaultdict(list)
            for obj in group:
                mesh_hash = _get_mesh_hash(obj.data)
                mat_key = _get_material_slots_key(obj)
                full_key = (mesh_hash, mat_key)
                hash_groups[full_key].append(obj)

            for candidates in hash_groups.values():
                if len(candidates) < 2:
                    continue
                # 如果所有候选已共享同一 data，跳过
                unique_data = set(id(o.data) for o in candidates)
                if len(unique_data) <= 1:
                    continue

                master_count += 1
                candidates.sort(key=lambda o: o.name)
                ref = candidates[0]
                ref_ext = _get_mesh_extent(ref.data)
                for obj in candidates[1:]:
                    if obj.data == ref.data:
                        continue
                    old = obj.data
                    old_ext = _get_mesh_extent(old)
                    # 逐轴安全缩放补偿（分母为 0 时保持 1.0）
                    sx = old_ext[0] / ref_ext[0] if abs(ref_ext[0]) > 1e-8 else 1.0
                    sy = old_ext[1] / ref_ext[1] if abs(ref_ext[1]) > 1e-8 else 1.0
                    sz = old_ext[2] / ref_ext[2] if abs(ref_ext[2]) > 1e-8 else 1.0
                    obj.data = ref.data
                    obj.scale.x *= sx
                    obj.scale.y *= sy
                    obj.scale.z *= sz
                    instanced_count += 1
                    if old.users == 0:
                        bpy.data.meshes.remove(old)

        self.report(
            {'INFO'},
            f"实例去重完成: 发现 {master_count} 个基准网格，成功关联了 {instanced_count} 个重复物体"
        )
        return {'FINISHED'}


class TOOLKIT_OT_ScanPolygons(Operator):
    """Scan all mesh objects and cache polygon counts for the inspector."""
    bl_idname = "toolkit.scan_polygons"
    bl_label = "扫描场景 (Scan Scene)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        items = context.scene.toolkit_polygon_list
        items.clear()

        seen_meshes = set()
        entries = []

        for obj in context.scene.objects:
            if obj.type != 'MESH' or not obj.data or len(obj.data.polygons) == 0:
                continue

            if obj.data.users > 1:
                if obj.data not in seen_meshes:
                    role = 'SOURCE'
                    seen_meshes.add(obj.data)
                else:
                    role = 'INSTANCE'
            else:
                role = 'NONE'

            entries.append((obj.name, len(obj.data.polygons), role))

        entries.sort(key=lambda x: x[1], reverse=True)

        for obj_name, poly_count, role in entries:
            item = items.add()
            item.obj_name = obj_name
            item.poly_count = poly_count
            item.instance_type = role
            item.selected = False

        self.report({'INFO'}, f"已扫描 {len(entries)} 个网格物体")
        return {'FINISHED'}


class TOOLKIT_OT_FocusPolygonItem(Operator):
    """Focus the 3D viewport on the selected polygon list item."""
    bl_idname = "toolkit.focus_polygon_item"
    bl_label = "聚焦 (Focus)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        items = context.scene.toolkit_polygon_list
        index = context.scene.toolkit_polygon_list_index

        if index < 0 or index >= len(items):
            self.report({'WARNING'}, "无效的列表索引")
            return {'CANCELLED'}

        item = items[index]
        obj = bpy.data.objects.get(item.obj_name)
        if obj is None:
            self.report({'WARNING'}, f"未找到物体: {item.obj_name}")
            return {'CANCELLED'}

        try:
            # 检查物体在当前视图层中是否可见（包括集合隐藏）
            if not obj.visible_get():
                self.report({'WARNING'}, f"聚焦失败: {obj.name} — 物体不可见（可能被集合隐藏）")
                return {'CANCELLED'}
            
            # 双重检查：物体本身是否在视口隐藏
            if obj.hide_viewport:
                self.report({'WARNING'}, f"聚焦失败: {obj.name} — 物体在视口中隐藏")
                return {'CANCELLED'}

            # 确保物体可选
            if obj.hide_select:
                obj.hide_select = False

            # 严格上下文隔离：清空选区 → 单选 → 设 Active
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            context.view_layer.objects.active = obj

            # 聚焦 3D 视图
            for window in context.window_manager.windows:
                screen = window.screen
                for area in screen.areas:
                    if area.type == 'VIEW_3D':
                        for region in area.regions:
                            if region.type == 'WINDOW':
                                override = context.copy()
                                override['window'] = window
                                override['screen'] = screen
                                override['area'] = area
                                override['region'] = region
                                with bpy.context.temp_override(**override):
                                    bpy.ops.view3d.view_selected()
                                break

        except Exception as e:
            self.report({'WARNING'}, f"聚焦失败: {obj.name} — {e}")
            return {'CANCELLED'}

        self.report({'INFO'}, f"已聚焦: {obj.name} ({item.poly_count:,} 面)")
        return {'FINISHED'}


class TOOLKIT_OT_SelectCheckedPolygonItems(Operator):
    """Select all checked objects in the 3D viewport."""
    bl_idname = "toolkit.select_checked_polygon_items"
    bl_label = "选中 (Select Checked)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        items = context.scene.toolkit_polygon_list

        # 严格上下文隔离：先清空选区
        bpy.ops.object.select_all(action='DESELECT')
        count = 0

        for item in items:
            if item.selected:
                obj = bpy.data.objects.get(item.obj_name)
                if obj:
                    obj.select_set(True)
                    if count == 0:
                        context.view_layer.objects.active = obj
                    count += 1

        if count == 0:
            self.report({'WARNING'}, "没有勾选任何网格")
        else:
            self.report({'INFO'}, f"已在视图中选中 {count} 个网格物体")

        return {'FINISHED'}


# ============================================================
# Registration
# ============================================================

classes = [
    TOOLKIT_OT_SyncVisibility,
    TOOLKIT_OT_MergeDuplicateMaterials,
    TOOLKIT_OT_StrictInstancing,
    TOOLKIT_OT_ScanPolygons,
    TOOLKIT_OT_FocusPolygonItem,
    TOOLKIT_OT_SelectCheckedPolygonItems,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
