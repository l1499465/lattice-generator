"""
梯度孔隙率控制模块
支持 2-3 段线性/指数梯度
"""
import numpy as np
from typing import List, Tuple, Literal


class GradientController:
    """梯度孔隙率控制器"""

    def __init__(
        self,
        direction: Literal['x', 'y', 'z'],
        gradient_type: Literal['linear', 'exponential'],
        segments: List[Tuple[float, float]]
    ):
        """
        Args:
            direction: 梯度方向 ('x', 'y', 'z')
            gradient_type: 梯度类型 ('linear', 'exponential')
            segments: 梯度段列表 [(位置比例, 孔隙率), ...]
                      位置比例: 0.0 (起点) 到 1.0 (终点)
                      孔隙率: 0.0-1.0
        """
        self.direction = direction
        self.gradient_type = gradient_type
        self.segments = sorted(segments, key=lambda x: x[0])  # 按位置排序

        # 提取位置和孔隙率
        self.positions = np.array([seg[0] for seg in self.segments])
        self.porosities = np.array([seg[1] for seg in self.segments])

    def create_porosity_field(
        self,
        bbox_min: np.ndarray,
        bbox_max: np.ndarray,
        resolution: int
    ) -> np.ndarray:
        """
        创建 3D 孔隙率场

        Args:
            bbox_min: 边界框最小点 [x_min, y_min, z_min]
            bbox_max: 边界框最大点 [x_max, y_max, z_max]
            resolution: 网格分辨率

        Returns:
            3D 数组，形状 (resolution, resolution, resolution)
        """
        # 创建坐标网格
        x = np.linspace(bbox_min[0], bbox_max[0], resolution)
        y = np.linspace(bbox_min[1], bbox_max[1], resolution)
        z = np.linspace(bbox_min[2], bbox_max[2], resolution)
        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

        # 选择梯度方向的坐标
        direction_map = {'x': X, 'y': Y, 'z': Z}
        coord = direction_map[self.direction]

        # 归一化到 [0, 1]
        coord_min = bbox_min[{'x': 0, 'y': 1, 'z': 2}[self.direction]]
        coord_max = bbox_max[{'x': 0, 'y': 1, 'z': 2}[self.direction]]
        coord_normalized = (coord - coord_min) / (coord_max - coord_min)

        # 根据梯度类型插值孔隙率
        if self.gradient_type == 'linear':
            porosity_field = self._linear_interpolation(coord_normalized)
        elif self.gradient_type == 'exponential':
            porosity_field = self._exponential_interpolation(coord_normalized)
        else:
            raise ValueError(f"不支持的梯度类型: {self.gradient_type}")

        return porosity_field

    def _linear_interpolation(self, coord_normalized: np.ndarray) -> np.ndarray:
        """线性插值"""
        porosity_field = np.zeros_like(coord_normalized)

        for i in range(len(self.positions) - 1):
            pos1, por1 = self.positions[i], self.porosities[i]
            pos2, por2 = self.positions[i + 1], self.porosities[i + 1]

            # 找到在当前段内的点
            mask = (coord_normalized >= pos1) & (coord_normalized <= pos2)

            # 线性插值
            t = (coord_normalized[mask] - pos1) / (pos2 - pos1)
            porosity_field[mask] = por1 + t * (por2 - por1)

        return porosity_field

    def _exponential_interpolation(self, coord_normalized: np.ndarray) -> np.ndarray:
        """指数插值（平滑过渡）"""
        porosity_field = np.zeros_like(coord_normalized)

        for i in range(len(self.positions) - 1):
            pos1, por1 = self.positions[i], self.porosities[i]
            pos2, por2 = self.positions[i + 1], self.porosities[i + 1]

            mask = (coord_normalized >= pos1) & (coord_normalized <= pos2)

            # 指数插值（sigmoid 型）
            t = (coord_normalized[mask] - pos1) / (pos2 - pos1)
            # 使用 smoothstep: 3t^2 - 2t^3
            t_smooth = 3 * t**2 - 2 * t**3
            porosity_field[mask] = por1 + t_smooth * (por2 - por1)

        return porosity_field

    def get_summary(self) -> dict:
        """获取梯度配置摘要"""
        return {
            "direction": self.direction,
            "gradient_type": self.gradient_type,
            "num_segments": len(self.segments),
            "porosity_range": [float(self.porosities.min()), float(self.porosities.max())],
            "segments": [
                {"position": float(pos), "porosity": float(por)}
                for pos, por in self.segments
            ]
        }
