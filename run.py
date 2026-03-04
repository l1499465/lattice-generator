"""
单个配置运行脚本
用法: python run.py configs/config1.json
"""
import sys
import argparse
import numpy as np
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.config import load_config
from src.gyroid import GyroidGenerator
from src.dodecahedron import DodecahedronGenerator
from src.gradient import GradientController
from src.mesh_ops import MeshOperations
from src.quality_check import QualityChecker
from src.exporter import MeshExporter
from src.report import ReportGenerator


def main(config_path: str):
    """主函数"""
    print("=" * 80)
    print("网状孔结构参数化建模系统 v1.0")
    print("=" * 80)
    print()

    # 1. 加载配置
    print("[1/8] 加载配置文件...")
    try:
        config = load_config(config_path)
        print(f"[OK] 配置加载成功: {config_path}")
    except Exception as e:
        print(f"[错误] 配置加载失败: {e}")
        return

    # 显示配置信息
    print(f"\n结构类型: {config.structure_type}")
    print(f"单元尺寸: {config.unit_cell_mm} mm")
    print(f"壁厚: {config.wall_thickness_mm} mm")
    print(f"孔隙率: {config.porosity * 100:.1f}%")
    print(f"孔径估算: {config.estimate_pore_size_um():.0f} μm")

    # 显示警告
    warnings = config.get_warnings()
    if warnings:
        print("\n[警告]  配置警告:")
        for warning in warnings:
            print(f"  {warning}")

    # 2. 确定基体几何
    print(f"\n[准备] 准备基体几何...")
    if config.base_geometry == 'cube':
        bbox_min = np.array([0, 0, 0], dtype=float)
        bbox_max = np.array(config.cube_size_mm, dtype=float)
        base_mesh = MeshOperations.create_bounding_box_mesh(bbox_min, bbox_max)
        print(f"[OK] 创建方块试样: {config.cube_size_mm} mm")
    else:
        try:
            base_mesh = MeshOperations.load_external_geometry(config.imported_geometry_path)
            bbox_min = base_mesh.bounds[0]
            bbox_max = base_mesh.bounds[1]
            print(f"[OK] 加载外部几何: {config.imported_geometry_path}")
        except Exception as e:
            print(f"[错误] 加载外部几何失败: {e}")
            return

    bbox_volume = np.prod(bbox_max - bbox_min)

    # 3. 生成网状结构
    print(f"\n[生成]  生成 {config.structure_type.upper()} 网状结构...")

    if config.structure_type == 'gyroid':
        generator = GyroidGenerator(
            unit_cell_mm=config.unit_cell_mm,
            wall_thickness_mm=config.wall_thickness_mm,
            porosity=config.porosity
        )
    elif config.structure_type == 'dodecahedron':
        generator = DodecahedronGenerator(
            unit_cell_mm=config.unit_cell_mm,
            wall_thickness_mm=config.wall_thickness_mm,
            porosity=config.porosity
        )
    else:
        print(f"[错误] 不支持的结构类型: {config.structure_type}")
        return

    # 处理梯度（如果启用）
    porosity_field = None
    if config.gradient.enabled:
        print(f"  启用梯度: {config.gradient.direction} 方向, {config.gradient.gradient_type} 类型")
        gradient_ctrl = GradientController(
            direction=config.gradient.direction,
            gradient_type=config.gradient.gradient_type,
            segments=config.gradient.segments
        )
        if config.structure_type == 'gyroid':
            porosity_field = gradient_ctrl.create_porosity_field(
                bbox_min, bbox_max, config.mesh_resolution
            )
            print(f"  梯度范围: {config.gradient.segments[0][1]*100:.1f}% - {config.gradient.segments[-1][1]*100:.1f}%")

    try:
        lattice_mesh = generator.generate_mesh(
            bbox_min=bbox_min,
            bbox_max=bbox_max,
            resolution=config.mesh_resolution,
            porosity_field=porosity_field
        )
        print(f"[OK] 网格生成成功")
        print(f"  顶点数: {len(lattice_mesh.vertices)}")
        print(f"  三角面数: {len(lattice_mesh.faces)}")
    except Exception as e:
        print(f"[错误] 网格生成失败: {e}")
        import traceback
        traceback.print_exc()
        return

    # 4. 裁剪到基体
    print(f"\n[裁剪]  裁剪到基体几何...")
    try:
        if config.base_geometry != 'cube' or True:  # 总是执行裁剪
            clipped_mesh = MeshOperations.clip_to_base_geometry(
                lattice_mesh, base_mesh, use_pyvista=True
            )
            print(f"[OK] 裁剪完成")
        else:
            clipped_mesh = lattice_mesh
    except Exception as e:
        print(f"[警告]  裁剪失败，使用原始网格: {e}")
        clipped_mesh = lattice_mesh

    # 5. 修复网格
    print(f"\n[准备] 修复网格...")
    final_mesh = MeshOperations.repair_mesh(clipped_mesh)
    print(f"[OK] 修复完成")

    # 计算实际孔隙率
    actual_porosity = generator.get_actual_porosity(final_mesh, bbox_volume)
    print(f"  实际孔隙率: {actual_porosity * 100:.1f}% (目标: {config.porosity * 100:.1f}%)")

    # 6. 质量检查
    print(f"\n[检查] 执行打印工艺检查...")
    checker = QualityChecker(final_mesh, build_direction=config.build_direction)
    quality_results = checker.run_all_checks(
        min_thickness=config.wall_thickness_mm,
        critical_angle=45.0
    )

    summary = quality_results["summary"]
    if summary["all_checks_passed"]:
        print(f"[OK] 所有检查通过")
    else:
        print(f"[警告]  发现 {summary['num_warnings']} 个警告:")
        for warning in summary["warnings"]:
            print(f"  {warning}")

    # 7. 导出文件
    print(f"\n[导出] 导出文件...")
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    base_name = config.get_output_filename("").rstrip(".")

    export_results = MeshExporter.export_all(
        mesh=final_mesh,
        output_dir=str(output_dir),
        base_name=base_name,
        export_stl=config.export_stl,
        export_step=config.export_step
    )

    # 8. 生成报告
    print(f"\n[报告] 生成报告...")
    report = ReportGenerator()

    # 添加配置信息
    report.add_config({
        "structure_type": config.structure_type,
        "unit_cell_mm": config.unit_cell_mm,
        "wall_thickness_mm": config.wall_thickness_mm,
        "porosity": config.porosity,
        "pore_size_um": config.estimate_pore_size_um(),
        "build_direction": config.build_direction,
        "gradient": {
            "enabled": config.gradient.enabled,
            "direction": config.gradient.direction,
            "gradient_type": config.gradient.gradient_type,
            "segments": [(float(p), float(r)) for p, r in config.gradient.segments]
        } if config.gradient.enabled else None,
        "mesh_resolution": config.mesh_resolution
    })

    # 添加网格信息
    report.add_mesh_info({
        "num_vertices": len(final_mesh.vertices),
        "num_faces": len(final_mesh.faces),
        "bounds": final_mesh.bounds.tolist(),
        "volume": float(final_mesh.volume) if final_mesh.is_watertight else None,
        "actual_porosity": float(actual_porosity)
    })

    # 添加质量检查结果
    report.add_quality_checks(quality_results)

    # 添加导出信息
    report.add_export_info(export_results)

    # 生成报告文件
    report.generate_all(str(output_dir), base_name)

    print(f"\n" + "=" * 80)
    print("[OK] 全部完成！")
    print("=" * 80)
    print(f"输出目录: {output_dir.absolute()}")
    print(f"文件名前缀: {base_name}")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='网状孔结构生成器')
    parser.add_argument('config', type=str, help='配置文件路径 (JSON/YAML)')

    args = parser.parse_args()
    main(args.config)
