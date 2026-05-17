# Blender Toolkit V1.0 (实用工具箱) — 技术需求文档

## 1. 项目概述
本项目旨在开发一个高度集成的 Blender 场景优化与资产整理插件。包含渲染优化、文件整理、实用工具三大模块，旨在提高白盒搭建、资产整合与引擎导出的工作效率。

## 2. 核心原则与架构

### 2.1 开发规范
* **遵循 `.cursorrules`**：严格遵守数据层优先、防多用户冲突、禁用循环 Ops 等原则。
* **模块化设计**：按功能拆分为独立 Python 文件，通过 `__init__.py` 统一注册和绘制 UI。
* **卡片化 UI 布局**：每个功能模块独立一个 `layout.box()` 卡片，大模块标题居中并以 `— —` 破折号修饰，卡片首行以数字序号 (`1.`, `2.`, `3.`) 标明层级。

### 2.2 多文件模块化架构

```
utility_toolkit/
├── __init__.py          ← 总入口，导入子模块并按顺序调度 register()/unregister()
├── properties.py        ← PropertyGroup 定义 + 所有 Scene 属性注册/注销
├── ops_render.py        ← Module 1: 渲染优化 (✅ 已实现)
├── ops_organize.py      ← Module 2: 文件整理 (⏳ 占位)
├── ops_utility.py       ← Module 3: 实用工具 (⏳ 占位)
└── ui.py                ← UIList + Panel 绘制
```

| 文件 | 职能 | 状态 |
|---|---|---|
| `properties.py` | `TOOLKIT_PG_PolygonItem` 定义；11 个 `bpy.types.Scene` 属性注册/注销 | ✅ |
| `ui.py` | `TOOLKIT_UL_PolygonList` (UIList) + `TOOLKIT_PT_Main` (Panel) | ✅ |
| `ops_render.py` | 6 个渲染优化 Operator（全部真实逻辑） | ✅ |
| `ops_organize.py` | 4 个文件整理 Operator（execute 为 pass 占位） | ⏳ |
| `ops_utility.py` | 4 个实用工具 Operator（execute 为 pass 占位） | ⏳ |
| `__init__.py` | 导入子模块，按 `properties → ops_render → ops_organize → ops_utility → ui` 顺序注册 | ✅ |

**注册顺序依赖链**：`properties`（PropertyGroup + Scene 属性）→ `ops_*`（Operator 类）→ `ui`（Panel 引用 bl_idname 字符串）。注销时反向执行。

---

## 3. 面板注册信息
* **Panel Class**: `TOOLKIT_PT_Main`
* **bl_idname**: `TOOLKIT_PT_Main`
* **bl_label**: `实用工具箱 (Utility Toolkit)`
* **bl_space_type**: `VIEW_3D`
* **bl_region_type**: `UI`
* **bl_category**: `Toolkit`

---

## 4. 模块详情 (Module Specifications)

### 模块一：渲染优化 (Render Opt) — ✅ 已实现
**大标题**: `— — 🎬 渲染优化 (Render Opt) — —`（居中）

#### 卡片 1: 基础优化 (Basic Opt)
*Label*: `1. 基础优化 (Basic Opt)`（左对齐）

* **4.1.1 同步视图渲染状态 (Sync Visibility)**
  - **Operator**: `TOOLKIT_OT_SyncVisibility` / `bl_idname="toolkit.sync_visibility"` / `bl_label="同步视图渲染状态 (Sync Visibility)"`
  - **模式**: 全局强制同步 — 遍历 `bpy.data.objects` 中所有物体（不限于当前场景，含所有已加载数据块）。
  - **三段同步逻辑**:
    1. **物体层**: `obj.hide_render = obj.hide_get()` — 渲染可见性严格跟随视口可见性。外部链接库物体通过 `try/except` 跳过。
    2. **集合层**: 递归遍历 `context.view_layer.layer_collection.children`（小眼睛图标对应的 `lc.hide_viewport`），同步到 `lc.collection.hide_render`。使用辅助函数 `_sync_layer_collection_recursive(lc, counter)` 递归子集合。**此处必须使用 `layer_collection.hide_viewport`（眼睛图标），而非 `collection.hide_viewport`（显示器图标）——后者对应全局禁用，无法按视图层独立同步。**
    3. **修改器层**: 遍历所有物体的 `obj.modifiers`，同步 `mod.show_render = mod.show_viewport`。
  - **反馈**: `f"已同步 {synced_obj} 个物体, {synced_col} 个集合, {synced_mod} 个修改器"`
  - **关键辅助函数**: `_sync_layer_collection_recursive(lc, counter)` — 递归遍历 layer_collection 树，将 `lc.hide_viewport` 写入 `lc.collection.hide_render`，通过 `counter[0]` 可变列表累加计数。

* **4.1.2 合并重复材质 (Merge Duplicate Mtl)**
  - **Operator**: `TOOLKIT_OT_MergeDuplicateMaterials` / `bl_idname="toolkit.merge_duplicate_materials"` / `bl_label="合并重复材质 (Merge Duplicate Mtl)"`
  - **范围判断**: 有选中物体 → 仅处理选中物体的材质槽中的材质；无选中 → 全 `bpy.data.materials`（排除 grease_pencil）。候选按名称长度升序排列（短名优先匹配为 master）。
  - **核心算法** (`_get_material_signature`):
    - **基础属性**: `blend_method`, `shadow_method`, `use_backface_culling`（均通过 `_safe_get_attr` 安全获取）。
    - **节点签名**: 按 `(type, location.x, location.y)` 排序节点。对 `TEX_IMAGE` 节点提取图片名和色彩空间；对 `VALUE`/`RGB` 节点提取输出默认值；遍历 `node.inputs` 收集未连接的默认值（区分 float/int/str/tuple 类型）。
    - **连线签名（致命漏洞修复）**: 遍历 `tree.links`，对每条 link 提取 `(from_node.name, from_socket.name, to_node.name, to_socket.name)` 四元组，排序后纳入签名。**原参考代码仅使用 `len(tree.links)` 计数，无法区分拓扑差异**。
  - **合并动作**: `mat.user_remap(master)` 将所有用户重映射到 master → `bpy.data.materials.remove(mat)` 删除冗余材质。

* **4.1.3 严格实例去重 (Strict Instancing)**
  - **Operator**: `TOOLKIT_OT_StrictInstancing` / `bl_idname="toolkit.strict_instancing"` / `bl_label="物体关联/实例去重 (Strict Instancing)"`
  - **范围判断**: 有选中物体 → 仅处理选中中的 MESH；无选中 → 全场景 `context.scene.objects` 中的 MESH。
  - **两层分组算法**:
    - **第一层 (快速预筛)**: `(len(vertices), len(edges), len(polygons), len(loops), 包围盒extent×3(1位小数))` — 快速排除拓扑或尺寸明显不同的网格。
    - **第二层 (精确匹配)**: 归一化顶点 Hash (`_get_mesh_hash`) + 材质槽签名 (`_get_material_slots_key`)。**材质槽名称不一致的物体绝不合并**（绝对红线）。
  - **顶点 Hash**: 将所有顶点坐标归一化到局部包围盒 [0,1] 区间，四舍五入到 4 位小数，排序后用 MD5 生成 hash。确保 hash 不受世界位移/旋转/顶点顺序影响。
  - **缩放补偿**: 替换 `obj.data = ref.data` 后，逐轴计算包围盒比例 `old_ext[i] / ref_ext[i]`，安全除法（分母 < 1e-8 时保持 1.0），补偿到 `obj.scale`。**此时物体的 `matrix_world` 保持不变，视觉位置不动**。
  - **冗余清理**: 替换后若 `old.users == 0`，调用 `bpy.data.meshes.remove(old)` 释放孤立网格数据。
  - **反馈**: `f"实例去重完成: 发现 {master_count} 个基准网格，成功关联了 {instanced_count} 个重复物体"` — 强调"关联"和"基准"概念，不误导为"删除物体"。

#### 卡片 2: 面数审查器 (Polygon Inspector)
*Label*: `2. 面数审查器 (Polygon Inspector)`（左对齐）

* **4.2.1 扫描场景 (Scan Scene)**
  - **Operator**: `TOOLKIT_OT_ScanPolygons` / `bl_idname="toolkit.scan_polygons"` / `bl_label="扫描场景 (Scan Scene)"`
  - **核心逻辑**: 遍历 `context.scene.objects`（**严格遵守 `.cursorrules`：禁止遍历 `bpy.data.meshes` 读幽灵数据**）。仅统计 `type == 'MESH'` 且 `len(obj.data.polygons) > 0` 的物体。
  - **实例角色判定**: `obj.data.users > 1` 时，第一个遇见的标记为 `'SOURCE'`（PINNED 图标），后续共享同 data 的标记为 `'INSTANCE'`（LINKED 图标）；单用户标记为 `'NONE'`（MESH_DATA 图标）。使用 `seen_meshes` 集合追踪。
  - **排序**: 按 `poly_count` 降序排列后写入 `Scene.toolkit_polygon_list`。
  - **缓存结构** (`TOOLKIT_PG_PolygonItem`):
    - `obj_name`: StringProperty — 物体名称
    - `poly_count`: IntProperty — 面数
    - `instance_type`: StringProperty — `'SOURCE'` / `'INSTANCE'` / `'NONE'`
    - `selected`: BoolProperty — 勾选状态（默认 False）

* **4.2.2 聚焦 (Focus)**
  - **Operator**: `TOOLKIT_OT_FocusPolygonItem` / `bl_idname="toolkit.focus_polygon_item"` / `bl_label="聚焦 (Focus)"`
  - **终极排雷方案**（经过多轮迭代）:
    1. **索引校验**: `index < 0 or index >= len(items)` → `{'CANCELLED'}`
    2. **物体存在性**: `bpy.data.objects.get(item.obj_name)` → None → `{'CANCELLED'}`
    3. **可见性拦截** (两层):
       - `obj.visible_get()` — 检测物体在当前视图层中是否整体可见（**此 API 会自动检查所有父级集合的隐藏状态，是防范"集合隐藏霸权"的唯一可靠手段**）。不可见 → `{'CANCELLED'}` + WARNING 报告。
       - `obj.hide_viewport` — 检测物体自身是否在视口被单独隐藏。隐藏 → `{'CANCELLED'}` + WARNING 报告。
    4. **可选性修复**: 若 `obj.hide_select`，强制设为 `False`。
    5. **上下文隔离**: `bpy.ops.object.select_all(action='DESELECT')` → `obj.select_set(True)` → `context.view_layer.objects.active = obj`
    6. **3D 视图聚焦**: 使用 `bpy.context.temp_override(**override)` 现代语法（Blender 4.0+）在找到的 VIEW_3D / WINDOW 区域中执行 `bpy.ops.view3d.view_selected()`。
    7. **异常兜底**: 整个 try/except 包裹，失败返回 `{'CANCELLED'}` + 异常信息。

* **4.2.3 选中勾选项 (Select Checked)**
  - **Operator**: `TOOLKIT_OT_SelectCheckedPolygonItems` / `bl_idname="toolkit.select_checked_polygon_items"` / `bl_label="选中 (Select Checked)"`
  - **逻辑**: `bpy.ops.object.select_all(action='DESELECT')` 清空 → 遍历 `toolkit_polygon_list`，对 `item.selected == True` 的物体执行 `obj.select_set(True)`，第一个设为 `active`。

* **4.2.4 UIList 排版比例**
  - **类**: `TOOLKIT_UL_PolygonList` / `bl_idname="TOOLKIT_UL_PolygonList"`
  - **`draw_item` 布局**:
    - 整行: `row = layout.row(align=True)`
    - `row.prop(item, "selected", text="")` — 复选框
    - `split = row.split(factor=0.75)` — **3:1 比例分割**
    - 左侧 75%: `split.label(text=item.obj_name, icon=item_icon)` — 名称 + 实例图标
    - 右侧 25%: `split.label(text=f"{item.poly_count:,}")` — 千分位格式面数

---

### 模块二：文件整理 (File Organization) — ⏳ 待实现
**大标题**: `— — 📁 文件整理 (File Organization) — —`（居中）

#### 卡片 1: 批量重命名 (Batch Rename)
*Label*: `1. 批量重命名 (Batch Rename)`（左对齐）

* **Operator**: `TOOLKIT_OT_BatchRename` / `bl_idname="toolkit.batch_rename"` / `bl_label="批量重命名 (Batch Rename)"`
* **UI 控件**:
  - 查找/替换输入框: `Scene.toolkit_rename_find` (StringProperty) / `Scene.toolkit_rename_replace` (StringProperty)
  - 作用域勾选 (toggle):
    - `Scene.toolkit_rename_objects` (BoolProperty, default=True) — "物体 (Obj)"
    - `Scene.toolkit_rename_collections` (BoolProperty, default=False) — "集合 (col)"
    - `Scene.toolkit_rename_materials` (BoolProperty, default=False) — "材质 (Mtl)"
  - 范围选项: `Scene.toolkit_rename_selected_only` (BoolProperty, default=True) — "仅选中项 (Selected Only)"
* **逻辑** (待实现): 根据勾选的作用域，在物体名称、集合名称、材质名称中执行查找替换。支持仅对选中项生效。

#### 卡片 2: 资产筛选 (Asset Filter)
*Label*: `2. 资产筛选 (Asset Filter)`（左对齐）

* **交互模式**: 下拉菜单 + 按钮
* **Operator**: `TOOLKIT_OT_SelectByType` / `bl_idname="toolkit.select_by_type"` / `bl_label="按类型选择 (Select by Type)"` — execute 为 pass 占位
* **下拉属性**: `Scene.toolkit_select_type` (EnumProperty, default='LIGHT')
  - `'LIGHT'` — "灯光 (Lights)"
  - `'CAMERA'` — "相机 (Cameras)"
  - `'EMPTY'` — "空物体 (Empties)"
  - `'CURVE'` — "曲线 (Curves)"

#### 卡片 3: 场景清理 (Scene Purge)
*Label*: `3. 场景清理 (Scene Purge)`（左对齐）

* **4.3.1 智能清理 (Smart Purge)**
  - **交互模式**: 下拉菜单 + 按钮
  - **Operator**: `TOOLKIT_OT_SmartPurge` / `bl_idname="toolkit.smart_purge"` / `bl_label="智能清理 (Smart Purge)"` — execute 读取 `context.scene.toolkit_purge_mode` 后为 pass 占位
  - **下拉属性**: `Scene.toolkit_purge_mode` (EnumProperty, default='UNUSED_AND_EMPTY')
    - `'UNUSED_AND_EMPTY'` — "无用数据 + 孤立空物体/零面网格" — 清理未使用数据块，无绑定关系的空物体，以及面数为0的Mesh
    - `'HIDDEN_ALL'` — "全局隐藏且无绑定物" — 清理视图和渲染均不可见，且没有父子/约束/驱动绑定的物体
  - **安全约束**: 模式一需检查空物体无子级、无父级、且未被任何修改器或约束作为目标引用。模式二需验证 `hide_get()` 和 `hide_render` 均为 True。

* **4.3.2 绝对重叠清除 (Remove Duplicates)**
  - **Operator**: `TOOLKIT_OT_RemoveExactDuplicates` / `bl_idname="toolkit.remove_exact_duplicates"` / `bl_label="绝对重叠清除 (Remove Duplicates)"` — execute 为 pass 占位
  - **判定条件**: Hash 完全一致 + `location` 绝对误差 < 0.001 + `rotation_euler` 误差 < 0.001 + `scale` 误差 < 0.001。
  - **动作**: 保留其中一个，删除其余重叠物体。

---

### 模块三：实用工具 (Utility Tools) — ⏳ 待实现
**大标题**: `— — 🛠️ 实用工具 (Utility Tools) — —`（居中）

#### 卡片 1: 数据操作 (Data Ops)
*Label*: `1. 数据操作 (Data Ops)`（左对齐）

* **5.1.1 取消关联 (Make Single User)**
  - **Operator**: `TOOLKIT_OT_MakeSingleUser` / `bl_idname="toolkit.make_single_user"` / `bl_label="取消关联 (Make Single User)"` — execute 为 pass 占位
  - **逻辑**: 将选中物体的 `data` 及 `materials` 单用户化（`obj.data = obj.data.copy()`）。
* **5.1.2 安全应用修改器 (Apply Modifiers)**
  - **Operator**: `TOOLKIT_OT_ApplyModifiersSafe` / `bl_idname="toolkit.apply_modifiers_safe"` / `bl_label="安全应用修改器 (Apply Modifiers)"` — execute 为 pass 占位
  - **强制遵循 `.cursorrules`**: 必须使用 `evaluated_depsgraph_get()` 和 `new_from_object` 在数据层提取网格并替换，绝对禁止使用 `bpy.ops.object.modifier_apply`。

#### 卡片 2: 原点控制 (Origin Control)
*Label*: `2. 原点控制 (Origin Control)`（左对齐）

* **交互模式**: 下拉菜单 + 按钮
* **Operator**: `TOOLKIT_OT_OriginAlign` / `bl_idname="toolkit.origin_align"` / `bl_label="原点对齐 (Origin Aligner)"` — execute 读取 `context.scene.toolkit_origin_align_mode` 后为 pass 占位
* **下拉属性**: `Scene.toolkit_origin_align_mode` (EnumProperty, default='CENTER')
  - `'BOTTOM'` — "底面中心 (Bottom)"
  - `'CENTER'` — "几何中心 (Center)"
  - `'TOP'` — "顶面中心 (Top)"
* **安全约束**: 修改前必须检查 `if obj.data.users > 1:`，若为 True 则先执行 `obj.data = obj.data.copy()`。

#### 卡片 3: 材质操作 (Material Ops)
*Label*: `3. 材质操作 (Material Ops)`（左对齐）

* **5.3.1 清空材质槽 (Clear Materials)**
  - **Operator**: `TOOLKIT_OT_ClearMaterials` / `bl_idname="toolkit.clear_materials"` / `bl_label="清空材质槽 (Clear Materials)"` — execute 为 pass 占位
  - **逻辑**: 一键清空选中物体的所有 `material_slots`。

---

## 5. Scene 属性注册清单

| 属性名 | 类型 | 默认值 | 所属功能 | 定义位置 |
|---|---|---|---|---|
| `toolkit_polygon_list` | CollectionProperty | — | 面数审查器缓存 | `properties.py` |
| `toolkit_polygon_list_index` | IntProperty | 0 | 面数审查器列表索引 | `properties.py` |
| `toolkit_rename_find` | StringProperty | `""` | 批量重命名 - 查找 | `properties.py` |
| `toolkit_rename_replace` | StringProperty | `""` | 批量重命名 - 替换 | `properties.py` |
| `toolkit_rename_objects` | BoolProperty | `True` | 批量重命名 - 物体名称 | `properties.py` |
| `toolkit_rename_collections` | BoolProperty | `False` | 批量重命名 - 集合名称 | `properties.py` |
| `toolkit_rename_materials` | BoolProperty | `False` | 批量重命名 - 材质名称 | `properties.py` |
| `toolkit_rename_selected_only` | BoolProperty | `True` | 批量重命名 - 仅选中项 | `properties.py` |
| `toolkit_select_type` | EnumProperty | `'LIGHT'` | 资产筛选 - 物体类型 | `properties.py` |
| `toolkit_purge_mode` | EnumProperty | `'UNUSED_AND_EMPTY'` | 智能清理 - 清理模式 | `properties.py` |
| `toolkit_origin_align_mode` | EnumProperty | `'CENTER'` | 原点对齐 - 对齐模式 | `properties.py` |

## 6. Operator 类注册清单

| 类名 | bl_idname | bl_label | 文件 | 状态 |
|---|---|---|---|---|
| `TOOLKIT_OT_SyncVisibility` | `toolkit.sync_visibility` | 同步视图渲染状态 (Sync Visibility) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_MergeDuplicateMaterials` | `toolkit.merge_duplicate_materials` | 合并重复材质 (Merge Duplicate Mtl) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_StrictInstancing` | `toolkit.strict_instancing` | 物体关联/实例去重 (Strict Instancing) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_ScanPolygons` | `toolkit.scan_polygons` | 扫描场景 (Scan Scene) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_FocusPolygonItem` | `toolkit.focus_polygon_item` | 聚焦 (Focus) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_SelectCheckedPolygonItems` | `toolkit.select_checked_polygon_items` | 选中 (Select Checked) | `ops_render.py` | ✅ |
| `TOOLKIT_OT_BatchRename` | `toolkit.batch_rename` | 批量重命名 (Batch Rename) | `ops_organize.py` | ⏳ |
| `TOOLKIT_OT_SelectByType` | `toolkit.select_by_type` | 按类型选择 (Select by Type) | `ops_organize.py` | ⏳ |
| `TOOLKIT_OT_SmartPurge` | `toolkit.smart_purge` | 智能清理 (Smart Purge) | `ops_organize.py` | ⏳ |
| `TOOLKIT_OT_RemoveExactDuplicates` | `toolkit.remove_exact_duplicates` | 绝对重叠清除 (Remove Duplicates) | `ops_organize.py` | ⏳ |
| `TOOLKIT_OT_MakeSingleUser` | `toolkit.make_single_user` | 取消关联 (Make Single User) | `ops_utility.py` | ⏳ |
| `TOOLKIT_OT_ApplyModifiersSafe` | `toolkit.apply_modifiers_safe` | 安全应用修改器 (Apply Modifiers) | `ops_utility.py` | ⏳ |
| `TOOLKIT_OT_OriginAlign` | `toolkit.origin_align` | 原点对齐 (Origin Aligner) | `ops_utility.py` | ⏳ |
| `TOOLKIT_OT_ClearMaterials` | `toolkit.clear_materials` | 清空材质槽 (Clear Materials) | `ops_utility.py` | ⏳ |

## 7. UI 交互规范
* 凡涉及删除、合并等高危操作，需在 Info 日志中明确打印操作数量。
* 每个功能模块使用独立 `layout.box()` 卡片隔离，模块大标题在 `layout` 上居中绘制并用 `— —` 修饰。
* **下拉菜单 + 按钮** 组合用于需要用户先选择模式的场景，下拉框 `text=""` 以节省空间，按钮文本为动作动词（"选中"/"执行"/"应用"）。
* `draw()` 方法禁止执行任何重度计算，只读取已缓存的属性。
* `UIList` 的 `draw_item` 使用 `split(factor=0.75)` 实现 3:1 名称/数值分栏。

## 8. 底层安全约束（继承自 `.cursorrules`）
* **绝对禁止在 `for` 循环中使用 `bpy.ops`** 进行批量处理（如 `modifier_apply`, `parent_clear`）。
* **修改器应用**：必须使用 `evaluated_depsgraph_get()` + `new_from_object` 数据层方案。
* **共享数据安全**：修改 mesh data 前必须检查 `obj.data.users > 1`，必要时 `obj.data = obj.data.copy()`。
* **面数统计**：必须遍历 `context.scene.objects` 读取 `obj.data.polygons`，禁止直接遍历 `bpy.data.meshes`（会读取幽灵数据）。
* **原点变换数学**：移动顶点后必须在世界层反向补偿 `location`，确保视觉位置不变。

## 9. 开发中沉淀的红线准则（实战经验）

### 9.1 集合隐藏霸权 (Collection Hide Hegemony)
* **问题**: 在聚焦或选择物体时，即使物体自身 `hide_get() == False`，其所属集合如果在视图层被隐藏（`layer_collection.hide_viewport == True`），物体实际上仍然不可见。
* **后果**: `bpy.ops.view3d.view_selected()` 聚焦一个"不可见"的物体时，3D 视图不会报错但也不会移动镜头，导致**静默聚焦失败**。
* **解决方案**: 在聚焦前调用 `obj.visible_get()` — 此 API 会递归检查物体所有父级集合在 `layer_collection` 中的可见性链，是唯一可靠的"物体能否被人看到"的判定手段。`obj.hide_get()` 仅检查物体自身标志位，无法防范集合级隐藏。
* **适用场景**: 任何需要将用户视线引导到特定物体的操作（聚焦、框选、孤立显示等），必须在操作前执行 `visible_get()` 校验。

### 9.2 `layer_collection.hide_viewport` vs `collection.hide_viewport` 的关键区分
* `collection.hide_viewport` = **显示器图标** — 在**所有**视图层中全局禁用该集合。不会出现在任何 View Layer 中。
* `layer_collection.hide_viewport` = **小眼睛图标** — 仅在**当前**视图层中隐藏该集合。这是用户日常使用最频繁的可见性开关。
* **同步规则**: 可见性同步必须使用 `layer_collection.hide_viewport`（小眼睛），因为它是用户实际操作的控件。使用 `collection.hide_viewport` 会导致"明明是可见的集合却被标记为渲染隐藏"的同步失效 Bug。
* **遍历方式**: 必须递归遍历 `context.view_layer.layer_collection.children`，因为 `layer_collection` 是树状结构（集合可以嵌套子集合），平级遍历 `children.get(name)` 只能命中根级。

### 9.3 禁止粗暴的 `except Exception` 吞噬错误
* **问题**: `try: ... except Exception: pass/continue` 会静默吞噬所有异常，导致 Bug 完全无法追溯。
* **规范**: 异常分支必须至少 `print()` 输出对象名和错误信息到控制台，高优先级的操作应通过 `self.report({'WARNING'}, ...)` 反馈给用户。
* **示例**: `except Exception as e: print(f"无法同步物体 {obj.name}: {e}")` 优于 `except Exception: pass`。

### 9.4 可见性 API 选用指南
| API | 含义 | 适用场景 |
|---|---|---|
| `obj.hide_get()` | 物体自身视口隐藏标志位 | 同步 `hide_render` |
| `obj.hide_viewport` | 物体在视口中是否被单独隐藏 (Blender 4.0+) | 聚焦前的快速校验 |
| `obj.visible_get()` | 递归检查物体及所有父级集合的可见性链 | **聚焦前终极拦截** |
| `lc.hide_viewport` | layer_collection 在当前视图层的眼睛状态 | 集合同步 |
| `col.hide_viewport` | collection 全局禁用状态（显示器） | **不应在视图层同步中使用** |

### 9.5 聚焦功能的 temp_override 现代语法
* **Blender 4.0+** 中 `bpy.ops` 的 context override 必须使用 `with bpy.context.temp_override(**override):` 上下文管理器。
* 旧式的 `bpy.ops.view3d.view_selected(override)` 或直接在 operator 调用中传参的方式已废弃且不可靠。
* 标准做法: `override = context.copy()` → 注入 `window/screen/area/region` → `with bpy.context.temp_override(**override): bpy.ops.view3d.view_selected()`。
