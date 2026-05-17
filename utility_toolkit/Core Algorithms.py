import bpy
import bmesh
import math
import hashlib
from collections import defaultdict
from mathutils import Vector

# ==========================================
# 1. 归一化顶点哈希与材质深度签名 (Instance Deduplication)
# ==========================================
def get_material_hash(material):
    """提取材质的深度唯一特征"""
    if not material:
        return "None"
    
    # 基础属性
    base_hash = [
        material.name,
        str(material.use_nodes),
        str(round(material.roughness, 3)) if hasattr(material, 'roughness') else "0",
        str(round(material.metallic, 3)) if hasattr(material, 'metallic') else "0"
    ]
    
    # 节点特征 (如果使用节点)
    if material.use_nodes and material.node_tree:
        node_types = sorted([node.type for node in material.node_tree.nodes])
        base_hash.extend(node_types)
        
    return hashlib.md5("_".join(base_hash).encode()).hexdigest()

def get_mesh_hash_simple(mesh, normalize=True):
    """
    提取网格基础特征。
    normalize: 如果为 True，仅提取顶点/面数，忽略空间位置 (用于实例去重)。
    """
    if not mesh:
        return "None"
    
    hash_data = [
        str(len(mesh.vertices)),
        str(len(mesh.polygons)),
        str(len(mesh.edges))
    ]
    return hashlib.md5("_".join(hash_data).encode()).hexdigest()


# ==========================================
# 2. 世界空间绝对包围盒算法 (Exact Duplicate Removal)
# ==========================================
def get_world_space_aabb_hash(obj, tolerance=3):
    """
    计算基于世界空间的绝对包围盒 Hash，无视原点偏移。
    tolerance: 坐标圆整精度 (默认保留 3 位小数)。
    """
    if obj.type != 'MESH' or not obj.data:
        return None
        
    # 1. 基础网格特征
    mesh_hash = get_mesh_hash_simple(obj.data, normalize=True)
    
    # 2. 材质槽序列特征 (绝对红线)
    mat_slots = tuple(slot.name if slot.material else "None" for slot in obj.material_slots)
    
    # 3. 拦截修改器陷阱
    mod_types = tuple(mod.type for mod in obj.modifiers)
    
    # 4. 世界空间 8 点包围盒
    matrix = obj.matrix_world
    world_bbox = []
    for p in obj.bound_box:
        # 将局部点转换到世界空间
        world_p = matrix @ Vector(p)
        world_bbox.append((
            round(world_p.x, tolerance),
            round(world_p.y, tolerance),
            round(world_p.z, tolerance)
        ))
        
    return (mesh_hash, mat_slots, mod_types, tuple(world_bbox))


# ==========================================
# 3. 安全评估网格提取 (Safe Modifiers Apply)
# ==========================================
def get_evaluated_mesh_safe(obj, depsgraph=None):
    """
    利用依赖图提取评估后的网格，无视多用户和形态键限制。
    """
    if not depsgraph:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        
    eval_obj = obj.evaluated_get(depsgraph)
    
    try:
        # 强制生成包含所有修改器结果的新网格数据
        new_mesh = bpy.data.meshes.new_from_object(eval_obj)
        return new_mesh
    except Exception as e:
        print(f"提取评估网格失败: {e}")
        return None


# ==========================================
# 4. 顶点位移结合矩阵补偿 (Origin Alignment)
# ==========================================
def align_origin_to_bottom(obj):
    """
    纯算法重置原点到底部中心，不依赖 bpy.ops。
    """
    if obj.type != 'MESH' or not obj.data:
        return False
        
    # 计算局部包围盒的底部中心
    bbox = [Vector(b) for b in obj.bound_box]
    center_x = sum(v.x for v in bbox) / 8.0
    center_y = sum(v.y for v in bbox) / 8.0
    min_z = min(v.z for v in bbox)
    
    target_local_origin = Vector((center_x, center_y, min_z))
    
    if target_local_origin.length < 0.0001:
        return True # 已经在底部了
        
    # 1. 修改顶点数据 (视觉上将物体下移)
    mesh = obj.data
    for v in mesh.vertices:
        v.co -= target_local_origin
        
    # 2. 补偿物体位置 (世界空间上拉回视觉位置)
    # 必须乘以 matrix_world 的 3x3 旋转缩放矩阵，确保方向正确
    matrix_rot_scale = obj.matrix_world.to_3x3()
    world_offset = matrix_rot_scale @ target_local_origin
    obj.location += world_offset
    
    # 强制更新数据
    mesh.update()
    return True