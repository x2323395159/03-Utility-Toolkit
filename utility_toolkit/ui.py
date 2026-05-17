import bpy
from bpy.types import Panel, UIList


# ============================================================
# UIList — Polygon Inspector
# ============================================================

class TOOLKIT_UL_PolygonList(UIList):
    """Draw polygon rankings with instance icons and multi-select checkboxes."""
    bl_idname = "TOOLKIT_UL_PolygonList"

    def draw_item(self, context, layout, data, item, icon, active_data,
                  active_propname, index):
        if item.instance_type == 'SOURCE':
            item_icon = 'PINNED'
        elif item.instance_type == 'INSTANCE':
            item_icon = 'LINKED'
        else:
            item_icon = 'MESH_DATA'

        row = layout.row(align=True)
        row.prop(item, "selected", text="")
        split = row.split(factor=0.75)
        split.label(text=item.obj_name, icon=item_icon)
        split.label(text=f"{item.poly_count:,}")


# ============================================================
# Main Panel
# ============================================================

class TOOLKIT_PT_Main(Panel):
    """Utility Toolkit — scene optimization and asset management."""
    bl_label = "实用工具箱 (Utility Toolkit)"
    bl_idname = "TOOLKIT_PT_Main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Toolkit"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        # ================================================================
        # Module 1: 渲染优化 (Render Opt)
        # ================================================================
        row = layout.row()
        row.alignment = 'CENTER'
        row.label(text="— — 🎬 渲染优化 (Render Opt) — —")

        # Card 1: 基础优化
        box1 = layout.box()
        box1.label(text="1. 基础优化 (Basic Opt)")
        col = box1.column(align=True)
        col.operator("toolkit.sync_visibility")
        col.operator("toolkit.merge_duplicate_materials")
        col.operator("toolkit.strict_instancing")

        # Card 2: 面数审查器
        box2 = layout.box()
        box2.label(text="2. 面数审查器 (Polygon Inspector)")

        row = box2.row()
        row.operator("toolkit.scan_polygons", icon='VIEWZOOM')

        row = box2.row()
        row.template_list(
            "TOOLKIT_UL_PolygonList", "",
            scene, "toolkit_polygon_list",
            scene, "toolkit_polygon_list_index",
            rows=1,
        )

        row = box2.row(align=True)
        row.operator("toolkit.focus_polygon_item", text="聚焦 (Focus)", icon='VIEWZOOM')
        row.operator("toolkit.select_checked_polygon_items", icon='RESTRICT_SELECT_OFF')

        # ================================================================
        # Module 2: 文件整理 (File Organization)
        # ================================================================
        row = layout.row()  
        row.alignment = 'CENTER'
        row.label(text="— — 📁 文件整理 (File Organization) — —")

        # Card 1: 批量重命名
        box1 = layout.box()
        box1.label(text="1. 批量重命名 (Batch Rename)")

        row = box1.row(align=True)
        row.prop(scene, "toolkit_rename_find", text="查找 (Find)")
        row.prop(scene, "toolkit_rename_replace", text="替换 (Replace)")

        row = box1.row(align=True)
        row.prop(scene, "toolkit_rename_objects", text="物体 (Obj)", toggle=True)
        row.prop(scene, "toolkit_rename_collections", text="集合 (col)", toggle=True)
        row.prop(scene, "toolkit_rename_materials", text="材质 (Mtl)", toggle=True)

        row = box1.row(align=True)
        row.prop(scene, "toolkit_rename_selected_only", text="仅选中项 (Selected Only)")
        row.operator("toolkit.batch_rename")

        # Card 2: 资产筛选
        box2 = layout.box()
        box2.label(text="2. 资产筛选 (Asset Filter)")

        row = box2.row(align=True)
        row.prop(scene, "toolkit_select_type", text="")
        row.operator("toolkit.select_by_type", text="选中 (Select)")

        # Card 3: 场景清理
        box3 = layout.box()
        box3.label(text="3. 场景清理 (Scene Purge)")

        row = box3.row(align=True)
        row.prop(scene, "toolkit_purge_mode", text="")
        row.operator("toolkit.smart_purge", text="执行 (Execute)")

        row = box3.row()
        row.operator("toolkit.remove_exact_duplicates")

        # ================================================================
        # Module 3: 实用工具 (Utility Tools)
        # ================================================================
        row = layout.row()
        row.alignment = 'CENTER'
        row.label(text="— — 🛠️ 实用工具 (Utility Tools) — —")

        # Card 1: 数据操作
        box1 = layout.box()
        box1.label(text="1. 数据操作 (Data Ops)")
        col = box1.column(align=True)
        col.operator("toolkit.make_single_user")
        col.operator("toolkit.apply_modifiers_safe")

        # Card 2: 变换控制
        box2 = layout.box()
        box2.label(text="2. 原点控制 (Origin Control)")

        row = box2.row(align=True)
        row.prop(scene, "toolkit_origin_align_mode", text="")
        row.operator("toolkit.origin_align", text="应用 (Apply)")

        # Card 3: 材质操作
        box3 = layout.box()
        box3.label(text="3. 材质操作 (Material Ops)")
        box3.operator("toolkit.clear_materials")


# ============================================================
# Registration
# ============================================================

classes = [
    TOOLKIT_UL_PolygonList,
    TOOLKIT_PT_Main,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
