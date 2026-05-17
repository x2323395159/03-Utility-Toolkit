# 核心算法说明书 (Core Algorithms)

本说明书旨在解析 Toolkit V1.0 底层的数据处理逻辑与数学原理，为后续的维护和引擎管线移植提供技术参考。本工具的开发严格遵循 Technical Artist 的工业标准，最大程度剥离了对不可靠原生 `bpy.ops` 的依赖。

---

## 1. 材质深度签名算法 (Material Deep Signature)

**业务挑战 (The Challenge):** 在执行实例去重时，简单的按名称匹配极易出现“同名不同质”的情况。尤其是在导入外部资产库时，Blender 的材质重名后缀机制 (`.001`) 会导致本应相同的材质被判定为不同。

**实现逻辑 (Implementation):**
我们将检测维度深入到节点的底层结构。算法 `get_material_hash` 不仅提取了 `roughness` 和 `metallic` 等基础 PBR 属性，更关键的是，它会解析 `material.node_tree.nodes`，提取所有节点的 `type` 并进行排序哈希。
这构建了一套“材质指纹”：只要两个材质的物理外观参数和节点拓扑结构一致，即便名称不同，它们也会生成相同的 MD5 签名，从而实现完美去重。

---

## 2. 世界空间包围盒与重叠检测 (World-space AABB & Duplicate Removal)

**业务挑战 (The Challenge):** Blender 用户在复制物体后经常会意外偏移物体的原点 (Origin) 或执行“应用变换 (Apply Transform)”。此时，常规的 `location / rotation / scale` 比较算法会彻底失效，导致大量绝对重叠的垃圾模型无法被清理。

**实现逻辑与数学 (Math):**
我们放弃了归一化判定，转而采用绝对物理空间的 8 点坐标检测。
算法 `get_world_space_aabb_hash` 会提取局部的 8 个边界框顶点 `obj.bound_box`，并通过矩阵乘法 `obj.matrix_world @ Vector(p)` 将其转换到世界坐标系。
这 8 个世界坐标点被四舍五入到 3 位小数后，结合网格的顶点/面数、材质槽序列、以及修改器列表，共同构成一个严苛的 `Tuple` Hash 键。这种方法完美无视了原点的位置，只关心物体在空间中占据的绝对体积。

**防御性编程 (Defensive Programming):**
在最终删除阶段，针对判定为重叠的候选组，我们加入了“防弑父补丁”：强制检测 `len(obj.children) > 0`。带有子级的重叠体将获得最高保留优先级，防止在清理重复桌面时，将桌上的水杯一并连坐销毁。

---

## 3. 基于依赖图的安全网格提取 (Safe Evaluated Mesh via Depsgraph)

**业务挑战 (The Challenge):** 原生操作符 `bpy.ops.object.modifier_apply` 存在诸多限制：当网格处于多用户状态 (Multi-user Data) 或带有形态键 (Shape Keys) 时，强行应用修改器会直接抛出运行期崩溃 (RuntimeError)。

**实现逻辑 (Implementation):**
算法 `get_evaluated_mesh_safe` 采用了绕后“强拆”策略。
我们获取当前场景的评估依赖图 `depsgraph = bpy.context.evaluated_depsgraph_get()`，从中提取出物体的评估结果（即所有修改器计算完毕后的临时最终形态）。随后，利用 Data API `bpy.data.meshes.new_from_object(eval_obj)` 直接从该临时状态“快照”出一个全新的独立网格，并替换掉原网格。此方法彻底免疫多用户共享限制。

---

## 4. 顶点级原点矩阵对齐 (Origin Alignment via Matrix Compensation)

**业务挑战 (The Challenge):** 利用原生工具重置原点到底部，往往需要先移动 3D 游标，再将原点移动到游标，这在脚本中涉及复杂的上下文切换，且无法精确计算。

**实现逻辑与数学 (Math):**
算法 `align_origin_to_bottom` 通过底层几何运算实现视觉静止。
1. **局部重置**：计算出包围盒底部中心的局部坐标 `target_local_origin`，将网格的所有顶点坐标减去该向量（物理下移网格）。
2. **世界补偿**：为了不让物体在视图中真的掉下去，必须将物体的世界坐标 `obj.location` 向上加回对应距离。关键在于，必须将局部偏移量乘以物体的 3x3 旋转缩放矩阵 `matrix_rot_scale @ target_local_origin`，确保在物体发生非均匀缩放或旋转时，空间补偿依然精准无误。

---

## 5. 核心 API 避坑指南 (API Pitfalls & Interventions)

在工具箱的开发中，我们固化了以下关键拦截策略：
* **不可见 Context 崩溃拦截**：无论是修改聚焦状态还是进行批量选择，所有 `obj.select_set(True)` 操作前，**必须**使用 `if not obj.visible_get():` 进行拦截。被隐藏集合霸权覆盖的物体强行选中会导致直接崩溃。
* **节点与系统保护机制**：在执行清理 (Purge) 操作时，严禁使用粗暴的 `try...except Exception: continue` 吞噬错误。针对空物体 (Empty) 的清理，需额外校验名称前缀 (如 `SYS_`, `ref`) 及自定义属性，防止误杀被 Geometry Nodes 作为参考点的幽灵资产。
* **现代上下文重载**：在执行 3D 视图交互（如 Focus）时，全面弃用已淘汰的 `context.copy()` 字典覆写，强制采用 `with context.temp_override(window=window, area=area, region=region):` 上下文管理器，保障新版 Blender 兼容性。