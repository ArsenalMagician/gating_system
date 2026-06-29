"""热节模数计算模块

热节模数（Modulus）是铸造工艺设计中的核心参数
计算公式：M = V / S
    M - 热节模数 (单位：mm 或 cm)
    V - 铸件体积 (mm³ 或 cm³)
    S - 散热表面积 (mm² 或 cm²)

热节模数越大，冷却速度越慢，越容易形成缩孔缩松。
通过模数可以计算冒口尺寸、判断凝固顺序等。
"""

import math
from dataclasses import dataclass
from typing import Optional, Tuple, List
from enum import Enum


class ModulusUnit(Enum):
    """单位类型"""
    MM = "mm"
    CM = "cm"


@dataclass
class ModulusResult:
    """模数计算结果"""
    modulus: float
    volume: float
    surface_area: float
    unit: ModulusUnit
    description: str = ""

    def to_unit(self, target_unit: ModulusUnit) -> 'ModulusResult':
        """转换单位"""
        if self.unit == target_unit:
            return self

        if self.unit == ModulusUnit.MM and target_unit == ModulusUnit.CM:
            factor = 0.1
            vol_factor = 0.001
            area_factor = 0.01
        else:
            factor = 10.0
            vol_factor = 1000.0
            area_factor = 100.0

        return ModulusResult(
            modulus=self.modulus * factor,
            volume=self.volume * vol_factor,
            surface_area=self.surface_area * area_factor,
            unit=target_unit,
            description=self.description
        )


class HotSpotModulusCalculator:
    """热节模数计算器

    支持多种几何体型式的模数计算：
    - 板状体 (plate)
    - 杆状体 (rod/cylinder)
    - 立方体 (cube)
    - 球体 (sphere)
    - 长方体 (box)
    - 圆环体 (ring)
    - T形接头 (T-joint)
    - L形接头 (L-joint)
    """

    @staticmethod
    def _calc_modulus(volume: float, surface_area: float,
                      unit: ModulusUnit = ModulusUnit.MM,
                      description: str = "") -> ModulusResult:
        """计算模数"""
        if surface_area <= 0:
            raise ValueError("散热表面积必须大于0")

        modulus = volume / surface_area
        return ModulusResult(
            modulus=modulus,
            volume=volume,
            surface_area=surface_area,
            unit=unit,
            description=description
        )

    @staticmethod
    def plate_modulus(thickness: float, unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """板状体模数（无限大板，仅考虑两个大面散热）

        公式：M = t / 2
        t - 板厚
        """
        if thickness <= 0:
            raise ValueError("板厚必须大于0")

        volume = thickness * 100 * 100
        surface_area = 2 * 100 * 100
        modulus = thickness / 2.0

        return ModulusResult(
            modulus=modulus,
            volume=volume,
            surface_area=surface_area,
            unit=unit,
            description=f"板状体 (厚度={thickness}{unit.value})"
        )

    @staticmethod
    def rod_modulus(diameter: float, unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """圆杆/圆柱体模数（无限长杆，侧面散热）

        公式：M = d / 4
        d - 直径
        """
        if diameter <= 0:
            raise ValueError("直径必须大于0")

        radius = diameter / 2.0
        length = 100.0
        volume = math.pi * radius * radius * length
        surface_area = 2 * math.pi * radius * length
        modulus = diameter / 4.0

        return ModulusResult(
            modulus=modulus,
            volume=volume,
            surface_area=surface_area,
            unit=unit,
            description=f"圆杆 (直径={diameter}{unit.value})"
        )

    @staticmethod
    def cube_modulus(side: float, unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """立方体模数

        公式：M = a / 6
        a - 边长
        """
        if side <= 0:
            raise ValueError("边长必须大于0")

        volume = side ** 3
        surface_area = 6 * side * side
        modulus = side / 6.0

        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit,
            f"立方体 (边长={side}{unit.value})"
        )

    @staticmethod
    def sphere_modulus(diameter: float, unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """球体模数

        公式：M = d / 6
        d - 直径
        """
        if diameter <= 0:
            raise ValueError("直径必须大于0")

        radius = diameter / 2.0
        volume = (4.0 / 3.0) * math.pi * radius ** 3
        surface_area = 4 * math.pi * radius * radius
        modulus = diameter / 6.0

        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit,
            f"球体 (直径={diameter}{unit.value})"
        )

    @staticmethod
    def box_modulus(length: float, width: float, height: float,
                    unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """长方体模数

        公式：M = V / S = (L×W×H) / (2×(L×W + L×H + W×H))
        """
        if length <= 0 or width <= 0 or height <= 0:
            raise ValueError("长宽高必须大于0")

        volume = length * width * height
        surface_area = 2 * (length * width + length * height + width * height)

        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit,
            f"长方体 (L={length}, W={width}, H={height}{unit.value})"
        )

    @staticmethod
    def cylinder_modulus(diameter: float, height: float,
                         unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """圆柱体模数（有限高，全部表面散热）

        公式：M = (πr²h) / (2πr² + 2πrh)
        """
        if diameter <= 0 or height <= 0:
            raise ValueError("直径和高度必须大于0")

        radius = diameter / 2.0
        volume = math.pi * radius * radius * height
        surface_area = 2 * math.pi * radius * radius + 2 * math.pi * radius * height

        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit,
            f"圆柱体 (D={diameter}, H={height}{unit.value})"
        )

    @staticmethod
    def ring_modulus(outer_diameter: float, inner_diameter: float, height: float,
                     unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """圆环/圆筒模数

        内外侧及上下端面均散热
        """
        if outer_diameter <= 0 or inner_diameter <= 0 or height <= 0:
            raise ValueError("尺寸必须大于0")
        if inner_diameter >= outer_diameter:
            raise ValueError("内径必须小于外径")

        R = outer_diameter / 2.0
        r = inner_diameter / 2.0

        volume = math.pi * (R * R - r * r) * height
        surface_area = (2 * math.pi * R * height +
                        2 * math.pi * r * height +
                        2 * math.pi * (R * R - r * r))

        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit,
            f"圆筒 (OD={outer_diameter}, ID={inner_diameter}, H={height}{unit.value})"
        )

    @staticmethod
    def t_joint_modulus(plate_thickness: float, rib_thickness: float, rib_height: float,
                        unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """T形接头热节模数（近似计算）

        基于经验公式估算T形交接处的热节模数
        """
        if plate_thickness <= 0 or rib_thickness <= 0 or rib_height <= 0:
            raise ValueError("尺寸必须大于0")

        t1 = plate_thickness
        t2 = rib_thickness
        h = rib_height

        volume = t1 * t2 * 1.0 + t2 * h * 1.0 - t2 * t2 * 1.0

        surface_area = (2 * t1 * 1.0 +
                        2 * t2 * 1.0 +
                        2 * h * 1.0 -
                        2 * t2 * 1.0)

        modulus = volume / surface_area * 1.15

        return ModulusResult(
            modulus=modulus,
            volume=volume,
            surface_area=surface_area,
            unit=unit,
            description=f"T形接头 (板厚={t1}, 肋厚={t2}, 肋高={h}{unit.value})"
        )

    @staticmethod
    def l_joint_modulus(thickness1: float, thickness2: float,
                        unit: ModulusUnit = ModulusUnit.MM) -> ModulusResult:
        """L形角接热节模数（近似计算）"""
        if thickness1 <= 0 or thickness2 <= 0:
            raise ValueError("尺寸必须大于0")

        t1 = thickness1
        t2 = thickness2

        volume = t1 * t2 * 1.0
        surface_area = 2 * (t1 + t2) * 1.0

        modulus = volume / surface_area * 1.2

        return ModulusResult(
            modulus=modulus,
            volume=volume,
            surface_area=surface_area,
            unit=unit,
            description=f"L形角接 (厚度1={t1}, 厚度2={t2}{unit.value})"
        )

    @staticmethod
    def from_shape_volume_surface(volume: float, surface_area: float,
                                  unit: ModulusUnit = ModulusUnit.MM,
                                  description: str = "自定义形体") -> ModulusResult:
        """从体积和表面积计算模数（通用方法）

        可用于从STEP模型计算出的体积和表面积
        """
        return HotSpotModulusCalculator._calc_modulus(
            volume, surface_area, unit, description
        )

    @staticmethod
    def estimate_riser_modulus(casting_modulus: float, ratio: float = 1.2) -> float:
        """估算冒口模数（根据均衡凝固理论）

        冒口模数 = 铸件模数 × 模数比
        模数比一般取 1.1 ~ 1.3
        """
        if casting_modulus <= 0:
            raise ValueError("铸件模数必须大于0")
        if ratio < 1.0:
            raise ValueError("模数比必须大于等于1.0")

        return casting_modulus * ratio

    @staticmethod
    def calculate_solidification_time(modulus: float, k: float = 2.0) -> float:
        """估算凝固时间（Chvorinov准则）

        T = K × M²
        T - 凝固时间
        K - 凝固系数（与材质有关，铸钢约2.0）
        M - 模数
        """
        if modulus <= 0:
            raise ValueError("模数必须大于0")

        return k * modulus * modulus

    @staticmethod
    def compare_modulus(modulus_list: List[ModulusResult]) -> List[Tuple[str, float, int]]:
        """比较多个部位的模数，按冷却速度排序

        返回按冷却速度从快到慢排序的列表
        """
        sorted_list = sorted(
            enumerate(modulus_list),
            key=lambda x: x[1].modulus
        )

        result = []
        for rank, (idx, m) in enumerate(sorted_list, 1):
            result.append((m.description, m.modulus, rank))

        return result


def calculate_hot_spot_modulus_from_step(step_shape, unit: ModulusUnit = ModulusUnit.MM,
                                         compute_face_surface: bool = True) -> Optional[ModulusResult]:
    """从STEP模型计算热节模数

    Args:
        step_shape: TopoDS_Shape对象
        unit: 单位
        compute_face_surface: 是否按面计算散热面积（True=考虑所有面，False=近似）

    Returns:
        ModulusResult 或 None
    """
    try:
        from OCC.Core.BRepGProp import brepgprop_VolumeProperties, brepgprop_SurfaceProperties
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.Bnd import Bnd_Box
        from OCC.Core.BRepBndLib import brepbndlib_Add

        vol_props = GProp_GProps()
        brepgprop_VolumeProperties(step_shape, vol_props)
        volume = vol_props.Mass()

        surf_props = GProp_GProps()
        brepgprop_SurfaceProperties(step_shape, surf_props)
        surface_area = surf_props.Mass()

        if surface_area <= 0:
            return None

        return HotSpotModulusCalculator.from_shape_volume_surface(
            volume, surface_area, unit,
            description="STEP模型整体模数"
        )

    except Exception:
        return None
