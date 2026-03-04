# 网状孔结构参数化建模系统 v1.0

完整的增材制造网状结构生成程序，支持 Gyroid (TPMS) 和菱形十二面体结构，具备梯度控制、打印工艺检查和 STL/STEP 导出功能。

---

## 📋 目录

- [功能特性](#功能特性)
- [Windows 完整安装步骤](#windows-完整安装步骤)
- [快速开始](#快速开始)
- [配置参数说明](#配置参数说明)
- [输出文件说明](#输出文件说明)
- [常见问题](#常见问题)

---

## 🎯 功能特性

### ✅ 已实现功能

- **结构类型**
  - ✅ Gyroid TPMS（三周期极小曲面）
  - ✅ Dodecahedron（菱形十二面体）

- **参数化控制**
  - ✅ 单元尺寸 1-5 mm（推荐 1.5-3.0 mm）
  - ✅ 壁厚控制（最小 0.2 mm）
  - ✅ 孔隙率 30%-80%
  - ✅ 2-3 段梯度（线性/指数，优先 Z 方向）

- **基体几何**
  - ✅ 方块试样（v1.0）
  - ✅ 导入外部 STL/STEP（v1.1）

- **打印工艺检查**
  - ✅ 最小壁厚校验（≥0.2 mm）
  - ✅ 悬垂角统计（基于构建方向）
  - ✅ 连通性检查
  - ✅ 水密性检查

- **导出格式**
  - ✅ STL（用于打印）
  - ✅ STEP（用于仿真，需要 pythonocc-core）
  - ✅ 自动命名规范
  - ✅ JSON/TXT 报告

---

## 💻 Windows 完整安装步骤

### 方法一：使用 Conda（推荐）

#### 步骤 1：安装 Miniconda

1. 下载 Miniconda：https://docs.conda.io/en/latest/miniconda.html
2. 双击安装包，按提示安装（推荐勾选"Add to PATH"）
3. 打开"Anaconda Prompt"（开始菜单搜索）

#### 步骤 2：创建虚拟环境

```bash
# 创建 Python 3.10 环境
conda create -n lattice python=3.10 -y

# 激活环境
conda activate lattice
```

#### 步骤 3：安装依赖包

```bash
# 进入项目目录
cd C:\Users\Lenovo\Desktop\wzk\lattice_generator

# 安装核心依赖
pip install numpy scipy pydantic pyyaml scikit-image trimesh pyvista matplotlib

# 可选：安装 pythonocc-core（用于 STEP 导出，较大约 500MB）
conda install -c conda-forge pythonocc-core -y
```

**注意**：如果 `pythonocc-core` 安装失败，可以跳过，程序会自动降级到仅导出 STL。

---

### 方法二：使用 venv（不需要 Conda）

#### 步骤 1：确认 Python 版本

打开 PowerShell 或 CMD，检查 Python 版本：

```bash
python --version
```

如果版本 < 3.10，请从 https://www.python.org/downloads/ 下载安装 Python 3.10+。

#### 步骤 2：创建虚拟环境

```bash
# 进入项目目录
cd C:\Users\Lenovo\Desktop\wzk\lattice_generator

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
venv\Scripts\activate
```

#### 步骤 3：安装依赖

```bash
# 升级 pip
python -m pip install --upgrade pip

# 安装依赖
pip install -r requirements.txt
```

**注意**：`pythonocc-core` 通过 pip 安装较困难，建议使用 Conda 方法。

---

## 🚀 快速开始

### 1️⃣ 运行单个配置

```bash
# 确保环境已激活
conda activate lattice  # 或 venv\Scripts\activate

# 运行示例配置 1（高孔隙率 Gyroid）
python run.py configs/config1_gyroid_high.json

# 运行示例配置 2（梯度 Gyroid）
python run.py configs/config2_gyroid_gradient.json

# 运行示例配置 3（菱形十二面体）
python run.py configs/config3_dodecahedron.json
```

### 2️⃣ 批量运行所有配置

```bash
python run_batch.py
```

这将自动运行 `configs/` 目录下的所有 `.json` 和 `.yaml` 文件。

### 3️⃣ 查看输出

运行完成后，检查 `outputs/` 目录：

```
outputs/
├── gyroid_2.0mm_65por_v1.0.stl
├── gyroid_2.0mm_65por_v1.0.step
├── gyroid_2.0mm_65por_v1.0_report.json
├── gyroid_2.0mm_65por_v1.0_report.txt
└── ...
```

---

## ⚙️ 配置参数说明

### 基本参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `structure_type` | string | `"gyroid"` | 结构类型：`gyroid` 或 `dodecahedron` |
| `unit_cell_mm` | float | `2.0` | 单元尺寸（mm），推荐 1.5-3.0 |
| `wall_thickness_mm` | float | `0.4` | 壁厚（mm），最小 0.2 |
| `porosity` | float | `0.60` | 孔隙率，0.3-0.8 |
| `build_direction` | string | `"z"` | 构建方向：`x`, `y`, `z` |
| `mesh_resolution` | int | `100` | 网格分辨率，50-300 |

### 基体几何

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `base_geometry` | string | `"cube"` | 基体类型：`cube`（方块）或 `imported`（导入） |
| `cube_size_mm` | array | `[10, 10, 10]` | 方块尺寸 [X, Y, Z] mm |
| `imported_geometry_path` | string | `null` | 外部几何路径（STL/STEP） |

### 梯度配置

```json
"gradient": {
  "enabled": true,
  "direction": "z",
  "gradient_type": "linear",
  "segments": [
    [0.0, 0.65],  // [位置比例, 孔隙率]
    [0.5, 0.55],
    [1.0, 0.45]
  ]
}
```

- `enabled`: 是否启用梯度
- `direction`: 梯度方向（`x`, `y`, `z`）
- `gradient_type`: `linear`（线性）或 `exponential`（指数）
- `segments`: 2-3 个梯度点，位置 0.0-1.0，孔隙率 0.3-0.8

### 输出配置

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `output_name` | string | `"lattice"` | 输出文件名前缀 |
| `version` | string | `"v1.0"` | 版本号 |
| `export_stl` | bool | `true` | 导出 STL |
| `export_step` | bool | `true` | 导出 STEP |

---

## 📦 输出文件说明

### 文件命名规范

```
{结构类型}_{单元尺寸}mm_{孔隙率}por_{梯度后缀}_{版本}.{扩展名}
```

**示例**：
- `gyroid_2.0mm_65por_v1.0.stl`
- `gyroid_2.5mm_55por_zgrad_v1.0.step`
- `dodecahedron_2.0mm_55por_v1.0_report.json`

### 输出文件类型

1. **STL 文件**（`.stl`）
   - 用于 3D 打印切片
   - ASCII 格式，兼容性好

2. **STEP 文件**（`.step` / `.stp`）
   - 用于 CAE 仿真分析
   - 需要 `pythonocc-core` 安装
   - Faceted 格式

3. **JSON 报告**（`*_report.json`）
   - 机器可读的完整报告
   - 包含所有参数和检查结果

4. **文本报告**（`*_report.txt`）
   - 人类可读的格式化报告
   - 包含警告和建议

---

## 🔍 打印工艺检查项

### 1. 壁厚检查

- **要求**: 最小壁厚 ≥ 0.2 mm
- **建议**:
  - FDM 打印：≥ 0.6 mm
  - SLA/金属：≥ 0.4 mm

### 2. 悬垂角检查

- **临界角**: 45°（默认）
- **建议**: 超过临界角的面积 < 10% 避免大量支撑

### 3. 连通性检查

- **要求**: 网格应为单一连通组件
- **警告**: 多组件可能导致孤立部分

### 4. 水密性检查

- **要求**: 网格闭合，法向一致
- **影响**: 不水密可能导致切片失败

---

## ❓ 常见问题

### Q1: 安装 `pythonocc-core` 失败怎么办？

**A**: 这是正常的，该包安装较复杂。解决方案：

1. **推荐**: 使用 Conda 安装：
   ```bash
   conda install -c conda-forge pythonocc-core
   ```

2. **替代方案**: 跳过 STEP 导出，仅使用 STL
   - 程序会自动检测并导出 OBJ 作为替代
   - STL 文件可在 FreeCAD/MeshLab 中手动转换为 STEP

### Q2: 运行时提示 "ModuleNotFoundError"？

**A**: 环境未激活或依赖未安装：

```bash
# 检查环境是否激活（应显示环境名）
conda activate lattice

# 重新安装依赖
pip install -r requirements.txt
```

### Q3: 生成的网格不水密？

**A**: 可能原因：

1. **分辨率过低**: 增加 `mesh_resolution` 到 150-200
2. **布尔运算失败**: 检查控制台警告，可能需要调整参数
3. **结构过细**: 增加 `wall_thickness_mm` 或降低 `porosity`

### Q4: 孔径不在 300-800 μm 范围？

**A**: 调整参数：

- **孔径过小**: 增加 `unit_cell_mm` 或 `porosity`
- **孔径过大**: 减少 `unit_cell_mm` 或 `porosity`

估算公式：**孔径(μm) ≈ 单元尺寸(mm) × √孔隙率 × 1000**

### Q5: 梯度不生效？

**A**: 检查：

1. `gradient.enabled` 是否为 `true`
2. `structure_type` 是否为 `gyroid`（v1.0 仅 Gyroid 支持梯度）
3. `mesh_resolution` 是否足够高（建议 ≥ 120）

### Q6: VTK/PyVista 布尔运算失败？

**A**: 这可能发生在复杂几何上：

1. 程序会自动回退到 Trimesh 方法
2. 如果仍失败，会返回未裁剪的网格并警告
3. 解决方法：
   - 简化基体几何
   - 增加 `mesh_resolution`
   - 检查基体网格是否水密

### Q7: 生成速度很慢？

**A**: 优化方法：

1. **降低分辨率**: `mesh_resolution` 从 150 降到 80-100
2. **减小基体**: 缩小 `cube_size_mm`
3. **关闭 STEP 导出**: `export_step: false`

**性能参考**（i5 处理器）：
- 10×10×10 mm, resolution=100: ~30-60 秒
- 15×15×15 mm, resolution=150: ~2-5 分钟

---

## 📚 技术架构

```
lattice_generator/
├── configs/          # 配置文件目录
│   ├── config1_gyroid_high.json
│   ├── config2_gyroid_gradient.json
│   └── config3_dodecahedron.json
│
├── src/              # 源代码
│   ├── config.py           # 配置模型与校验
│   ├── gyroid.py           # Gyroid TPMS 生成器
│   ├── dodecahedron.py     # 菱形十二面体生成器
│   ├── gradient.py         # 梯度控制
│   ├── mesh_ops.py         # 网格操作（布尔/裁剪）
│   ├── quality_check.py    # 打印工艺检查
│   ├── exporter.py         # STL/STEP 导出
│   └── report.py           # 报告生成
│
├── outputs/          # 输出目录（自动创建）
│
├── requirements.txt  # 依赖列表
├── run.py            # 单个运行脚本
├── run_batch.py      # 批量运行脚本
└── README.md         # 本文档
```

---

## 🛠️ 验证步骤

### 1. 安装验证

```bash
python -c "import numpy, trimesh, pyvista; print('✅ 核心库安装成功')"
```

### 2. 运行验证

```bash
python run.py configs/config1_gyroid_high.json
```

成功标志：
- ✅ 控制台无红色错误
- ✅ `outputs/` 目录生成了 STL 和报告文件
- ✅ 报告中"综合评估"显示通过或警告

### 3. 文件验证

- **STL 验证**: 使用 MeshLab/Cura 打开 STL 文件
- **STEP 验证**: 使用 FreeCAD/SolidWorks 导入 STEP 文件

---

## 📞 支持与反馈

如遇问题，请提供：

1. 完整错误信息（截图或复制文本）
2. 使用的配置文件内容
3. 系统环境（Python 版本、操作系统）

---

## 📄 许可证

本项目仅用于学术研究和内部开发，未经许可不得商业使用。

---

## 🎉 快速测试命令

```bash
# Windows CMD/PowerShell
cd C:\Users\Lenovo\Desktop\wzk\lattice_generator
conda activate lattice
python run.py configs/config1_gyroid_high.json
```

**预期输出**: 在 `outputs/` 目录下看到 `.stl` 文件和 `_report.txt` 文件。

🎯 **开始使用吧！**
