import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    StringProperty,
    BoolProperty,
    IntProperty,
    EnumProperty,
    CollectionProperty,
)


# ============================================================
# Property Groups
# ============================================================

class TOOLKIT_PG_PolygonItem(PropertyGroup):
    """Single entry in the polygon inspector cache."""
    obj_name: StringProperty(name="Name")
    poly_count: IntProperty(name="Faces")
    instance_type: StringProperty(
        name="Instance Type",
        default='NONE',  # 'SOURCE', 'INSTANCE', 'NONE'
    )
    selected: BoolProperty(name="Select", default=False)


# ============================================================
# Registration
# ============================================================

classes = [
    TOOLKIT_PG_PolygonItem,
]


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    # Polygon Inspector cache
    bpy.types.Scene.toolkit_polygon_list = CollectionProperty(type=TOOLKIT_PG_PolygonItem)
    bpy.types.Scene.toolkit_polygon_list_index = IntProperty(default=0)

    # Batch Rename options
    bpy.types.Scene.toolkit_rename_find = StringProperty(name="Find", default="")
    bpy.types.Scene.toolkit_rename_replace = StringProperty(name="Replace", default="")
    bpy.types.Scene.toolkit_rename_objects = BoolProperty(name="Object Names", default=True)
    bpy.types.Scene.toolkit_rename_collections = BoolProperty(name="Collection Names", default=False)
    bpy.types.Scene.toolkit_rename_materials = BoolProperty(name="Material Names", default=False)
    bpy.types.Scene.toolkit_rename_selected_only = BoolProperty(name="Selected Only", default=True)

    # Select by Type
    bpy.types.Scene.toolkit_select_type = EnumProperty(
        name="Select Type",
        items=[
            ('LIGHT', "灯光 (Lights)", ""),
            ('CAMERA', "相机 (Cameras)", ""),
            ('EMPTY', "空物体 (Empties)", ""),
            ('CURVE', "曲线 (Curves)", ""),
        ],
        default='LIGHT',
    )

    # Smart Purge mode
    bpy.types.Scene.toolkit_purge_mode = EnumProperty(
        name="Purge Mode",
        items=[
            ('UNUSED_AND_EMPTY', "无用数据 + 孤立空物体/零面网格", "清理未使用数据块，无绑定关系的空物体，以及面数为0的Mesh"),
            ('HIDDEN_ALL', "全局隐藏且无绑定物", "清理视图和渲染均不可见，且没有父子/约束/驱动绑定的物体"),
        ],
        default='UNUSED_AND_EMPTY',
    )

    # Origin Aligner mode
    bpy.types.Scene.toolkit_origin_align_mode = EnumProperty(
        name="Origin Align Mode",
        items=[
            ('BOTTOM', "底面中心 (Bottom)", ""),
            ('CENTER', "几何中心 (Center)", ""),
            ('TOP', "顶面中心 (Top)", ""),
        ],
        default='CENTER',
    )


def unregister():
    del bpy.types.Scene.toolkit_polygon_list
    del bpy.types.Scene.toolkit_polygon_list_index
    del bpy.types.Scene.toolkit_rename_find
    del bpy.types.Scene.toolkit_rename_replace
    del bpy.types.Scene.toolkit_rename_objects
    del bpy.types.Scene.toolkit_rename_collections
    del bpy.types.Scene.toolkit_rename_materials
    del bpy.types.Scene.toolkit_rename_selected_only
    del bpy.types.Scene.toolkit_select_type
    del bpy.types.Scene.toolkit_purge_mode
    del bpy.types.Scene.toolkit_origin_align_mode

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
