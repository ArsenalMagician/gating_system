"""热节识别模块

基于内切球/距离场方法识别铸件中的热节区域

热节：铸件中冷却速度最慢的区域，容易产生缩孔缩松
识别方法：
1. 体素化铸件模型
2. 计算每个内部体素到最近表面的距离
3. 距离最大的区域即为热节
4. 热节模数 ≈ 最大内切球半径 / 2
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from enum import Enum


class HotSpotType(Enum):
    """热节类型"""
    SURFACE = "surface"
    INTERNAL = "internal"
    EDGE = "edge"
    CORNER = "corner"


@dataclass
class HotSpotRegion:
    """热节区域"""
    center: Tuple[float, float, float]
    max_radius: float
    volume: float
    local_modulus: float
    voxel_count: int
    spot_type: HotSpotType = HotSpotType.INTERNAL
    rank: int = 0


@dataclass
class HotSpotDetectionResult:
    """热节检测结果"""
    hot_spots: List[HotSpotRegion] = field(default_factory=list)
    voxel_size: float = 0.0
    grid_shape: Tuple[int, int, int] = (0, 0, 0)
    bounding_box: Tuple[float, float, float, float, float, float] = (0, 0, 0, 0, 0, 0)
    total_voxels: int = 0
    max_distance: float = 0.0

    @property
    def num_hot_spots(self) -> int:
        """热节数量"""
        return len(self.hot_spots)


class HotSpotDetector:
    """热节检测器

    使用体素化+距离场方法识别铸件热节
    """

    def __init__(self, voxel_size: float = 2.0):
        """
        Args:
            voxel_size: 体素大小（mm），越小精度越高但计算越慢
        """
        self.voxel_size = voxel_size
        self._distance_field = None
        self._voxel_grid = None
        self._bbox = None
        self._grid_shape = None

    def detect_from_shape(self, shape, num_hot_spots: int = 5,
                          min_radius_ratio: float = 0.1) -> HotSpotDetectionResult:
        """从TopoDS_Shape检测热节

        Args:
            shape: TopoDS_Shape 对象
            num_hot_spots: 返回前N个最大的热节
            min_radius_ratio: 最小热节半径比例（相对于最大半径）

        Returns:
            HotSpotDetectionResult
        """
        try:
            from OCC.Core.Bnd import Bnd_Box
            from OCC.Core.BRepBndLib import brepbndlib_Add
            from OCC.Core.gp import gp_Pnt

            bbox = Bnd_Box()
            brepbndlib_Add(shape, bbox, True)
            xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()

            self._bbox = (xmin, ymin, zmin, xmax, ymax, zmax)

            nx = int(np.ceil((xmax - xmin) / self.voxel_size)) + 2
            ny = int(np.ceil((ymax - ymin) / self.voxel_size)) + 2
            nz = int(np.ceil((zmax - zmin) / self.voxel_size)) + 2

            self._grid_shape = (nx, ny, nz)

            voxel_grid = np.zeros((nx, ny, nz), dtype=np.uint8)

            self._voxelize_shape(shape, voxel_grid, xmin, ymin, zmin)

            distance_field = self._compute_signed_distance(voxel_grid)

            self._distance_field = distance_field
            self._voxel_grid = voxel_grid

            hot_spots = self._extract_hot_spots(
                distance_field, voxel_grid,
                num_hot_spots, min_radius_ratio,
                xmin, ymin, zmin
            )

            max_dist = np.max(distance_field[voxel_grid == 1]) * self.voxel_size

            result = HotSpotDetectionResult(
                hot_spots=hot_spots,
                voxel_size=self.voxel_size,
                grid_shape=self._grid_shape,
                bounding_box=self._bbox,
                total_voxels=int(np.sum(voxel_grid)),
                max_distance=max_dist
            )

            return result

        except Exception as e:
            print(f"热节检测错误: {e}")
            import traceback
            traceback.print_exc()
            return HotSpotDetectionResult()

    def _voxelize_shape(self, shape, voxel_grid, x0, y0, z0):
        """将形状体素化（简化方法：使用点采样判断）

        对于每个体素中心点，判断是否在形状内部
        """
        try:
            from OCC.Core.BRepClass3d import BRepClass3d_SolidClassifier
            from OCC.Core.TopAbs import TopAbs_IN, TopAbs_ON
            from OCC.Core.gp import gp_Pnt

            nx, ny, nz = voxel_grid.shape
            vs = self.voxel_size

            classifier = BRepClass3d_SolidClassifier(shape)

            for i in range(nx):
                x = x0 + (i + 0.5) * vs
                for j in range(ny):
                    y = y0 + (j + 0.5) * vs
                    for k in range(nz):
                        z = z0 + (k + 0.5) * vs
                        pnt = gp_Pnt(x, y, z)
                        classifier.Perform(pnt, 1e-6)
                        state = classifier.State()
                        if state == TopAbs_IN or state == TopAbs_ON:
                            voxel_grid[i, j, k] = 1

        except Exception as e:
            print(f"体素化错误: {e}")

    def _compute_signed_distance(self, voxel_grid):
        """计算有符号距离场（内部为正）

        简化版本：使用3D欧式距离变换
        """
        nx, ny, nz = voxel_grid.shape

        boundary = np.zeros_like(voxel_grid, dtype=np.uint8)

        for i in range(1, nx - 1):
            for j in range(1, ny - 1):
                for k in range(1, nz - 1):
                    if voxel_grid[i, j, k] == 1:
                        if (voxel_grid[i-1, j, k] == 0 or
                            voxel_grid[i+1, j, k] == 0 or
                            voxel_grid[i, j-1, k] == 0 or
                            voxel_grid[i, j+1, k] == 0 or
                            voxel_grid[i, j, k-1] == 0 or
                            voxel_grid[i, j, k+1] == 0):
                            boundary[i, j, k] = 1

        distance = self._distance_transform_3d(voxel_grid, boundary)

        return distance

    def _distance_transform_3d(self, voxel_grid, boundary):
        """3D距离变换（简化版本 - 多扫描方法）

        计算每个内部体素到最近边界体素的距离（以体素为单位）
        """
        nx, ny, nz = voxel_grid.shape

        dist = np.full((nx, ny, nz), np.inf, dtype=np.float32)

        dist[boundary == 1] = 0

        for i in range(nx):
            for j in range(ny):
                for k in range(nz):
                    if voxel_grid[i, j, k] == 1:
                        d = dist[i, j, k]
                        if i > 0:
                            d = min(d, dist[i-1, j, k] + 1)
                        if j > 0:
                            d = min(d, dist[i, j-1, k] + 1)
                        if k > 0:
                            d = min(d, dist[i, j, k-1] + 1)
                        dist[i, j, k] = d

        for i in range(nx-1, -1, -1):
            for j in range(ny-1, -1, -1):
                for k in range(nz-1, -1, -1):
                    if voxel_grid[i, j, k] == 1:
                        d = dist[i, j, k]
                        if i < nx-1:
                            d = min(d, dist[i+1, j, k] + 1)
                        if j < ny-1:
                            d = min(d, dist[i, j+1, k] + 1)
                        if k < nz-1:
                            d = min(d, dist[i, j, k+1] + 1)
                        dist[i, j, k] = d

        for _ in range(2):
            for i in range(nx):
                for j in range(ny):
                    for k in range(nz):
                        if voxel_grid[i, j, k] == 1:
                            d = dist[i, j, k]
                            for di in [-1, 0, 1]:
                                for dj in [-1, 0, 1]:
                                    for dk in [-1, 0, 1]:
                                        if di == 0 and dj == 0 and dk == 0:
                                            continue
                                        ni, nj, nk = i+di, j+dj, k+dk
                                        if 0 <= ni < nx and 0 <= nj < ny and 0 <= nk < nz:
                                            dd = np.sqrt(di*di + dj*dj + dk*dk)
                                            d = min(d, dist[ni, nj, nk] + dd)
                            dist[i, j, k] = d

        return dist

    def _extract_hot_spots(self, distance_field, voxel_grid, num_hot_spots,
                            min_radius_ratio, x0, y0, z0) -> List[HotSpotRegion]:
        """提取热节区域

        找出距离场中的局部极大值点
        """
        nx, ny, nz = distance_field.shape
        vs = self.voxel_size

        max_dist = np.max(distance_field[voxel_grid == 1])
        min_radius = max_dist * min_radius_ratio

        local_maxima = []

        for i in range(2, nx-2):
            for j in range(2, ny-2):
                for k in range(2, nz-2):
                    if voxel_grid[i, j, k] == 1:
                        d = distance_field[i, j, k]
                        if d < min_radius:
                            continue

                        is_max = True
                        for di in [-1, 0, 1]:
                            for dj in [-1, 0, 1]:
                                for dk in [-1, 0, 1]:
                                    if di == 0 and dj == 0 and dk == 0:
                                        continue
                                    ni, nj, nk = i+di, j+dj, k+dk
                                    if voxel_grid[ni, nj, nk] == 1:
                                        if distance_field[ni, nj, nk] > d:
                                            is_max = False
                                            break
                                if not is_max:
                                    break
                            if not is_max:
                                break

                        if is_max and d > 0:
                            local_maxima.append((d, i, j, k))

        local_maxima.sort(reverse=True, key=lambda x: x[0])

        hot_spots = []
        used = np.zeros((nx, ny, nz), dtype=bool)
        rank = 1

        for d, i, j, k in local_maxima:
            if len(hot_spots) >= num_hot_spots:
                break
            if used[i, j, k]:
                continue

            radius = int(d)
            volume, v_count = self._region_volume(
                distance_field, voxel_grid, used, i, j, k, radius * 0.6
            )

            if volume > 0:
                cx = x0 + (i + 0.5) * vs
                cy = y0 + (j + 0.5) * vs
                cz = z0 + (k + 0.5) * vs

                actual_radius = d * vs
                local_modulus = actual_radius / 2.0

                spot_type = self._classify_hot_spot(i, j, k, voxel_grid, distance_field)

                hot_spot = HotSpotRegion(
                    center=(cx, cy, cz),
                    max_radius=actual_radius,
                    volume=volume * (vs ** 3),
                    local_modulus=local_modulus,
                    voxel_count=v_count,
                    spot_type=spot_type,
                    rank=rank
                )
                hot_spots.append(hot_spot)
                rank += 1

        return hot_spots

    def _region_volume(self, distance_field, voxel_grid, used, ci, cj, ck, radius):
        """计算热节区域体积（使用洪水填充）"""
        nx, ny, nz = voxel_grid.shape
        center_dist = distance_field[ci, cj, ck]
        threshold = center_dist * 0.6

        queue = [(ci, cj, ck)]
        visited = set()
        visited.add((ci, cj, ck))
        count = 0

        max_r2 = radius * radius

        while queue:
            i, j, k = queue.pop(0)
            used[i, j, k] = True
            count += 1

            for di, dj, dk in [
                (1, 0, 0), (-1, 0, 0),
                (0, 1, 0), (0, -1, 0),
                (0, 0, 1), (0, 0, -1)
            ]:
                ni, nj, nk = i + di, j + dj, k + dk
                if 0 <= ni < nx and 0 <= nj < ny and 0 <= nk < nz:
                    if (ni, nj, nk) not in visited:
                        if voxel_grid[ni, nj, nk] == 1:
                            if distance_field[ni, nj, nk] >= threshold:
                                dr2 = (ni-ci)**2 + (nj-cj)**2 + (nk-ck)**2
                                if dr2 <= max_r2:
                                    visited.add((ni, nj, nk))
                                    queue.append((ni, nj, nk))

        return count, count

    def _classify_hot_spot(self, i, j, k, voxel_grid, distance_field) -> HotSpotType:
        """分类热节类型"""
        nx, ny, nz = voxel_grid.shape
        d = distance_field[i, j, k]

        face_count = 0
        for di, dj, dk in [
            (1, 0, 0), (-1, 0, 0),
            (0, 1, 0), (0, -1, 0),
            (0, 0, 1), (0, 0, -1)
        ]:
            ni, nj, nk = i + di, j + dj, k + dk
            if 0 <= ni < nx and 0 <= nj < ny and 0 <= nk < nz:
                if voxel_grid[ni, nj, nk] == 0:
                    face_count += 1

        if face_count == 0:
            return HotSpotType.INTERNAL
        elif face_count == 1:
            return HotSpotType.SURFACE
        elif face_count == 2:
            return HotSpotType.EDGE
        else:
            return HotSpotType.CORNER

    def get_distance_field(self) -> Optional[np.ndarray]:
        """获取距离场数据"""
        return self._distance_field

    def get_voxel_grid(self) -> Optional[np.ndarray]:
        """获取体素网格"""
        return self._voxel_grid


def analyze_hot_spots(shape, voxel_size: float = 2.0, num_spots: int = 5) -> HotSpotDetectionResult:
    """便捷函数：分析形状的热节

    Args:
        shape: TopoDS_Shape对象
        voxel_size: 体素大小（mm）
        num_spots: 返回前N个最大热节

    Returns:
        HotSpotDetectionResult
    """
    detector = HotSpotDetector(voxel_size=voxel_size)
    return detector.detect_from_shape(shape, num_hot_spots=num_spots)
