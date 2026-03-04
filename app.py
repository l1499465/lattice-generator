"""
网状孔结构参数化建模系统 - Streamlit 网页界面
运行方式: streamlit run app.py
"""

import streamlit as st
import json
import yaml
from pathlib import Path
import sys
import time
import subprocess
import io
import os
import datetime
import tempfile
import numpy as np

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent))

# 导入核心模块
try:
    from run import main as run_modeling
    from src.config import load_config
except ImportError as e:
    st.error(f"❌ 无法导入核心模块: {e}")
    st.stop()

# ===========================
# 页面配置
# ===========================
st.set_page_config(
    page_title="网状孔结构参数化建模系统",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义 CSS 样式
st.markdown("""
<style>
    /* 主标题样式 */
    .main-title {
        font-size: 2.5rem;
        font-weight: 700;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 1rem;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    }

    /* 卡片样式 */
    .card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        color: white;
        margin-bottom: 1rem;
    }

    .info-card {
        background: #f0f2f6;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #1f77b4;
        margin: 0.5rem 0;
    }

    .warning-card {
        background: #fff3cd;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #ff9800;
        margin: 0.5rem 0;
    }

    .error-card {
        background: #f8d7da;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #dc3545;
        margin: 0.5rem 0;
    }

    .success-card {
        background: #d4edda;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #28a745;
        margin: 0.5rem 0;
    }

    /* 参数摘要面板 */
    .param-summary {
        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        padding: 1rem;
        border-radius: 8px;
        color: white;
        font-size: 0.9rem;
    }

    /* 日志框样式 */
    .log-box {
        background: #1e1e1e;
        color: #d4d4d4;
        padding: 1rem;
        border-radius: 5px;
        font-family: 'Courier New', monospace;
        font-size: 0.85rem;
        max-height: 400px;
        overflow-y: auto;
    }

    /* 文件列表样式 */
    .file-item {
        background: white;
        padding: 0.8rem;
        border-radius: 5px;
        border: 1px solid #ddd;
        margin: 0.3rem 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    /* 步骤指示器 */
    .step-indicator {
        display: flex;
        justify-content: space-between;
        margin: 1rem 0;
    }

    .step {
        flex: 1;
        text-align: center;
        padding: 0.5rem;
        background: #e0e0e0;
        margin: 0 0.2rem;
        border-radius: 5px;
        font-size: 0.85rem;
    }

    .step.active {
        background: #4CAF50;
        color: white;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# ===========================
# 辅助函数
# ===========================

def estimate_pore_size(unit_cell_mm: float, porosity: float) -> float:
    """估算孔径(μm)"""
    return unit_cell_mm * np.sqrt(porosity) * 1000

def check_pore_size_warning(pore_size_um: float) -> str:
    """检查孔径是否在推荐范围"""
    if pore_size_um < 300:
        return f"⚠️ 孔径过小 ({pore_size_um:.0f}μm < 300μm)"
    elif pore_size_um > 800:
        return f"⚠️ 孔径过大 ({pore_size_um:.0f}μm > 800μm)"
    else:
        return f"✅ 孔径符合规范 ({pore_size_um:.0f}μm)"

def generate_config_dict(params: dict) -> dict:
    """根据用户输入生成配置字典"""
    config = {
        "structure_type": params["structure_type"],
        "unit_cell_mm": params["unit_cell_mm"],
        "wall_thickness_mm": params["wall_thickness_mm"],
        "porosity": params["porosity"],
        "base_geometry": params["base_geometry"],
        "build_direction": params["build_direction"],
        "mesh_resolution": params["mesh_resolution"],
        "export_stl": params["export_stl"],
        "export_step": params["export_step"],
        "output_name": "lattice",
        "version": "v1.0"
    }

    # 基体几何
    if params["base_geometry"] == "cube":
        config["cube_size_mm"] = params["cube_size"]
    else:
        config["imported_geometry_path"] = params.get("imported_path", "")

    # 梯度配置
    if params.get("gradient_enabled", False) and params["structure_type"] == "gyroid":
        segments = []
        for i in range(params["gradient_segments"]):
            pos = params.get(f"grad_pos_{i}", 0.0)
            por = params.get(f"grad_por_{i}", 0.5)
            segments.append([pos, por])

        config["gradient"] = {
            "enabled": True,
            "direction": params["gradient_direction"],
            "gradient_type": params["gradient_type"],
            "segments": segments
        }
    else:
        config["gradient"] = {
            "enabled": False,
            "direction": "z",
            "gradient_type": "linear",
            "segments": [[0.0, 0.5], [1.0, 0.5]]
        }

    return config

def save_config_to_temp(config_dict: dict) -> str:
    """保存配置到临时文件"""
    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8')
    json.dump(config_dict, temp_file, indent=2, ensure_ascii=False)
    temp_file.close()
    return temp_file.name

def scan_output_files():
    """扫描 outputs 目录下的文件"""
    output_dir = Path("outputs")
    if not output_dir.exists():
        return []

    files = []
    for file in output_dir.iterdir():
        if file.is_file():
            stat = file.stat()
            files.append({
                "name": file.name,
                "path": str(file),
                "size": stat.st_size,
                "modified": datetime.datetime.fromtimestamp(stat.st_mtime)
            })

    # 按修改时间倒序排列
    files.sort(key=lambda x: x["modified"], reverse=True)
    return files

def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"

def load_report_json(report_path: str) -> dict:
    """加载 JSON 报告"""
    try:
        with open(report_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e)}

def load_report_txt(report_path: str) -> str:
    """加载 TXT 报告"""
    try:
        with open(report_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"错误: {e}"

# ===========================
# 主应用
# ===========================

def main():
    # 主标题
    st.markdown('<h1 class="main-title">🔬 网状孔结构参数化建模系统</h1>', unsafe_allow_html=True)
    st.markdown('<div class="card"><center>💡 Gyroid TPMS / 菱形十二面体 | 梯度孔隙率 | STL/STEP 导出 | 打印工艺检查</center></div>', unsafe_allow_html=True)

    # 创建 Tab
    tab1, tab2, tab3 = st.tabs(["🏗️ 建模生成", "📊 检查报告", "📖 项目说明"])

    # =============================
    # Tab 1: 建模生成
    # =============================
    with tab1:
        # 左侧边栏：参数输入
        with st.sidebar:
            st.header("⚙️ 参数配置")

            # 结构类型
            st.subheader("1️⃣ 结构选择")
            structure_type = st.selectbox(
                "结构类型",
                options=["gyroid", "dodecahedron"],
                format_func=lambda x: "Gyroid (TPMS 三周期极小曲面)" if x == "gyroid" else "Dodecahedron (菱形十二面体)",
                help="Gyroid 支持梯度,Dodecahedron 不支持"
            )

            # 核心参数
            st.subheader("2️⃣ 核心参数")

            col1, col2 = st.columns(2)
            with col1:
                unit_cell_mm = st.number_input(
                    "单元尺寸 (mm)",
                    min_value=1.0,
                    max_value=5.0,
                    value=1.5,
                    step=0.1,
                    help="推荐 1.5-3.0 mm"
                )
            with col2:
                wall_thickness_mm = st.number_input(
                    "壁厚 (mm)",
                    min_value=0.2,
                    max_value=2.0,
                    value=0.4,
                    step=0.05,
                    help="最小 0.2mm, FDM 推荐 ≥0.6mm"
                )

            porosity = st.slider(
                "孔隙率",
                min_value=0.3,
                max_value=0.8,
                value=0.55,
                step=0.05,
                format="%.2f",
                help="松质骨 60-70%, 过渡区 50-60%, 致密骨 35-50%"
            )

            # 实时孔径估算
            pore_size_um = estimate_pore_size(unit_cell_mm, porosity)
            pore_warning = check_pore_size_warning(pore_size_um)

            if "✅" in pore_warning:
                st.success(pore_warning)
            else:
                st.warning(pore_warning)

            st.caption(f"📐 孔径估算: {pore_size_um:.0f} μm (推荐 300-800 μm)")

            # 基体几何
            st.subheader("3️⃣ 基体几何")
            base_geometry = st.radio(
                "基体类型",
                options=["cube", "imported"],
                format_func=lambda x: "方块试样" if x == "cube" else "导入外部模型 (STL/STEP)",
                help="方块或导入外部几何"
            )

            if base_geometry == "cube":
                st.caption("方块尺寸 (mm)")
                col1, col2, col3 = st.columns(3)
                with col1:
                    cube_x = st.number_input("X", min_value=1.0, max_value=50.0, value=10.0, step=1.0, key="cube_x")
                with col2:
                    cube_y = st.number_input("Y", min_value=1.0, max_value=50.0, value=10.0, step=1.0, key="cube_y")
                with col3:
                    cube_z = st.number_input("Z", min_value=1.0, max_value=50.0, value=10.0, step=1.0, key="cube_z")
                cube_size = [cube_x, cube_y, cube_z]
                imported_path = None
            else:
                uploaded_file = st.file_uploader(
                    "上传 STL/STEP 文件",
                    type=["stl", "step", "stp"],
                    help="上传外部基体几何文件"
                )

                if uploaded_file is not None:
                    # 保存到临时目录
                    temp_dir = Path("temp_uploads")
                    temp_dir.mkdir(exist_ok=True)
                    imported_path = temp_dir / uploaded_file.name
                    with open(imported_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    st.success(f"✅ 已上传: {uploaded_file.name}")
                    imported_path = str(imported_path)
                else:
                    imported_path = ""
                    st.warning("⚠️ 请上传基体文件")

                cube_size = [10.0, 10.0, 10.0]  # 占位

            # 梯度配置 (仅 Gyroid)
            st.subheader("4️⃣ 梯度配置")

            if structure_type == "gyroid":
                gradient_enabled = st.checkbox("启用梯度", value=False, help="仅 Gyroid 支持梯度")

                if gradient_enabled:
                    gradient_direction = st.selectbox(
                        "梯度方向",
                        options=["x", "y", "z"],
                        index=2,
                        help="推荐 Z 方向(构建方向)"
                    )

                    gradient_type = st.selectbox(
                        "梯度类型",
                        options=["linear", "exponential"],
                        format_func=lambda x: "线性" if x == "linear" else "指数",
                        help="推荐线性"
                    )

                    gradient_segments = st.slider(
                        "梯度段数",
                        min_value=2,
                        max_value=3,
                        value=2,
                        help="2-3 段梯度"
                    )

                    st.caption("梯度定义 (位置 0-1, 孔隙率 0.3-0.8):")
                    grad_params = {}
                    for i in range(gradient_segments):
                        col1, col2 = st.columns(2)
                        with col1:
                            pos = st.number_input(
                                f"段{i+1} 位置",
                                min_value=0.0,
                                max_value=1.0,
                                value=float(i) / (gradient_segments - 1),
                                step=0.1,
                                key=f"grad_pos_{i}"
                            )
                            grad_params[f"grad_pos_{i}"] = pos
                        with col2:
                            por = st.number_input(
                                f"段{i+1} 孔隙率",
                                min_value=0.3,
                                max_value=0.8,
                                value=0.65 - i * 0.1,
                                step=0.05,
                                key=f"grad_por_{i}"
                            )
                            grad_params[f"grad_por_{i}"] = por
                else:
                    gradient_direction = "z"
                    gradient_type = "linear"
                    gradient_segments = 2
                    grad_params = {}
            else:
                gradient_enabled = False
                gradient_direction = "z"
                gradient_type = "linear"
                gradient_segments = 2
                grad_params = {}
                st.info("ℹ️ 菱形十二面体不支持梯度")

            # 其他参数
            st.subheader("5️⃣ 其他参数")

            build_direction = st.selectbox(
                "构建方向",
                options=["x", "y", "z"],
                index=2,
                help="用于悬垂角检查"
            )

            mesh_resolution = st.slider(
                "网格分辨率",
                min_value=50,
                max_value=300,
                value=120,
                step=10,
                help="分辨率越高,模型越精细但耗时更长。推荐 100-150"
            )

            # 导出选项
            st.subheader("6️⃣ 导出选项")

            export_stl = st.checkbox("导出 STL", value=True, disabled=True, help="用于 3D 打印,必须导出")
            export_step = st.checkbox("导出 STEP", value=False, help="用于仿真分析,需要 pythonocc-core")

            if export_step:
                st.warning("⚠️ STEP 导出需要安装 pythonocc-core。如未安装,将导出 OBJ 作为替代。")

        # 主区域:参数摘要与生成
        st.header("📋 参数摘要")

        # 实时参数摘要面板
        summary_html = f"""
        <div class="param-summary">
            <h4>🔧 当前配置</h4>
            <ul>
                <li><b>结构类型:</b> {structure_type.upper()}</li>
                <li><b>单元尺寸:</b> {unit_cell_mm} mm</li>
                <li><b>壁厚:</b> {wall_thickness_mm} mm</li>
                <li><b>孔隙率:</b> {porosity * 100:.1f}%</li>
                <li><b>孔径估算:</b> {pore_size_um:.0f} μm {'✅' if 300 <= pore_size_um <= 800 else '⚠️'}</li>
                <li><b>基体:</b> {('方块 ' + str(cube_size) + ' mm') if base_geometry == 'cube' else '导入外部模型'}</li>
                <li><b>梯度:</b> {'启用 (' + gradient_direction + ' 方向, ' + gradient_type + ')' if gradient_enabled else '未启用'}</li>
                <li><b>网格分辨率:</b> {mesh_resolution}</li>
                <li><b>导出:</b> STL {'+ STEP' if export_step else ''}</li>
            </ul>
        </div>
        """
        st.markdown(summary_html, unsafe_allow_html=True)

        # 规范提示
        st.header("⚠️ 规范符合性提示")

        col1, col2, col3 = st.columns(3)
        with col1:
            if 300 <= pore_size_um <= 800:
                st.markdown('<div class="success-card">✅ <b>孔径符合规范</b><br>300-800 μm</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="warning-card">⚠️ <b>孔径超出范围</b><br>当前: {pore_size_um:.0f} μm<br>推荐调整参数</div>', unsafe_allow_html=True)

        with col2:
            if wall_thickness_mm >= 0.6:
                st.markdown('<div class="success-card">✅ <b>壁厚适合 FDM</b><br>≥ 0.6 mm</div>', unsafe_allow_html=True)
            elif wall_thickness_mm >= 0.4:
                st.markdown('<div class="info-card">ℹ️ <b>壁厚适合 SLA</b><br>0.4-0.6 mm</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="warning-card">⚠️ <b>壁厚较薄</b><br>{wall_thickness_mm} mm<br>可能影响强度</div>', unsafe_allow_html=True)

        with col3:
            if mesh_resolution >= 120:
                st.markdown('<div class="success-card">✅ <b>分辨率充足</b><br>≥ 120</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="warning-card">⚠️ <b>分辨率偏低</b><br>{mesh_resolution}<br>可能影响水密性</div>', unsafe_allow_html=True)

        st.info("""
        **📌 常见规范问题提示:**
        - **孔径超标**: 减小单元尺寸或降低孔隙率
        - **网格不水密**: 增加网格分辨率到 150+
        - **连通性问题**: 增加壁厚或调整孔隙率
        - **悬垂角过大**: 旋转构建方向或添加支撑
        - **最小壁厚不足**: 增加壁厚参数
        """)

        # 生成按钮
        st.header("🚀 开始生成")

        # 步骤指示器
        step_html = """
        <div class="step-indicator">
            <div class="step">1. 配置参数</div>
            <div class="step">2. 生成网格</div>
            <div class="step">3. 裁剪修复</div>
            <div class="step">4. 质量检查</div>
            <div class="step">5. 导出文件</div>
            <div class="step">6. 生成报告</div>
        </div>
        """
        st.markdown(step_html, unsafe_allow_html=True)

        if st.button("🎯 开始生成网状结构", type="primary", use_container_width=True):
            # 检查必要条件
            if base_geometry == "imported" and not imported_path:
                st.error("❌ 请先上传基体模型文件!")
                st.stop()

            # 收集参数
            params = {
                "structure_type": structure_type,
                "unit_cell_mm": unit_cell_mm,
                "wall_thickness_mm": wall_thickness_mm,
                "porosity": porosity,
                "base_geometry": base_geometry,
                "cube_size": cube_size,
                "imported_path": imported_path,
                "gradient_enabled": gradient_enabled,
                "gradient_direction": gradient_direction,
                "gradient_type": gradient_type,
                "gradient_segments": gradient_segments,
                "build_direction": build_direction,
                "mesh_resolution": mesh_resolution,
                "export_stl": export_stl,
                "export_step": export_step,
                **grad_params
            }

            # 生成配置文件
            config_dict = generate_config_dict(params)
            config_path = save_config_to_temp(config_dict)

            st.success(f"✅ 配置已生成: {config_path}")

            # 显示配置内容
            with st.expander("📄 查看完整配置 (JSON)"):
                st.json(config_dict)

            # 运行建模
            st.subheader("📡 生成日志")

            log_placeholder = st.empty()
            progress_bar = st.progress(0)
            status_text = st.empty()

            # 捕获标准输出
            log_buffer = io.StringIO()

            try:
                # 使用 spinner
                with st.spinner("🔄 正在生成网状结构,请稍候..."):
                    status_text.text("正在运行建模程序...")

                    # 保存原始 stdout
                    original_stdout = sys.stdout
                    original_stderr = sys.stderr

                    # 重定向到 StringIO
                    sys.stdout = log_buffer
                    sys.stderr = log_buffer

                    start_time = time.time()

                    try:
                        # 调用核心建模函数
                        run_modeling(config_path)

                        elapsed = time.time() - start_time

                        # 恢复 stdout
                        sys.stdout = original_stdout
                        sys.stderr = original_stderr

                        # 获取日志
                        log_content = log_buffer.getvalue()

                        # 显示日志
                        log_html = f'<div class="log-box">{log_content.replace(chr(10), "<br>")}</div>'
                        log_placeholder.markdown(log_html, unsafe_allow_html=True)

                        progress_bar.progress(100)
                        status_text.text(f"✅ 生成完成! 用时: {elapsed:.1f} 秒")

                        st.success(f"🎉 建模完成! 用时 {elapsed:.1f} 秒")
                        st.balloons()

                    except Exception as e:
                        # 恢复 stdout
                        sys.stdout = original_stdout
                        sys.stderr = original_stderr

                        log_content = log_buffer.getvalue()
                        log_html = f'<div class="log-box">{log_content.replace(chr(10), "<br>")}</div>'
                        log_placeholder.markdown(log_html, unsafe_allow_html=True)

                        st.error(f"❌ 生成失败: {e}")
                        import traceback
                        st.code(traceback.format_exc())
                        st.stop()

            except Exception as e:
                st.error(f"❌ 运行出错: {e}")
                import traceback
                st.code(traceback.format_exc())
                st.stop()

            finally:
                # 清理临时文件
                try:
                    Path(config_path).unlink()
                except:
                    pass

        # 输出文件列表
        st.header("📂 输出文件列表")

        output_files = scan_output_files()

        if not output_files:
            st.info("ℹ️ 还没有输出文件。点击上方按钮开始生成。")
        else:
            st.caption(f"共找到 {len(output_files)} 个文件 (按修改时间倒序):")

            for i, file in enumerate(output_files[:20]):  # 只显示最新 20 个
                col1, col2, col3, col4 = st.columns([3, 2, 2, 1])

                with col1:
                    # 根据文件类型显示图标
                    if file["name"].endswith(".stl"):
                        icon = "🗿"
                    elif file["name"].endswith(".step") or file["name"].endswith(".stp"):
                        icon = "📐"
                    elif file["name"].endswith(".json"):
                        icon = "📋"
                    elif file["name"].endswith(".txt"):
                        icon = "📄"
                    elif file["name"].endswith(".obj"):
                        icon = "🎨"
                    else:
                        icon = "📦"

                    st.write(f"{icon} {file['name']}")

                with col2:
                    st.caption(f"🗂️ {format_file_size(file['size'])}")

                with col3:
                    st.caption(f"🕒 {file['modified'].strftime('%Y-%m-%d %H:%M')}")

                with col4:
                    # 下载按钮
                    with open(file["path"], "rb") as f:
                        st.download_button(
                            label="⬇️",
                            data=f,
                            file_name=file["name"],
                            mime="application/octet-stream",
                            key=f"download_{i}"
                        )

    # =============================
    # Tab 2: 检查报告
    # =============================
    with tab2:
        st.header("📊 打印工艺检查报告")

        # 查找最新的报告文件
        output_files = scan_output_files()
        report_files = [f for f in output_files if f["name"].endswith("_report.json")]

        if not report_files:
            st.info("ℹ️ 还没有生成报告。请先在【建模生成】Tab 中运行建模。")
        else:
            # 选择报告
            report_names = [f["name"] for f in report_files]
            selected_report = st.selectbox(
                "选择报告文件",
                options=report_names,
                index=0,
                help="选择要查看的报告文件"
            )

            # 加载报告
            report_path = next(f["path"] for f in report_files if f["name"] == selected_report)
            report_data = load_report_json(report_path)

            if "error" in report_data:
                st.error(f"❌ 加载报告失败: {report_data['error']}")
            else:
                # 显示报告内容
                st.success(f"✅ 已加载报告: {selected_report}")

                # 1. 配置信息
                st.subheader("⚙️ 配置参数")

                if "configuration" in report_data:
                    cfg = report_data["configuration"]

                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("结构类型", cfg.get("structure_type", "N/A").upper())
                    with col2:
                        st.metric("单元尺寸", f"{cfg.get('unit_cell_mm', 0):.2f} mm")
                    with col3:
                        st.metric("壁厚", f"{cfg.get('wall_thickness_mm', 0):.2f} mm")
                    with col4:
                        st.metric("孔隙率", f"{cfg.get('porosity', 0) * 100:.1f}%")

                    col5, col6, col7, col8 = st.columns(4)
                    with col5:
                        pore_size = cfg.get("pore_size_um", 0)
                        st.metric("孔径估算", f"{pore_size:.0f} μm")
                        if pore_size < 300 or pore_size > 800:
                            st.caption("⚠️ 超出 300-800μm")
                    with col6:
                        st.metric("网格分辨率", cfg.get("mesh_resolution", 0))
                    with col7:
                        st.metric("构建方向", cfg.get("build_direction", "N/A").upper())
                    with col8:
                        grad = cfg.get("gradient", {})
                        if grad and grad.get("enabled"):
                            st.metric("梯度", f"{grad.get('direction', 'N/A').upper()} 方向")
                        else:
                            st.metric("梯度", "未启用")

                # 2. 网格信息
                st.subheader("🗿 网格信息")

                if "mesh_info" in report_data:
                    mesh = report_data["mesh_info"]

                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("顶点数", f"{mesh.get('num_vertices', 0):,}")
                    with col2:
                        st.metric("三角面数", f"{mesh.get('num_faces', 0):,}")
                    with col3:
                        actual_por = mesh.get("actual_porosity")
                        if actual_por is not None:
                            st.metric("实际孔隙率", f"{actual_por * 100:.1f}%")
                        else:
                            st.metric("实际孔隙率", "N/A")

                # 3. 质量检查结果
                st.subheader("✅ 质量检查结果")

                if "quality_checks" in report_data:
                    quality = report_data["quality_checks"]
                    summary = quality.get("summary", {})

                    # 总体状态
                    if summary.get("all_checks_passed"):
                        st.success("🎉 所有检查通过!")
                    else:
                        st.warning(f"⚠️ 发现 {summary.get('num_warnings', 0)} 个警告")

                        # 显示警告列表
                        warnings = summary.get("warnings", [])
                        if warnings:
                            for warning in warnings:
                                st.markdown(f'<div class="warning-card">{warning}</div>', unsafe_allow_html=True)

                    # 详细检查项
                    st.markdown("---")
                    st.caption("**详细检查项:**")

                    # 壁厚检查
                    if "wall_thickness" in quality:
                        wt = quality["wall_thickness"]
                        with st.expander("🔍 壁厚检查", expanded=False):
                            if wt.get("passed"):
                                st.success("✅ 壁厚检查通过")
                            else:
                                st.error("❌ 壁厚检查失败")

                            if "message" in wt:
                                st.info(wt["message"])

                    # 悬垂角检查
                    if "overhang" in quality:
                        oh = quality["overhang"]
                        with st.expander("📐 悬垂角检查", expanded=False):
                            if oh.get("passed"):
                                st.success("✅ 悬垂角检查通过")
                            else:
                                st.warning("⚠️ 悬垂角存在问题")

                            if "overhang_percentage" in oh:
                                pct = oh["overhang_percentage"]
                                st.metric("悬垂面积占比", f"{pct:.1f}%")
                                if pct > 10:
                                    st.caption("⚠️ 悬垂面积较大,可能需要支撑")

                            if "message" in oh:
                                st.info(oh["message"])

                    # 连通性检查
                    if "connectivity" in quality:
                        conn = quality["connectivity"]
                        with st.expander("🔗 连通性检查", expanded=False):
                            if conn.get("passed"):
                                st.success("✅ 连通性检查通过")
                            else:
                                st.error("❌ 网格存在多个独立组件")

                            if "num_components" in conn:
                                num_comp = conn["num_components"]
                                st.metric("独立组件数", num_comp)
                                if num_comp > 1:
                                    st.caption("⚠️ 存在孤立部分,可能影响打印")

                            if "message" in conn:
                                st.info(conn["message"])

                    # 水密性检查
                    if "watertightness" in quality:
                        wt = quality["watertightness"]
                        with st.expander("💧 水密性检查", expanded=False):
                            if wt.get("passed"):
                                st.success("✅ 网格水密")
                            else:
                                st.error("❌ 网格不水密")

                            if "boundary_edges" in wt:
                                edges = wt["boundary_edges"]
                                st.metric("边界边数", edges)
                                if edges > 0:
                                    st.caption("⚠️ 网格存在孔洞,可能影响切片")

                            if "message" in wt:
                                st.info(wt["message"])

                # 4. 导出信息
                st.subheader("📦 导出文件")

                if "export_info" in report_data:
                    export = report_data["export_info"]

                    exported_files = []

                    if "stl_path" in export:
                        exported_files.append(("STL", export["stl_path"], export.get("stl_size", "N/A")))

                    if "step_path" in export:
                        exported_files.append(("STEP", export["step_path"], export.get("step_size", "N/A")))

                    if "obj_path" in export:
                        exported_files.append(("OBJ", export["obj_path"], export.get("obj_size", "N/A")))

                    if exported_files:
                        for fmt, path, size in exported_files:
                            st.write(f"✅ **{fmt}**: `{Path(path).name}` ({size})")
                    else:
                        st.info("ℹ️ 无导出文件信息")

                # 5. 完整 JSON 数据
                with st.expander("📄 完整 JSON 报告数据"):
                    st.json(report_data)

                # 6. 文本报告
                st.subheader("📄 文本报告")

                txt_report_path = report_path.replace("_report.json", "_report.txt")
                if Path(txt_report_path).exists():
                    txt_content = load_report_txt(txt_report_path)
                    st.code(txt_content, language="text")
                else:
                    st.info("ℹ️ 未找到文本报告文件")

    # =============================
    # Tab 3: 项目说明
    # =============================
    with tab3:
        st.header("📖 项目说明")

        st.markdown("""
        ## 🔬 网状孔结构参数化建模系统

        ### 📌 项目概述

        本系统用于生成**骨植入物增材制造**所需的**网状孔结构 3D 模型**,支持 Gyroid (TPMS 三周期极小曲面) 和菱形十二面体结构。

        ---

        ### 🌟 核心功能

        #### 1️⃣ 网状孔结构类型

        - **Gyroid (Groid)**
          三周期极小曲面 (TPMS),具有优异的力学性能和生物相容性,适合**骨组织工程**。
          ✅ 支持梯度孔隙率
          ✅ 连通性好,有利于骨长入
          ✅ 力学性能接近自然骨

        - **菱形十二面体 (Dodecahedron)**
          几何规则结构,孔隙率可控,制造稳定。
          ✅ 几何简单,易于优化
          ✅ 力学性能可预测
          ❌ 不支持梯度 (v1.0)

        ---

        #### 2️⃣ 梯度孔隙率设计

        **什么是梯度孔隙率?**

        模拟自然骨的**不均匀结构**:
        - **松质骨区** (内层): 60-70% 孔隙率 → 轻量化,利于骨长入
        - **过渡区** (中层): 50-60% 孔隙率 → 平滑过渡
        - **致密骨区** (外层): 35-50% 孔隙率 → 高强度,承载力强

        **梯度方向:**
        - **Z 方向**(推荐): 沿构建方向(底部→顶部)
        - X/Y 方向: 径向梯度

        **梯度类型:**
        - **线性**: 均匀过渡(推荐)
        - **指数**: 快速变化

        ---

        #### 3️⃣ 骨曲线 (Bone Curve) 相关说明

        **骨曲线**是指模拟自然骨的**应力分布曲线**和**孔隙率梯度曲线**。

        本系统通过**梯度段定义**来实现骨曲线的近似:
        - 2 段梯度: 简单线性过渡
        - 3 段梯度: S 型曲线,更接近自然骨

        **应用场景:**
        - **股骨/胫骨植入物**: Z 方向梯度,底部高孔隙率→顶部低孔隙率
        - **颅骨修复**: 径向梯度,中心低孔隙率→边缘高孔隙率

        💡 **提示**: 更多骨曲线理论与应用详见项目文档 `网状孔ppt文案.docx`(请在输出文件列表中下载)。

        ---

        #### 4️⃣ 打印工艺检查

        系统自动执行以下检查:

        | 检查项 | 标准 | 说明 |
        |--------|------|------|
        | 🔍 **最小壁厚** | ≥ 0.2mm | FDM: ≥0.6mm, SLA: ≥0.4mm |
        | 📐 **悬垂角** | < 45° | 超过 45° 需要支撑 |
        | 🔗 **连通性** | 单一组件 | 避免孤立部分 |
        | 💧 **水密性** | 无孔洞 | 保证切片成功 |
        | 📏 **孔径** | 300-800μm | 推荐范围,利于骨长入 |

        ---

        ### ⚙️ 参数推荐

        #### 📌 推荐配置 1: 符合规范的通用配置

        ```json
        {
          "structure_type": "gyroid",
          "unit_cell_mm": 1.5,
          "wall_thickness_mm": 0.4,
          "porosity": 0.55,
          "mesh_resolution": 150
        }
        ```

        **孔径**: 1.5 × √0.55 × 1000 = **1112 μm** (稍高,可接受)

        #### 📌 推荐配置 2: 严格符合孔径规范

        ```json
        {
          "structure_type": "gyroid",
          "unit_cell_mm": 1.0,
          "wall_thickness_mm": 0.4,
          "porosity": 0.5,
          "mesh_resolution": 150
        }
        ```

        **孔径**: 1.0 × √0.5 × 1000 = **707 μm** ✅ (完美符合)

        #### 📌 推荐配置 3: 梯度 Gyroid (骨植入物)

        ```json
        {
          "structure_type": "gyroid",
          "unit_cell_mm": 1.2,
          "wall_thickness_mm": 0.4,
          "porosity": 0.6,
          "gradient": {
            "enabled": true,
            "direction": "z",
            "gradient_type": "linear",
            "segments": [
              [0.0, 0.65],
              [0.5, 0.55],
              [1.0, 0.45]
            ]
          },
          "mesh_resolution": 150
        }
        ```

        **梯度范围**: 65% → 55% → 45% (松质骨→过渡区→致密骨)

        ---

        ### 📦 输出文件说明

        #### 文件类型

        - **STL 文件** (`.stl`)
          用于 **3D 打印切片**,兼容 Cura / PrusaSlicer / Simplify3D
          格式: ASCII,体积较大但兼容性好

        - **STEP 文件** (`.step` / `.stp`)
          用于 **CAE 仿真分析**,兼容 ANSYS / Abaqus / SolidWorks
          需要安装 `pythonocc-core` (可选)

        - **OBJ 文件** (`.obj`)
          通用 3D 格式,可用 Blender / MeshLab 打开
          作为 STEP 的降级替代

        - **报告文件**
          `*_report.json`: 机器可读报告
          `*_report.txt`: 人类可读报告

        #### 文件命名规则

        ```
        {结构类型}_{单元尺寸}mm_{孔隙率}por_{梯度后缀}_{版本}.{扩展名}
        ```

        **示例:**
        - `gyroid_1.5mm_55por_v1.0.stl`
        - `gyroid_2.0mm_60por_zgrad_v1.0.step`
        - `dodecahedron_2.0mm_50por_v1.0_report.json`

        ---

        ### ❓ 常见问题

        #### Q1: 孔径超出 300-800μm 怎么办?

        **A:** 调整参数:
        - **孔径公式**: 孔径(μm) = 单元尺寸(mm) × √孔隙率 × 1000
        - **孔径过大**: 减小单元尺寸或降低孔隙率
        - **孔径过小**: 增加单元尺寸或提高孔隙率

        #### Q2: 网格不水密怎么办?

        **A:** 增加网格分辨率到 150-200,并确保壁厚 ≥ 0.4mm。

        #### Q3: STEP 导出失败?

        **A:** 未安装 `pythonocc-core`。解决方案:
        - 使用 Conda 安装: `conda install -c conda-forge pythonocc-core`
        - 或使用 STL/OBJ,在 FreeCAD 中手动转换为 STEP

        #### Q4: 生成速度慢?

        **A:** 优化方法:
        - 降低分辨率: 150 → 100
        - 减小基体尺寸
        - 关闭 STEP 导出

        **性能参考** (一般电脑):
        - 10×10×10mm, 分辨率 100: ~30-60 秒
        - 15×15×15mm, 分辨率 150: ~2-5 分钟

        ---

        ### 📚 技术文档

        - **README.md**: 完整技术文档
        - **操作说明.md**: 快速上手指南
        - **规范符合性检查报告.md**: 规范对照与问题分析
        - **网状孔ppt文案.docx**: Gyroid 网状孔与骨曲线详细说明 (请下载查看)

        ---

        ### 🎯 快速开始

        1. **配置参数**: 在左侧边栏调整参数
        2. **查看摘要**: 检查参数是否符合规范
        3. **点击生成**: 等待建模完成
        4. **下载文件**: 在输出列表中下载 STL/STEP
        5. **查看报告**: 在【检查报告】Tab 查看质量检查结果

        ---

        ### 📞 技术支持

        如遇问题,请提供:
        - 完整错误信息
        - 使用的配置参数
        - Python 版本与系统环境

        ---

        **🎉 开始使用吧!**
        """)

        # 提供文档下载链接提示
        st.info("""
        💡 **提示**:
        - 项目文档 `网状孔ppt文案.docx` 包含 Gyroid 网状孔与骨曲线的详细说明,请在项目目录中查看。
        - 完整代码与配置示例见项目根目录。
        """)

if __name__ == "__main__":
    main()
