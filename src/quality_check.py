"""
打印工艺可制造性检查模块
包括壁厚、悬垂角、连通性检查
"""
import numpy as np
import trimesh
from typing import Dict, List


class QualityChecker:
    """打印工艺质量检查器"""

    def __init__(self, mesh: trimesh.Trimesh, build_direction: str = 'z'):
        """
        Args:
            mesh: 待检查的网格
            build_direction: 打印构建方向 ('x', 'y', 'z')
        """
        self.mesh = mesh
        self.build_direction = build_direction

        # 构建方向向量
        direction_map = {
            'x': np.array([1, 0, 0]),
            'y': np.array([0, 1, 0]),
            'z': np.array([0, 0, 1])
        }
        self.build_vector = direction_map[build_direction]

    def check_wall_thickness(self, min_thickness: float = 0.2) -> Dict:
        """
        检查最小壁厚
        注意：这是简化检查，真正的壁厚分析需要体素化或骨架分析

        Args:
            min_thickness: 最小允许壁厚 (mm)

        Returns:
            检查结果字典
        """
        # 简化方法：检查边长度作为局部厚度的近似
        edges = self.mesh.edges_unique
        edge_lengths = self.mesh.edges_unique_length

        min_edge_length = edge_lengths.min() if len(edge_lengths) > 0 else 0.0
        avg_edge_length = edge_lengths.mean() if len(edge_lengths) > 0 else 0.0

        # 估算最小特征尺寸（保守估计）
        estimated_min_feature = min_edge_length * 2  # 边长的2倍作为特征尺寸估算

        passes = estimated_min_feature >= min_thickness

        return {
            "min_thickness_required_mm": min_thickness,
            "estimated_min_feature_mm": float(estimated_min_feature),
            "min_edge_length_mm": float(min_edge_length),
            "avg_edge_length_mm": float(avg_edge_length),
            "passes": passes,
            "warning": None if passes else f"[警告]  估算最小特征 {estimated_min_feature:.3f}mm < 要求 {min_thickness}mm"
        }

    def check_overhang_angles(self, critical_angle_deg: float = 45.0) -> Dict:
        """
        检查悬垂角
        分析三角面法向与构建方向的夹角

        Args:
            critical_angle_deg: 临界悬垂角（度），通常 45°

        Returns:
            检查结果字典
        """
        # 计算每个面的法向与构建方向的夹角
        face_normals = self.mesh.face_normals

        # 处理空网格
        if len(face_normals) == 0:
            return {
                "critical_angle_deg": critical_angle_deg,
                "num_critical_faces": 0,
                "critical_faces_ratio": 0.0,
                "max_overhang_angle_deg": 0.0,
                "angle_distribution": {},
                "passes": True,
                "warning": None
            }

        # 点积计算 cos(θ)
        cos_angles = np.dot(face_normals, self.build_vector)

        # 转换为角度（相对于水平面）
        # 构建方向向上，法向向上为 0°，向下为 180°
        # 悬垂角 = 90° - 法向与构建方向夹角
        angles_from_vertical_deg = np.degrees(np.arccos(np.clip(cos_angles, -1.0, 1.0)))
        overhang_angles_deg = 90.0 - angles_from_vertical_deg

        # 统计超过临界角的面
        critical_mask = overhang_angles_deg > critical_angle_deg
        num_critical_faces = np.sum(critical_mask)
        critical_ratio = num_critical_faces / len(face_normals) if len(face_normals) > 0 else 0.0

        # 统计角度分布
        angle_bins = [0, 30, 45, 60, 90]
        angle_distribution = {}
        for i in range(len(angle_bins) - 1):
            mask = (overhang_angles_deg >= angle_bins[i]) & (overhang_angles_deg < angle_bins[i+1])
            angle_distribution[f"{angle_bins[i]}-{angle_bins[i+1]}°"] = float(np.sum(mask) / len(face_normals))

        passes = critical_ratio < 0.1  # 少于 10% 的面需要支撑

        return {
            "critical_angle_deg": critical_angle_deg,
            "num_critical_faces": int(num_critical_faces),
            "critical_faces_ratio": float(critical_ratio),
            "max_overhang_angle_deg": float(overhang_angles_deg.max()),
            "angle_distribution": angle_distribution,
            "passes": passes,
            "warning": None if passes else f"[警告]  {critical_ratio*100:.1f}% 的面悬垂角 > {critical_angle_deg}°，可能需要支撑"
        }

    def check_connectivity(self) -> Dict:
        """
        检查网格连通性

        Returns:
            检查结果字典
        """
        components = self.mesh.split(only_watertight=False)
        num_components = len(components)
        is_connected = (num_components == 1)

        if num_components > 0:
            # 计算组件体积/顶点数
            component_sizes = []
            for comp in components:
                if comp.is_watertight:
                    size = abs(comp.volume)
                else:
                    size = len(comp.vertices)
                component_sizes.append(size)

            total_size = sum(component_sizes)
            largest_ratio = max(component_sizes) / total_size if total_size > 0 else 0

            component_info = [
                {"index": i, "vertices": len(comp.vertices), "faces": len(comp.faces)}
                for i, comp in enumerate(components[:5])  # 最多显示 5 个
            ]
        else:
            largest_ratio = 0
            component_info = []

        passes = is_connected

        return {
            "is_connected": is_connected,
            "num_components": num_components,
            "largest_component_ratio": float(largest_ratio),
            "components_info": component_info,
            "passes": passes,
            "warning": None if passes else f"[警告]  网格存在 {num_components} 个独立组件，可能存在孤立部分"
        }

    def check_watertightness(self) -> Dict:
        """
        检查网格水密性

        Returns:
            检查结果字典
        """
        is_watertight = self.mesh.is_watertight
        is_winding_consistent = self.mesh.is_winding_consistent

        # 检查边界边（非流形边）
        edges = self.mesh.edges
        edge_count = {}
        for edge in edges:
            edge_key = tuple(sorted(edge))
            edge_count[edge_key] = edge_count.get(edge_key, 0) + 1

        boundary_edges = [e for e, count in edge_count.items() if count == 1]
        num_boundary_edges = len(boundary_edges)

        passes = is_watertight and is_winding_consistent

        return {
            "is_watertight": is_watertight,
            "is_winding_consistent": is_winding_consistent,
            "num_boundary_edges": num_boundary_edges,
            "passes": passes,
            "warning": None if passes else "[警告]  网格不是水密的或法向不一致，可能导致切片失败"
        }

    def run_all_checks(self, min_thickness: float = 0.2, critical_angle: float = 45.0) -> Dict:
        """
        运行所有检查

        Returns:
            综合检查结果
        """
        results = {
            "wall_thickness": self.check_wall_thickness(min_thickness),
            "overhang_angles": self.check_overhang_angles(critical_angle),
            "connectivity": self.check_connectivity(),
            "watertightness": self.check_watertightness()
        }

        # 综合评估
        all_passed = all(r["passes"] for r in results.values())
        warnings = [r["warning"] for r in results.values() if r["warning"] is not None]

        results["summary"] = {
            "all_checks_passed": all_passed,
            "num_warnings": len(warnings),
            "warnings": warnings
        }

        return results
