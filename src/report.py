"""
报告生成模块
生成 JSON/TXT 格式的检查报告
"""
import json
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class ReportGenerator:
    """报告生成器"""

    def __init__(self):
        self.report_data = {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0"
        }

    @staticmethod
    def _convert_to_json_serializable(obj):
        """转换numpy类型为JSON可序列化类型"""
        if isinstance(obj, np.bool_):
            return bool(obj)
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, dict):
            return {k: ReportGenerator._convert_to_json_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [ReportGenerator._convert_to_json_serializable(item) for item in obj]
        return obj

    def add_config(self, config_data: Dict):
        """添加配置信息"""
        self.report_data["configuration"] = config_data

    def add_mesh_info(self, mesh_info: Dict):
        """添加网格信息"""
        self.report_data["mesh_info"] = mesh_info

    def add_quality_checks(self, quality_results: Dict):
        """添加质量检查结果"""
        self.report_data["quality_checks"] = quality_results

    def add_export_info(self, export_results: Dict):
        """添加导出信息"""
        self.report_data["export_info"] = export_results

    def generate_json(self, output_path: str):
        """生成 JSON 报告"""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # 转换数据为JSON可序列化格式
        serializable_data = self._convert_to_json_serializable(self.report_data)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(serializable_data, f, indent=2, ensure_ascii=False)

        print(f"[报告] JSON 报告已生成: {output_path}")

    def generate_text(self, output_path: str):
        """生成文本报告"""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        lines = []
        lines.append("=" * 80)
        lines.append("网状孔结构生成报告")
        lines.append("=" * 80)
        lines.append(f"生成时间: {self.report_data['generated_at']}")
        lines.append("")

        # 配置信息
        if "configuration" in self.report_data:
            lines.append("-" * 80)
            lines.append("【配置参数】")
            lines.append("-" * 80)
            cfg = self.report_data["configuration"]
            lines.append(f"结构类型: {cfg.get('structure_type', 'N/A')}")
            lines.append(f"单元尺寸: {cfg.get('unit_cell_mm', 'N/A')} mm")
            lines.append(f"壁厚: {cfg.get('wall_thickness_mm', 'N/A')} mm")
            lines.append(f"目标孔隙率: {cfg.get('porosity', 'N/A') * 100:.1f}%")
            lines.append(f"构建方向: {cfg.get('build_direction', 'N/A')}")

            if cfg.get('gradient') and cfg['gradient'].get('enabled'):
                grad = cfg['gradient']
                lines.append(f"梯度方向: {grad.get('direction', 'N/A')}")
                lines.append(f"梯度类型: {grad.get('gradient_type', 'N/A')}")
                lines.append(f"梯度段数: {len(grad.get('segments', []))}")

            lines.append(f"孔径估算: {cfg.get('pore_size_um', 'N/A'):.0f} μm")
            lines.append("")

        # 网格信息
        if "mesh_info" in self.report_data:
            lines.append("-" * 80)
            lines.append("【网格统计】")
            lines.append("-" * 80)
            info = self.report_data["mesh_info"]
            lines.append(f"顶点数: {info.get('num_vertices', 'N/A')}")
            lines.append(f"三角面数: {info.get('num_faces', 'N/A')}")
            lines.append(f"边界框: {info.get('bounds', 'N/A')}")
            volume = info.get('volume')
            if volume is not None:
                lines.append(f"网格体积: {volume:.2f} mm³")
            else:
                lines.append(f"网格体积: N/A (非水密)")
            lines.append(f"实际孔隙率: {info.get('actual_porosity', 'N/A') * 100:.1f}%")
            lines.append("")

        # 质量检查
        if "quality_checks" in self.report_data:
            lines.append("-" * 80)
            lines.append("【打印工艺检查】")
            lines.append("-" * 80)

            qc = self.report_data["quality_checks"]

            # 壁厚
            if "wall_thickness" in qc:
                wt = qc["wall_thickness"]
                status = "[OK] 通过" if wt.get("passes") else "[错误] 不通过"
                lines.append(f"壁厚检查: {status}")
                lines.append(f"  要求最小壁厚: {wt.get('min_thickness_required_mm', 'N/A')} mm")
                lines.append(f"  估算最小特征: {wt.get('estimated_min_feature_mm', 'N/A'):.3f} mm")
                if wt.get("warning"):
                    lines.append(f"  {wt['warning']}")
                lines.append("")

            # 悬垂角
            if "overhang_angles" in qc:
                oa = qc["overhang_angles"]
                status = "[OK] 通过" if oa.get("passes") else "[警告]  警告"
                lines.append(f"悬垂角检查: {status}")
                lines.append(f"  临界角度: {oa.get('critical_angle_deg', 'N/A')}°")
                lines.append(f"  超临界面比例: {oa.get('critical_faces_ratio', 0) * 100:.1f}%")
                lines.append(f"  最大悬垂角: {oa.get('max_overhang_angle_deg', 'N/A'):.1f}°")
                if oa.get("warning"):
                    lines.append(f"  {oa['warning']}")
                lines.append("")

            # 连通性
            if "connectivity" in qc:
                conn = qc["connectivity"]
                status = "[OK] 通过" if conn.get("passes") else "[警告]  警告"
                lines.append(f"连通性检查: {status}")
                lines.append(f"  组件数量: {conn.get('num_components', 'N/A')}")
                lines.append(f"  最大组件占比: {conn.get('largest_component_ratio', 0) * 100:.1f}%")
                if conn.get("warning"):
                    lines.append(f"  {conn['warning']}")
                lines.append("")

            # 水密性
            if "watertightness" in qc:
                wt = qc["watertightness"]
                status = "[OK] 通过" if wt.get("passes") else "[警告]  警告"
                lines.append(f"水密性检查: {status}")
                lines.append(f"  是否水密: {wt.get('is_watertight', 'N/A')}")
                lines.append(f"  法向一致性: {wt.get('is_winding_consistent', 'N/A')}")
                lines.append(f"  边界边数量: {wt.get('num_boundary_edges', 'N/A')}")
                if wt.get("warning"):
                    lines.append(f"  {wt['warning']}")
                lines.append("")

            # 综合评估
            if "summary" in qc:
                summ = qc["summary"]
                lines.append("-" * 80)
                all_passed = summ.get("all_checks_passed", False)
                status_str = "[OK] 所有检查通过" if all_passed else f"[警告]  存在 {summ.get('num_warnings', 0)} 个警告"
                lines.append(f"综合评估: {status_str}")
                lines.append("")

        # 导出信息
        if "export_info" in self.report_data:
            lines.append("-" * 80)
            lines.append("【导出文件】")
            lines.append("-" * 80)
            exp = self.report_data["export_info"]
            for fmt, path in exp.items():
                if path:
                    lines.append(f"{fmt.upper()}: {path}")
            lines.append("")

        lines.append("=" * 80)
        lines.append("报告结束")
        lines.append("=" * 80)

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

        print(f"[报告] 文本报告已生成: {output_path}")

    def generate_all(self, output_dir: str, base_name: str):
        """生成所有格式报告"""
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)

        json_path = output_dir_path / f"{base_name}_report.json"
        txt_path = output_dir_path / f"{base_name}_report.txt"

        self.generate_json(str(json_path))
        self.generate_text(str(txt_path))

        return {
            "json": str(json_path),
            "txt": str(txt_path)
        }
