# 实用工具箱 (Utility Toolkit) V1.0

**Blender 场景工具集** 
*Scene toolkit addon for 3D artists, level designers, and 2D artists.*

---

## 安装指南 / Installation

1. 请在右侧 Releases 页面下载 `utility_toolkit.zip` （注意：请不要下载 Source code）。/ *Download `utility_toolkit.zip`*
2. Blender → `编辑 (Edit)` → `偏好设置 (Preferences)` → `扩展 (Extensions)`
3. 右上角下拉 → `从磁盘安装 (Install from Disk)` / *Top-right dropdown → `Install from Disk`*
4. 选择 zip 文件，安装后勾选启用 / *Select the zip, enable after install*
5. 3D 视图右侧边栏（按 `N`）→ `Toolkit` 标签 / *3D View sidebar (press `N`) → `Toolkit` tab*

> **要求 / Requires**: Blender 4.2.0+

---

## 功能概览 / Feature Overview

三大模块 —— 渲染优化，文件整理，实用工具。
*Three modules with card-based layout. Click and go.*
<img width="238" height="299" alt="image" src="https://github.com/user-attachments/assets/7f3420dd-12eb-4826-91f3-fe661b2762cd" />
<img width="236" height="297" alt="image" src="https://github.com/user-attachments/assets/91959acf-a972-42da-95cb-b4c585cf2577" />
<img width="235" height="232" alt="image" src="https://github.com/user-attachments/assets/afe8ba25-8a8c-413a-a7ad-8e8f0b7c5fd7" />

---

### 🎬 渲染优化 (Render Opt)

#### 1. 基础优化 (Basic Opt)

| 按钮 *Button* | 功能 *What it does* | 适用场景 *Use case* |
|---|---|---|
| **同步视图渲染状态** (Sync Visibility) | 视口可见性 → 渲染可见性，三级同步：物体 + 集合 + 修改器 / *Sync viewport visibility to render (objects, collections, modifiers)* | 出图前确保"所见即所得" / *Pre-render WYSIWYG check* |
| **合并重复材质** (Merge Duplicate Mtl) | 比对完整节点树（含连线拓扑），合并属性完全相同的材质 / *Compare full node trees (incl. link topology), merge identical materials* | 多次导入资产后清理材质库膨胀 / *Clean bloated material library after repeated imports* |
| **物体关联/实例去重** (Strict Instancing) | 查找几何+材质完全相同的网格，共享同一份数据 / *Find identical mesh+material combos, share one data block* | 大量重复模型优化内存 / *Optimize memory for repeated assets (trees, pillars, etc.)* |

#### 2. 面数审查器 (Polygon Inspector)

- **扫描场景 (Scan Scene)** — 一键生成场景网格面数排行榜 / *One-click polygon count leaderboard*
- 每行显示：复选框 + 实例图标 + 物体名 + 面数-千分位 / *Checkbox + instance icon + name + face count
- 图标含义 / *Icon legend*:  **PINNED** = 实例源头 *Source*  |  **LINKED** = 实例副本 *Instance*  |  **MESH_DATA** = 独立网格 *Unique*
- **聚焦 (Focus)** — 自动选中并放大聚焦到列表中选定的物体 / *Select & frame the chosen object*
- **选中 (Select Checked)** — 在 3D 视图中批量选中所有勾选项 / *Select all checked items in viewport*

---

### 📁 文件整理 (File Organization)

#### 1. 批量重命名 (Batch Rename)

- 查找 & 替换 / *Find & Replace*
- 三种作用域（可多选 / *multi-toggle*）：物体 *Objects* / 集合 *Collections* / 材质 *Materials*
- 范围：仅选中项 / 全场景 / *Scope: Selected Only / All*

#### 2. 资产筛选 (Asset Filter)

- 下拉选类型 / *Dropdown type selector* — 灯光 *Lights* / 相机 *Cameras* / 空物体 *Empties* / 曲线 *Curves*
- **选中 (Select)** — 一键批量选中该类型的所有可见物体 / *Select all visible objects of that type*

#### 3. 场景清理 (Scene Purge)

| 功能 *Feature* | 说明 *Description* |
|---|---|
| **智能清理** (Smart Purge) | 两种模式 / *Two modes*: ① 无用数据 + 孤立空物体 + 零面网格 / *Unused data + isolated empties + zero-poly meshes*; ② 视图+渲染均隐藏且无绑定的物体 / *Globally hidden & unbound objects*. 自动跳过 `ref`/`sys`/`geo` 前缀及带自定义属性的空物体 / *Auto-skips protected empties* |
| **绝对重叠清除** (Remove Duplicates) | 世界空间 8 点包围盒 + 材质 + 修改器栈全维度比对，安全删除完全重叠的物体。有子级的物体优先保留 / *World-space 8-point bbox + materials + modifier stack comparison. Parents survive.* |

---

### 🛠️ 实用工具 (Utility Tools)

#### 1. 数据操作 (Data Ops)

| 按钮 *Button* | 功能 *What it does* |
|---|---|
| **取消关联** (Make Single User) | 选中物体的网格数据单用户化 / *Make mesh data single-user for selected objects* |
| **安全应用修改器** (Apply Modifiers) | 通过 Depsgraph 评估图应用修改器，杜绝 `bpy.ops` 上下文报错 / *Apply via depsgraph evaluation — no context errors* |

#### 2. 原点控制 (Origin Control)

- 下拉模式 / *Dropdown mode*: 几何中心 *Center* / 底面中心 *Bottom* / 顶面中心 *Top*
- **应用 (Apply)** — 原点移动，物体世界位置不变 / *Origin shifts, object stays put*
- 底层实现：顶点位移 + `matrix_world` 世界补偿 / *Vertex shift + world-space compensation*

#### 3. 材质操作 (Material Ops)

- **清空材质槽 (Clear Materials)** — 一键移除选中物体的所有材质 / *Strip all material slots from selected objects*

---

## 最佳实践 / Best Practices

### 使用前 / Before You Start
- **强烈建议 / Strongly Recommended**：批量删除/清理前先 `Ctrl+S` 保存或另存副本 / *Save or duplicate your file before any batch-delete/purge operation*
- 大型场景（面数 > 10 万）先小范围测试，确认效果再全场景执行 / *Test on a small selection before running on large scenes (100K+ faces)*

### 推荐工作流 / Suggested Workflows

1. **导入后优化 / Post-Import**: 资产导入 → **物体关联/实例去重** (优化内存) → **合并重复材质** (清理材质库) → **同步视图渲染状态** (出图前检查)
2. **出图前清理 / Pre-Render Cleanup**: **扫描场景** (查看面数排行) → **智能清理** (模式一)
3. **批量重命名 / Batch Rename**: 先勾选"仅选中项"小范围验证 → 再扩展到全场景

### 注意事项 / Notes

- **合并重复材质** 比对完整节点树（含连线拓扑）— 只合并真正相同的材质 / *Compares full node tree including link topology — only merges truly identical materials*
- **物体关联/实例去重** 同时检查材质槽 — 材质不同的物体即使网格相同也不会合并 / *Also checks material slots — different materials = no merge*
- **安全应用修改器** 会替换网格数据，多用户共享关系自动处理 / *Replaces mesh data; multi-user sharing auto-handled*
- **绝对重叠清除** 比对世界空间包围盒 + 材质 + 修改器栈 — 不会误删有差异的物体 / *World-space bbox + materials + modifier stack comparison — no false positives*
- 所有删除操作可通过 `Ctrl+Z` 撤销 / *All destructive operations are undoable with Ctrl+Z*

---

## 技术特性 / Technical Notes

- 完全基于 Blender Data API，无 `bpy.ops` 循环性能瓶颈 / *Data API first — no bpy.ops loop bottlenecks*
- Blender 4.2+ 扩展系统原生兼容 / *Native Blender 4.2+ Extension system*
- 中英双语界面 / *Bilingual CN/EN UI*
- 卡片化 UI，层级清晰 / *Card-based layout with clear hierarchy*
- 所有操作底部状态栏反馈 / *Status bar feedback for every operation*
- 6 文件模块化架构 / *6-file modular architecture*: `properties.py` / `ops_render.py` / `ops_organize.py` / `ops_utility.py` / `ui.py` / `__init__.py`

---

## 反馈 / Feedback

Bug 或建议请提交 Issue，附复现步骤和 `.blend` 文件（可简化）。
*Please submit issues with reproduction steps and a (simplified) `.blend` file.*
