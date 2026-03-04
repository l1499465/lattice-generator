"""
菱形十二面体（Rhombic Dodecahedron）网状结构生成器
基于节点-杆件（Node-Strut）方法
"""
import numpy as np
import trimesh
from typing import List, Tuple


class DodecahedronGenerator:
    """菱形十二面体晶格生成器"""

    def __init__(self, unit_cell_mm: float, wall_thickness_mm: float, porosity: float):
        """
        Args:
            unit_cell_mm: 单元尺寸 (mm)
            wall_thickness_mm: 壁厚 (mm)
            porosity: 目标孔隙率（通过杆件半径控制）
        """
        self.unit_cell = unit_cell_mm
        self.wall_thickness = wall_thickness_mm
        self.porosity = porosity

        # 根据孔隙率估算杆件半径
        self.strut_radius = self._estimate_strut_radius(porosity, wall_thickness_mm)

    def _estimate_strut_radius(self, porosity: float, wall_thickness: float) -> float:
        """
        根据孔隙率估算杆件半径
        简化模型：杆件越粗，孔隙率越低
        porosity 0.7 -> radius ≈ 0.15 * unit_cell
        porosity 0.5 -> radius ≈ 0.25 * unit_cell
        porosity 0.3 -> radius ≈ 0.35 * unit_cell
        """
        # 线性映射
        radius_ratio = 0.55 - 0.5 * porosity  # 0.7 -> 0.2, 0.5 -> 0.3, 0.3 -> 0.4
        radius = radius_ratio * self.unit_cell

        # 确保半径不小于壁厚的一半
        min_radius = wall_thickness / 2.0
        return max(radius, min_radius)

    def _get_unit_cell_nodes(self) -> np.ndarray:
        """
        获取菱形十二面体单元的节点坐标（归一化到 [0,1]^3）
        菱形十二面体有 14 个顶点：
        - 8 个角点（立方体顶点）
        - 6 个面心点（立方体面中心）
        """
        # 角点（立方体顶点）
        corners = np.array([
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],  # 底面
            [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],  # 顶面
        ], dtype=float)

        # 面心点（立方体六个面的中心）
        face_centers = np.array([
            [0.5, 0.5, 0],    # 底面中心
            [0.5, 0.5, 1],    # 顶面中心
            [0, 0.5, 0.5],    # 左面中心
            [1, 0.5, 0.5],    # 右面中心
            [0.5, 0, 0.5],    # 前面中心
            [0.5, 1, 0.5],    # 后面中心
        ], dtype=float)

        nodes = np.vstack([corners, face_centers])
        return nodes

    def _get_unit_cell_struts(self) -> List[Tuple[int, int]]:
        """
        获取菱形十二面体单元的杆件连接关系
        每个角点连接到 3 个相邻面心点
        返回节点索引对列表
        """
        # 节点索引：0-7 是角点，8-13 是面心点
        # 面心索引：8-bottom, 9-top, 10-left, 11-right, 12-front, 13-back

        struts = []

        # 角点 0: (0,0,0) -> 连接 bottom(8), left(10), front(12)
        struts.extend([(0, 8), (0, 10), (0, 12)])

        # 角点 1: (1,0,0) -> 连接 bottom(8), right(11), front(12)
        struts.extend([(1, 8), (1, 11), (1, 12)])

        # 角点 2: (1,1,0) -> 连接 bottom(8), right(11), back(13)
        struts.extend([(2, 8), (2, 11), (2, 13)])

        # 角点 3: (0,1,0) -> 连接 bottom(8), left(10), back(13)
        struts.extend([(3, 8), (3, 10), (3, 13)])

        # 角点 4: (0,0,1) -> 连接 top(9), left(10), front(12)
        struts.extend([(4, 9), (4, 10), (4, 12)])

        # 角点 5: (1,0,1) -> 连接 top(9), right(11), front(12)
        struts.extend([(5, 9), (5, 11), (5, 12)])

        # 角点 6: (1,1,1) -> 连接 top(9), right(11), back(13)
        struts.extend([(6, 9), (6, 11), (6, 13)])

        # 角点 7: (0,1,1) -> 连接 top(9), left(10), back(13)
        struts.extend([(7, 9), (7, 10), (7, 13)])

        return struts

    def _create_strut_mesh(
        self,
        start: np.ndarray,
        end: np.ndarray,
        radius: float,
        segments: int = 8
    ) -> trimesh.Trimesh:
        """
        创建圆柱杆件网格

        Args:
            start: 起点坐标
            end: 终点坐标
            radius: 杆件半径
            segments: 圆周分段数
        """
        # 计算杆件方向和长度
        direction = end - start
        length = np.linalg.norm(direction)
        direction = direction / length

        # 创建圆柱（沿 Z 轴）
        cylinder = trimesh.creation.cylinder(
            radius=radius,
            height=length,
            sections=segments
        )

        # 计算旋转矩阵（将 Z 轴对齐到杆件方向）
        z_axis = np.array([0, 0, 1])
        rotation_axis = np.cross(z_axis, direction)
        rotation_axis_norm = np.linalg.norm(rotation_axis)

        if rotation_axis_norm > 1e-6:  # 不平行
            rotation_axis = rotation_axis / rotation_axis_norm
            angle = np.arccos(np.clip(np.dot(z_axis, direction), -1.0, 1.0))
            rotation_matrix = trimesh.transformations.rotation_matrix(
                angle, rotation_axis, point=[0, 0, 0]
            )
        else:  # 平行或反平行
            if np.dot(z_axis, direction) > 0:
                rotation_matrix = np.eye(4)
            else:
                rotation_matrix = trimesh.transformations.rotation_matrix(
                    np.pi, [1, 0, 0], point=[0, 0, 0]
                )

        # 平移到中点
        center = (start + end) / 2
        translation = trimesh.transformations.translation_matrix(center)

        # 应用变换
        transform = translation @ rotation_matrix
        cylinder.apply_transform(transform)

        return cylinder

    def generate_mesh(
        self,
        bbox_min: np.ndarray,
        bbox_max: np.ndarray,
        resolution: int = 100,
        porosity_field: np.ndarray = None
    ) -> trimesh.Trimesh:
        """
        生成菱形十二面体晶格网格

        Args:
            bbox_min: 边界框最小点
            bbox_max: 边界框最大点
            resolution: 未使用（保持接口一致）
            porosity_field: 未使用（v1.0 暂不支持梯度）

        Returns:
            trimesh.Trimesh 对象
        """
        # 计算需要的单元数量
        size = bbox_max - bbox_min
        num_cells = np.ceil(size / self.unit_cell).astype(int)

        # 获取单元模板
        unit_nodes = self._get_unit_cell_nodes()
        unit_struts = self._get_unit_cell_struts()

        # 收集所有杆件网格
        strut_meshes = []

        for i in range(num_cells[0] + 1):
            for j in range(num_cells[1] + 1):
                for k in range(num_cells[2] + 1):
                    # 当前单元的偏移
                    offset = np.array([i, j, k]) * self.unit_cell + bbox_min

                    # 缩放并偏移节点
                    cell_nodes = unit_nodes * self.unit_cell + offset

                    # 生成杆件
                    for (idx1, idx2) in unit_struts:
                        start = cell_nodes[idx1]
                        end = cell_nodes[idx2]

                        # 检查是否在边界框内
                        if (np.all(start >= bbox_min - 0.1) and np.all(start <= bbox_max + 0.1) and
                            np.all(end >= bbox_min - 0.1) and np.all(end <= bbox_max + 0.1)):

                            strut_mesh = self._create_strut_mesh(
                                start, end, self.strut_radius, segments=8
                            )
                            strut_meshes.append(strut_mesh)

        if not strut_meshes:
            raise RuntimeError("未生成任何杆件，请检查参数")

        # 合并所有杆件
        combined_mesh = trimesh.util.concatenate(strut_meshes)

        # 合并重复顶点并重新计算法向
        combined_mesh.merge_vertices()
        combined_mesh.fix_normals()

        return combined_mesh

    def get_actual_porosity(self, mesh: trimesh.Trimesh, bbox_volume: float) -> float:
        """计算实际孔隙率"""
        if not mesh.is_watertight:
            print("[警告]  警告：网格不是水密的，孔隙率计算可能不准确")
            return self.porosity

        mesh_volume = abs(mesh.volume)  # 取绝对值
        actual_porosity = 1.0 - (mesh_volume / bbox_volume)
        return max(0.0, min(1.0, actual_porosity))  # 限制在 0-1
