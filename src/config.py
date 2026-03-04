"""
配置模型定义与校验
使用 Pydantic 进行参数验证
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Literal, List, Optional, Tuple
import numpy as np


class GradientConfig(BaseModel):
    """梯度配置"""
    enabled: bool = Field(default=False, description="是否启用梯度")
    direction: Literal['x', 'y', 'z'] = Field(default='z', description="梯度方向")
    gradient_type: Literal['linear', 'exponential'] = Field(default='linear', description="梯度类型")
    segments: List[Tuple[float, float]] = Field(
        default=[(0.0, 0.65), (0.5, 0.55), (1.0, 0.45)],
        description="梯度段：[(位置比例, 孔隙率), ...]"
    )

    @field_validator('segments')
    @classmethod
    def validate_segments(cls, v):
        if len(v) < 2:
            raise ValueError("至少需要 2 个梯度段")
        if len(v) > 3:
            raise ValueError("最多支持 3 个梯度段")
        # 检查位置是否在 0-1 之间且递增
        positions = [seg[0] for seg in v]
        if not all(0 <= p <= 1 for p in positions):
            raise ValueError("梯度位置必须在 0-1 之间")
        if positions != sorted(positions):
            raise ValueError("梯度位置必须递增")
        # 检查孔隙率在合理范围
        porosities = [seg[1] for seg in v]
        if not all(0.3 <= p <= 0.8 for p in porosities):
            raise ValueError("孔隙率建议范围 30%-80%")
        return v


class LatticeConfig(BaseModel):
    """网状结构配置"""
    # 结构类型
    structure_type: Literal['gyroid', 'dodecahedron'] = Field(
        default='gyroid',
        description="结构类型：gyroid(TPMS) 或 dodecahedron(菱形十二面体)"
    )

    # 基本参数
    unit_cell_mm: float = Field(
        default=2.0,
        ge=1.0,
        le=5.0,
        description="单元尺寸(mm)，推荐 1.5-3.0mm"
    )

    wall_thickness_mm: float = Field(
        default=0.4,
        ge=0.2,
        le=1.0,
        description="壁厚(mm)，最小 0.2mm"
    )

    porosity: float = Field(
        default=0.60,
        ge=0.3,
        le=0.8,
        description="孔隙率，0.3-0.8"
    )

    # 基体几何
    base_geometry: Literal['cube', 'imported'] = Field(
        default='cube',
        description="基体类型：cube(方块试样) 或 imported(导入外部几何)"
    )

    cube_size_mm: Tuple[float, float, float] = Field(
        default=(10.0, 10.0, 10.0),
        description="方块试样尺寸 (X, Y, Z) mm"
    )

    imported_geometry_path: Optional[str] = Field(
        default=None,
        description="导入几何的路径（STL/STEP）"
    )

    # 梯度配置
    gradient: GradientConfig = Field(default_factory=GradientConfig)

    # 构建方向
    build_direction: Literal['x', 'y', 'z'] = Field(
        default='z',
        description="打印构建方向"
    )

    # 输出配置
    output_name: str = Field(
        default="lattice",
        description="输出文件名前缀"
    )

    version: str = Field(
        default="v1.0",
        description="版本号"
    )

    export_stl: bool = Field(default=True, description="导出 STL")
    export_step: bool = Field(default=True, description="导出 STEP")

    # 网格质量参数
    mesh_resolution: int = Field(
        default=100,
        ge=50,
        le=300,
        description="网格分辨率（marching cubes）"
    )

    @field_validator('wall_thickness_mm')
    @classmethod
    def validate_wall_thickness(cls, v):
        if v < 0.2:
            raise ValueError("壁厚不得小于 0.2mm（工艺最小限制）")
        return v

    @model_validator(mode='after')
    def validate_geometry(self):
        if self.base_geometry == 'imported' and not self.imported_geometry_path:
            raise ValueError("选择 imported 几何时必须提供 imported_geometry_path")
        return self

    def estimate_pore_size_um(self) -> float:
        """估算孔径（微米）"""
        pore_size_mm = self.unit_cell_mm * np.sqrt(self.porosity)
        return pore_size_mm * 1000  # 转换为微米

    def get_output_filename(self, extension: str) -> str:
        """生成符合规范的输出文件名"""
        gradient_suffix = f"_{self.gradient.direction}grad" if self.gradient.enabled else ""
        porosity_percent = int(self.porosity * 100)

        filename = (
            f"{self.structure_type}_"
            f"{self.unit_cell_mm:.1f}mm_"
            f"{porosity_percent}por"
            f"{gradient_suffix}_"
            f"{self.version}.{extension}"
        )
        return filename

    def get_warnings(self) -> List[str]:
        """获取配置警告"""
        warnings = []

        # 孔径检查
        pore_size = self.estimate_pore_size_um()
        if pore_size < 300 or pore_size > 800:
            warnings.append(
                f"[警告]  孔径估算 {pore_size:.0f}μm 超出推荐范围 300-800μm"
            )

        # 壁厚与工艺匹配
        if self.wall_thickness_mm < 0.4 and self.wall_thickness_mm >= 0.2:
            warnings.append(
                f"[警告]  壁厚 {self.wall_thickness_mm}mm 适用于 SLA/金属工艺，FDM 建议 ≥0.6mm"
            )

        # 单元尺寸检查
        if self.unit_cell_mm < 1.5 or self.unit_cell_mm > 3.0:
            warnings.append(
                f"[警告]  单元尺寸 {self.unit_cell_mm}mm 超出推荐范围 1.5-3.0mm"
            )

        return warnings


def load_config(config_path: str) -> LatticeConfig:
    """从 JSON/YAML 文件加载配置"""
    import json
    import yaml
    from pathlib import Path

    path = Path(config_path)

    if path.suffix == '.json':
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    elif path.suffix in ['.yaml', '.yml']:
        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
    else:
        raise ValueError(f"不支持的配置文件格式: {path.suffix}")

    return LatticeConfig(**data)
