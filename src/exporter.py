"""
网格导出模块
支持 STL 和 STEP 格式
"""
import trimesh
import numpy as np
from pathlib import Path
from typing import Optional


class MeshExporter:
    """网格导出器"""

    @staticmethod
    def export_stl(mesh: trimesh.Trimesh, output_path: str) -> bool:
        """
        导出 STL 文件

        Args:
            mesh: trimesh 网格对象
            output_path: 输出文件路径

        Returns:
            是否成功
        """
        try:
            # 确保目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 导出为二进制 STL（更小）
            mesh.export(output_path, file_type='stl_ascii')  # ASCII 更通用

            file_size_mb = Path(output_path).stat().st_size / (1024 * 1024)
            print(f"[OK] STL 导出成功: {output_path} ({file_size_mb:.2f} MB)")
            return True

        except Exception as e:
            print(f"[错误] STL 导出失败: {e}")
            return False

    @staticmethod
    def export_step_pythonocc(mesh: trimesh.Trimesh, output_path: str) -> bool:
        """
        使用 pythonocc-core 导出 STEP 文件（Faceted）

        Args:
            mesh: trimesh 网格对象
            output_path: 输出文件路径

        Returns:
            是否成功
        """
        try:
            from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
            from OCC.Core.Interface import Interface_Static
            from OCC.Core.IFSelect import IFSelect_RetDone
            from OCC.Core.TopoDS import TopoDS_Shape, TopoDS_Compound
            from OCC.Core.BRep import BRep_Builder
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing
            from OCC.Core.gp import gp_Pnt
            from OCC.Extend.DataExchange import write_step_file
            from OCC.Core.RWStl import RWStl
            from OCC.Core.TopoDS import TopoDS_Shell

            # 确保目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 方法1：先导出为 STL，再导入为 shape
            temp_stl = output_path.replace('.step', '_temp.stl').replace('.stp', '_temp.stl')
            mesh.export(temp_stl, file_type='stl_ascii')

            # 读取 STL 为 shape
            stl_reader = RWStl.RWStl()
            shape = stl_reader.ReadFile(temp_stl)

            # 导出为 STEP
            step_writer = STEPControl_Writer()
            Interface_Static.SetCVal_s("write.step.schema", "AP214")  # AP214 更通用

            step_writer.Transfer(shape, STEPControl_AsIs)
            status = step_writer.Write(output_path)

            # 删除临时文件
            Path(temp_stl).unlink(missing_ok=True)

            if status == IFSelect_RetDone:
                file_size_mb = Path(output_path).stat().st_size / (1024 * 1024)
                print(f"[OK] STEP 导出成功 (pythonocc): {output_path} ({file_size_mb:.2f} MB)")
                return True
            else:
                print(f"[错误] STEP 导出失败 (pythonocc): 状态码 {status}")
                return False

        except ImportError:
            print("[警告]  pythonocc-core 未安装，跳过 STEP 导出")
            return False
        except Exception as e:
            print(f"[错误] STEP 导出失败 (pythonocc): {e}")
            return False

    @staticmethod
    def export_step_fallback(mesh: trimesh.Trimesh, output_path: str) -> bool:
        """
        备用 STEP 导出方法（通过 OBJ 中转）

        Args:
            mesh: trimesh 网格对象
            output_path: 输出文件路径

        Returns:
            是否成功
        """
        try:
            # trimesh 原生不支持 STEP，使用 OBJ 作为替代或提示用户
            print("[警告]  STEP 导出需要 pythonocc-core，当前未安装")
            print("[提示] 建议：")
            print("   1. 使用 STL 文件进行打印")
            print("   2. 安装 pythonocc-core: conda install -c conda-forge pythonocc-core")
            print("   3. 使用 FreeCAD/MeshLab 手动转换 STL 到 STEP")

            # 尝试导出为 OBJ（某些 CAE 软件也支持）
            obj_path = output_path.replace('.step', '.obj').replace('.stp', '.obj')
            mesh.export(obj_path, file_type='obj')
            print(f"[报告] 已导出 OBJ 格式作为替代: {obj_path}")

            return False

        except Exception as e:
            print(f"[错误] 备用导出失败: {e}")
            return False

    @staticmethod
    def export_step(mesh: trimesh.Trimesh, output_path: str) -> bool:
        """
        导出 STEP 文件（自动选择方法）

        Args:
            mesh: trimesh 网格对象
            output_path: 输出文件路径

        Returns:
            是否成功
        """
        # 优先尝试 pythonocc
        success = MeshExporter.export_step_pythonocc(mesh, output_path)

        if not success:
            # 回退到备用方法
            success = MeshExporter.export_step_fallback(mesh, output_path)

        return success

    @staticmethod
    def export_all(
        mesh: trimesh.Trimesh,
        output_dir: str,
        base_name: str,
        export_stl: bool = True,
        export_step: bool = True
    ) -> dict:
        """
        导出所有格式

        Args:
            mesh: trimesh 网格对象
            output_dir: 输出目录
            base_name: 文件名（不含扩展名）
            export_stl: 是否导出 STL
            export_step: 是否导出 STEP

        Returns:
            导出结果字典 {"stl": path, "step": path}
        """
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)

        results = {}

        if export_stl:
            stl_path = output_dir_path / f"{base_name}.stl"
            if MeshExporter.export_stl(mesh, str(stl_path)):
                results["stl"] = str(stl_path)

        if export_step:
            step_path = output_dir_path / f"{base_name}.step"
            if MeshExporter.export_step(mesh, str(step_path)):
                results["step"] = str(step_path)

        return results
