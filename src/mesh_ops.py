"""
网格操作模块
包括布尔运算、裁剪、修复等
"""
import numpy as np
import trimesh
import pyvista as pv
from typing import Optional


class MeshOperations:
    """网格操作工具类"""

    @staticmethod
    def create_bounding_box_mesh(bbox_min: np.ndarray, bbox_max: np.ndarray) -> trimesh.Trimesh:
        """
        创建边界框网格（立方体）

        Args:
            bbox_min: 最小点 [x, y, z]
            bbox_max: 最大点 [x, y, z]

        Returns:
            trimesh.Trimesh 立方体网格
        """
        size = bbox_max - bbox_min
        center = (bbox_min + bbox_max) / 2

        box = trimesh.creation.box(extents=size)
        box.apply_translation(center)

        return box

    @staticmethod
    def load_external_geometry(file_path: str) -> trimesh.Trimesh:
        """
        加载外部几何（STL/STEP）

        Args:
            file_path: 文件路径

        Returns:
            trimesh.Trimesh 对象
        """
        try:
            mesh = trimesh.load(file_path, force='mesh')
            if not isinstance(mesh, trimesh.Trimesh):
                raise ValueError(f"文件 {file_path} 未能加载为单一网格")
            return mesh
        except Exception as e:
            raise RuntimeError(f"加载外部几何失败: {e}")

    @staticmethod
    def boolean_intersection_trimesh(
        lattice_mesh: trimesh.Trimesh,
        base_mesh: trimesh.Trimesh
    ) -> Optional[trimesh.Trimesh]:
        """
        使用 trimesh 进行布尔交集（快速但可能不稳定）

        Args:
            lattice_mesh: 网状结构网格
            base_mesh: 基体网格

        Returns:
            交集网格，失败返回 None
        """
        try:
            result = lattice_mesh.intersection(base_mesh, engine='blender')
            return result
        except Exception as e:
            print(f"[警告]  Trimesh 布尔运算失败: {e}")
            return None

    @staticmethod
    def boolean_intersection_pyvista(
        lattice_mesh: trimesh.Trimesh,
        base_mesh: trimesh.Trimesh
    ) -> Optional[trimesh.Trimesh]:
        """
        使用 PyVista (VTK) 进行布尔交集（更稳定）

        Args:
            lattice_mesh: 网状结构网格
            base_mesh: 基体网格

        Returns:
            交集网格
        """
        try:
            # 转换为 PyVista PolyData
            lattice_pv = pv.wrap(lattice_mesh)
            base_pv = pv.wrap(base_mesh)

            # 确保是 PolyData 类型
            if not isinstance(lattice_pv, pv.PolyData):
                lattice_pv = lattice_pv.extract_surface()
            if not isinstance(base_pv, pv.PolyData):
                base_pv = base_pv.extract_surface()

            # 执行布尔交集
            result_pv = lattice_pv.boolean_intersection(base_pv)

            # 转换回 trimesh
            faces = result_pv.faces.reshape(-1, 4)[:, 1:]  # PyVista 格式 [n, i1, i2, i3]
            result_trimesh = trimesh.Trimesh(
                vertices=result_pv.points,
                faces=faces,
                process=True
            )

            return result_trimesh

        except Exception as e:
            print(f"[警告]  PyVista 布尔运算失败: {e}")
            return None

    @staticmethod
    def clip_to_base_geometry(
        lattice_mesh: trimesh.Trimesh,
        base_mesh: trimesh.Trimesh,
        use_pyvista: bool = True
    ) -> trimesh.Trimesh:
        """
        将网状结构裁剪到基体几何内

        Args:
            lattice_mesh: 网状结构网格
            base_mesh: 基体网格
            use_pyvista: 是否优先使用 PyVista（推荐）

        Returns:
            裁剪后的网格
        """
        if use_pyvista:
            result = MeshOperations.boolean_intersection_pyvista(lattice_mesh, base_mesh)
            if result is not None:
                return result
            print("[警告]  PyVista 失败，回退到 Trimesh")

        # 回退到 trimesh
        result = MeshOperations.boolean_intersection_trimesh(lattice_mesh, base_mesh)
        if result is not None:
            return result

        # 如果都失败，返回原始网格并警告
        print("[警告]  所有布尔运算方法失败，返回未裁剪的网格")
        return lattice_mesh

    @staticmethod
    def repair_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """
        修复网格（填充孔洞、修复法向等）

        Args:
            mesh: 输入网格

        Returns:
            修复后的网格
        """
        # Trimesh 的 process=True 已经做了基本修复
        # 这里可以添加更多修复步骤

        # 移除退化面
        mesh.remove_degenerate_faces()

        # 移除重复面
        mesh.remove_duplicate_faces()

        # 合并近距离顶点
        mesh.merge_vertices()

        # 修复法向方向
        mesh.fix_normals()

        return mesh

    @staticmethod
    def check_connectivity(mesh: trimesh.Trimesh) -> dict:
        """
        检查网格连通性

        Returns:
            {
                "is_connected": bool,
                "num_components": int,
                "largest_component_ratio": float
            }
        """
        # 分割网格为独立组件
        components = mesh.split(only_watertight=False)

        num_components = len(components)
        is_connected = (num_components == 1)

        if num_components > 0:
            # 计算最大组件占比
            volumes = [abs(comp.volume) if comp.is_watertight else len(comp.vertices)
                       for comp in components]
            largest_component_ratio = max(volumes) / sum(volumes)
        else:
            largest_component_ratio = 0.0

        return {
            "is_connected": is_connected,
            "num_components": num_components,
            "largest_component_ratio": largest_component_ratio
        }
