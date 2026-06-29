from __future__ import annotations

"""STEP文件导入模块

用于导入STEP格式的3D CAD模型文件，提取几何信息供浇注系统设计使用。
基于pythonocc开发。
"""

import os
from pathlib import Path
from typing import Optional, List, Tuple
from dataclasses import dataclass

try:
    from OCC.Core.STEPControl import STEPControl_Reader
    from OCC.Core.IFSelect import IFSelect_RetDone
    from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_SHELL, TopAbs_COMPOUND
    from OCC.Core.TopExp import TopExp_Explorer
    from OCC.Core.BRep import BRep_Tool
    from OCC.Core.BRepBndLib import brepbndlib_AddClose
    from OCC.Core.Bnd import Bnd_Box
    from OCC.Core.ShapeAnalysis import ShapeAnalysis_ShapeContents
    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.BRepGProp import brepgprop_VolumeProperties, brepgprop_SurfaceProperties
    from OCC.Core.TopoDS import TopoDS_Shape, TopoDS_Face, TopoDS_Compound
    PYTHONOCC_AVAILABLE = True
except ImportError:
    try:
        from OCC.STEPControl import STEPControl_Reader
        from OCC.IFSelect import IFSelect_RetDone
        from OCC.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_SHELL, TopAbs_COMPOUND
        from OCC.TopExp import TopExp_Explorer
        from OCC.BRep import BRep_Tool
        from OCC.BRepBndLib import brepbndlib_AddClose
        from OCC.Bnd import Bnd_Box
        from OCC.ShapeAnalysis import ShapeAnalysis_ShapeContents
        from OCC.GProp import GProp_GProps
        from OCC.BRepGProp import brepgprop_VolumeProperties, brepgprop_SurfaceProperties
        from OCC.TopoDS import TopoDS_Shape, TopoDS_Face, TopoDS_Compound
        PYTHONOCC_AVAILABLE = True
    except ImportError:
        PYTHONOCC_AVAILABLE = False


@dataclass
class StepImportResult:
    """STEP文件导入结果"""
    success: bool
    shape: Optional["TopoDS_Shape"] = None
    bounding_box: Optional[Tuple[float, float, float, float, float, float]] = None
    volume: float = 0.0
    surface_area: float = 0.0
    face_count: int = 0
    error_message: Optional[str] = None
    file_path: Optional[str] = None


class StepImporter:
    """STEP文件导入器"""

    SUPPORTED_EXTENSIONS = {".step", ".stp"}

    def __init__(self):
        if not PYTHONOCC_AVAILABLE:
            raise ImportError(
                "pythonocc库未安装，请运行: pip install pythonocc-core"
            )

    @classmethod
    def is_step_file(cls, file_path: str) -> bool:
        """检查文件是否为STEP格式"""
        ext = Path(file_path).suffix.lower()
        return ext in cls.SUPPORTED_EXTENSIONS

    def import_file(self, file_path: str) -> StepImportResult:
        """导入STEP文件

        Args:
            file_path: STEP文件路径

        Returns:
            StepImportResult: 包含导入结果和几何信息的数据类
        """
        path = Path(file_path)

        if not path.exists():
            return StepImportResult(
                success=False,
                error_message=f"文件不存在: {file_path}",
                file_path=file_path
            )

        if not self.is_step_file(str(path)):
            return StepImportResult(
                success=False,
                error_message=f"不支持的文件格式: {path.suffix}，仅支持.step和.stp",
                file_path=file_path
            )

        try:
            # 读取STEP文件
            reader = STEPControl_Reader()
            status = reader.ReadFile(str(path))

            if status != IFSelect_RetDone:
                return StepImportResult(
                    success=False,
                    error_message="读取文件失败",
                    file_path=file_path
                )

            # 导入所有实体
            reader.TransferRoots()

            # 获取最终形状
            shape = reader.OneShape()

            if shape is None:
                return StepImportResult(
                    success=False,
                    error_message="无法提取形状",
                    file_path=file_path
                )

            # 计算几何属性
            bbox = self._compute_bounding_box(shape)
            volume = self._compute_volume(shape)
            surface_area = self._compute_surface_area(shape)
            face_count = self._count_faces(shape)

            return StepImportResult(
                success=True,
                shape=shape,
                bounding_box=bbox,
                volume=volume,
                surface_area=surface_area,
                face_count=face_count,
                file_path=str(path)
            )

        except Exception as e:
            return StepImportResult(
                success=False,
                error_message=f"导入失败: {str(e)}",
                file_path=file_path
            )

    def _compute_bounding_box(self, shape: "TopoDS_Shape") -> Tuple[float, float, float, float, float, float]:
        """计算边界框"""
        bbox = Bnd_Box()
        bbox.SetVoid()
        brepbndlib_AddClose(shape, bbox)

        xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
        return (xmin, ymin, zmin, xmax, ymax, zmax)

    def _compute_volume(self, shape: "TopoDS_Shape") -> float:
        """计算体积"""
        props = GProp_GProps()
        try:
            brepgprop_VolumeProperties(shape, props)
            return props.Mass()
        except:
            return 0.0

    def _compute_surface_area(self, shape: "TopoDS_Shape") -> float:
        """计算表面积"""
        props = GProp_GProps()
        try:
            brepgprop_SurfaceProperties(shape, props)
            return props.Mass()
        except:
            return 0.0

    def _count_faces(self, shape: "TopoDS_Shape") -> int:
        """统计面数量"""
        explorer = TopExp_Explorer(shape, TopAbs_FACE)
        count = 0
        while explorer.More():
            count += 1
            explorer.Next()
        return count

    def get_section_curves(
        self,
        shape: "TopoDS_Shape",
        height: float,
        plane: str = "XY"
    ) -> List:
        """获取指定高度的水平截面线

        Args:
            shape: 3D形状
            height: 截面高度
            plane: 平面方向 ("XY", "XZ", "YZ")

        Returns:
            截面线列表
        """
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeSection
        from OCC.Core.BRepIntCurveSurface import BRepIntCurveSurface_Inter
        from OCC.Core.Geom import Geom_Plane
        from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Ax3

        # 创建切割平面
        if plane == "XY":
            plane = Geom_Plane(gp_Ax3(gp_Pnt(0, 0, height), gp_Dir(0, 0, 1)))
        elif plane == "XZ":
            plane = Geom_Plane(gp_Ax3(gp_Pnt(0, height, 0), gp_Dir(0, 1, 0)))
        elif plane == "YZ":
            plane = Geom_Plane(gp_Ax3(gp_Pnt(height, 0, 0), gp_Dir(1, 0, 0)))

        return []  # 返回空列表，截面功能需要进一步实现

    def get_highest_point(self, shape: "TopoDS_Shape") -> Tuple[float, float, float]:
        """获取形状的最高点"""
        bbox = self._compute_bounding_box(shape)
        return (bbox[3], bbox[4], bbox[5])

    def get_lowest_point(self, shape: "TopoDS_Shape") -> Tuple[float, float, float]:
        """获取形状的最低点"""
        bbox = self._compute_bounding_box(shape)
        return (bbox[0], bbox[1], bbox[2])


def import_step_file(file_path: str) -> StepImportResult:
    """快速导入STEP文件的便捷函数

    Args:
        file_path: STEP文件路径

    Returns:
        StepImportResult: 导入结果
    """
    importer = StepImporter()
    return importer.import_file(file_path)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        print(f"正在导入: {file_path}")

        result = import_step_file(file_path)

        if result.success:
            print(f"导入成功!")
            print(f"  边界框: {result.bounding_box}")
            print(f"  体积: {result.volume:.2f}")
            print(f"  表面积: {result.surface_area:.2f}")
            print(f"  面数: {result.face_count}")
        else:
            print(f"导入失败: {result.error_message}")
    else:
        print("用法: python step_importer.py <step文件路径>")
