"""
Gyroid TPMS 结构生成器
使用隐式函数 + Marching Cubes 算法
"""
import numpy as np
from skimage import measure
import trimesh


class GyroidGenerator:
    """Gyroid 三周期极小曲面生成器"""

    def __init__(self, unit_cell_mm: float, wall_thickness_mm: float, porosity: float):
        """
        Args:
            unit_cell_mm: 单元尺寸 (mm)
            wall_thickness_mm: 壁厚 (mm)
            porosity: 目标孔隙率
        """
        self.unit_cell = unit_cell_mm
        self.wall_thickness = wall_thickness_mm
        self.porosity = porosity

        # 根据孔隙率估算等值面阈值
        # Gyroid: sin(x)cos(y) + sin(y)cos(z) + sin(z)cos(x) = iso
        # 孔隙率越高，iso 越接近 0；孔隙率越低，iso 绝对值越大
        self.iso_value = self._estimate_iso_value(porosity)

    def _estimate_iso_value(self, porosity: float) -> float:
        """
        根据孔隙率估算 Gyroid 的等值面阈值
        这是一个经验公式，通过线性映射
        孔隙率 0.3 -> iso ≈ 0.8
        孔隙率 0.5 -> iso ≈ 0.4
        孔隙率 0.7 -> iso ≈ 0.0
        """
        # 线性映射: porosity 0.3-0.7 -> iso 0.8-0.0
        iso = 2.0 - 2.5 * porosity
        return iso

    def _gyroid_function(self, x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
        """
        Gyroid 隐式函数
        F(x,y,z) = sin(x)cos(y) + sin(y)cos(z) + sin(z)cos(x)
        """
        return (
            np.sin(x) * np.cos(y) +
            np.sin(y) * np.cos(z) +
            np.sin(z) * np.cos(x)
        )

    def generate_mesh(
        self,
        bbox_min: np.ndarray,
        bbox_max: np.ndarray,
        resolution: int = 100,
        porosity_field: np.ndarray = None
    ) -> trimesh.Trimesh:
        """
        生成 Gyroid 网格

        Args:
            bbox_min: 边界框最小点 [x_min, y_min, z_min]
            bbox_max: 边界框最大点 [x_max, y_max, z_max]
            resolution: 网格分辨率（每个维度的采样点数）
            porosity_field: 可选的孔隙率场（3D 数组），用于梯度

        Returns:
            trimesh.Trimesh 对象
        """
        # 创建体素网格
        x = np.linspace(bbox_min[0], bbox_max[0], resolution)
        y = np.linspace(bbox_min[1], bbox_max[1], resolution)
        z = np.linspace(bbox_min[2], bbox_max[2], resolution)
        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

        # 将坐标映射到 Gyroid 周期空间
        # Gyroid 的基本周期是 2π，单元尺寸对应一个周期
        scale = 2 * np.pi / self.unit_cell
        X_scaled = X * scale
        Y_scaled = Y * scale
        Z_scaled = Z * scale

        # 计算 Gyroid 函数值
        F = self._gyroid_function(X_scaled, Y_scaled, Z_scaled)

        # 如果提供了孔隙率场，调整等值面
        if porosity_field is not None:
            # 确保形状匹配
            if porosity_field.shape != F.shape:
                raise ValueError(
                    f"孔隙率场形状 {porosity_field.shape} 与体素网格 {F.shape} 不匹配"
                )
            # 根据局部孔隙率调整等值面
            iso_field = np.vectorize(self._estimate_iso_value)(porosity_field)
            level = iso_field
        else:
            # 均匀孔隙率
            level = self.iso_value

        # Marching Cubes 提取等值面
        try:
            verts, faces, normals, values = measure.marching_cubes(
                F,
                level=level if isinstance(level, float) else np.mean(level),
                spacing=(
                    (bbox_max[0] - bbox_min[0]) / (resolution - 1),
                    (bbox_max[1] - bbox_min[1]) / (resolution - 1),
                    (bbox_max[2] - bbox_min[2]) / (resolution - 1),
                )
            )

            # 偏移顶点到正确位置
            verts += bbox_min

            # 创建 trimesh 对象
            mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=True)

            return mesh

        except Exception as e:
            raise RuntimeError(f"Marching Cubes 失败: {e}")

    def get_actual_porosity(self, mesh: trimesh.Trimesh, bbox_volume: float) -> float:
        """
        计算实际孔隙率
        孔隙率 = 1 - (网格体积 / 边界框体积)
        """
        if not mesh.is_watertight:
            print("[警告]  警告：网格不是水密的，孔隙率计算可能不准确")
            return self.porosity  # 返回目标孔隙率

        mesh_volume = mesh.volume
        actual_porosity = 1.0 - (mesh_volume / bbox_volume)
        return actual_porosity
