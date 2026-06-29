"""壁厚分析模块

使用表面三角化 + 射线求交法测量壁厚
类似UG的快速壁厚分析效果

方法原理：
- 将表面三角化，获取所有三角面顶点
- 从每个表面点沿法线向内发射射线
- 用Möller-Trumbore算法求射线与三角面的交点
- 空间网格加速，只检查射线经过的网格单元
- 使用彩虹色映射可视化（红→黄→绿→青→蓝）
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Tuple, Dict
from enum import Enum


class WallThicknessMethod(Enum):
    DISTANCE_FIELD = "distance_field"


@dataclass
class WallThicknessResult:
    min_thickness: float = 0.0
    max_thickness: float = 0.0
    avg_thickness: float = 0.0
    median_thickness: float = 0.0
    sample_count: int = 0
    sample_points: List[Tuple[float, float, float]] = field(default_factory=list)
    thickness_values: List[float] = field(default_factory=list)
    face_colors: dict = field(default_factory=dict)
    unit: str = "mm"


def create_rainbow_colormap(num=256):
    colors = []
    stops = [(0.0, (0,0,1)), (0.25,(0,1,1)), (0.5,(0,1,0)), (0.75,(1,1,0)), (1.0,(1,0,0))]
    for i in range(num):
        t = i / (num - 1)
        for j in range(len(stops)-1):
            if stops[j][0] <= t <= stops[j+1][0]:
                tl = (t - stops[j][0]) / (stops[j+1][0] - stops[j][0])
                c1, c2 = stops[j][1], stops[j+1][1]
                colors.append((c1[0]+(c2[0]-c1[0])*tl,
                               c1[1]+(c2[1]-c1[1])*tl,
                               c1[2]+(c2[2]-c1[2])*tl))
                break
    return colors


def value_to_color(value, min_val, max_val, colormap):
    if max_val <= min_val:
        return colormap[0]
    t = max(0.0, min(1.0, (value - min_val) / (max_val - min_val)))
    return colormap[int(t * (len(colormap) - 1))]


class WallThicknessAnalyzer:
    """壁厚分析器（三角化+射线求交法）"""

    def __init__(self, method=WallThicknessMethod.DISTANCE_FIELD):
        self.method = method
        self._colormap = create_rainbow_colormap(256)
        self._progress_callback = None

    def set_progress_callback(self, callback):
        self._progress_callback = callback

    def _report_progress(self, percent, message):
        if self._progress_callback:
            try:
                self._progress_callback(percent, message)
            except Exception:
                pass

    def analyze_shape(self, shape, min_thickness=1.0, max_thickness=50.0,
                      sample_density=3.0):
        """分析铸件壁厚

        使用表面三角化 + 沿法线射线求交法
        """
        try:
            from OCC.Core.TopExp import TopExp_Explorer
            from OCC.Core.TopAbs import TopAbs_FACE
            from OCC.Core.TopoDS import topods_Face

            result = WallThicknessResult()

            self._report_progress(5, "三角化表面...")

            verts, tris, tri_faces, face_tri_map = self._triangulate_fast(
                shape, sample_density
            )

            n_verts = len(verts)
            n_tris = len(tris)
            if n_verts < 10 or n_tris < 4:
                return result

            print(f"顶点数: {n_verts}, 三角面数: {n_tris}")

            self._report_progress(15, "建立空间索引...")

            cell_size = max(sample_density * 3, 2.0)
            tri_grid = self._build_tri_grid(verts, tris, cell_size)

            self._report_progress(20, "计算法线...")

            # 计算初始法线
            tri_normals, vert_normals = self._compute_normals(verts, tris)

            # 法线一致性检查：如果射线向外发射，应该能更快找到交点
            # 如果法线朝内，射线会进入模型内部走更远才相交
            self._report_progress(25, "检查法线方向...")

            test_count = min(50, n_verts)
            test_idx = np.random.choice(n_verts, test_count, replace=False)
            outward_hits = 0

            for vi in test_idx:
                p = verts[vi]
                nrm = vert_normals[vi]
                # 沿法线向外发射射线
                test_start = p + nrm * 1e-3
                t_out = self._ray_cast_nearest(
                    test_start, nrm, verts, tris, tri_grid, cell_size,
                    sample_density * 10, skip_tri=None, nrm=None
                )
                # 沿法线向内发射射线
                test_start_in = p - nrm * 1e-3
                t_in = self._ray_cast_nearest(
                    test_start_in, -nrm, verts, tris, tri_grid, cell_size,
                    sample_density * 10, skip_tri=None, nrm=None
                )
                if t_out > 0 and (t_in == 0 or t_out < t_in):
                    outward_hits += 1

            # 如果大部分测试显示法线朝外，说明初始法线方向正确
            if outward_hits > test_count * 0.6:
                print(f"法线方向检查通过 ({outward_hits}/{test_count})")
            else:
                # 法线方向可能不一致，翻转
                print(f"法线方向不一致 ({outward_hits}/{test_count})，进行修正...")
                vert_normals = -vert_normals
                tri_normals = -tri_normals

            self._report_progress(30, "准备采样...")

            self._report_progress(40, "计算壁厚...")

            sample_step = max(1, n_verts // 600)
            sample_idx = np.arange(0, n_verts, sample_step)
            n_sample = len(sample_idx)
            print(f"采样顶点: {n_sample}")

            sample_thick = np.zeros(n_sample)

            cone_dirs = self._generate_cone_directions(25)

            # 建立顶点到(面, 三角形)的映射
            vert_tri_map = {}
            for fi, tri_list in face_tri_map.items():
                for ti in tri_list:
                    for vi in tris[ti]:
                        if vi not in vert_tri_map:
                            vert_tri_map[vi] = []
                        vert_tri_map[vi].append(ti)

            for si in range(n_sample):
                if si % 100 == 0 and si > 0:
                    pct = 40 + int(45 * si / n_sample)
                    self._report_progress(pct, f"计算壁厚 {si}/{n_sample}")

                vi = sample_idx[si]
                p = verts[vi]
                nrm = vert_normals[vi]

                # 获取起始三角形索引
                start_tris = vert_tri_map.get(vi, [])
                start_tri = start_tris[0] if start_tris else None

                min_t = float('inf')

                for cone_dir in cone_dirs:
                    dir_vec = self._rotate_vector(cone_dir, nrm)

                    t = self._ray_cast_nearest(
                        p, dir_vec, verts, tris, tri_grid, cell_size,
                        max_thickness * 1.5, skip_tri=start_tri, nrm=nrm
                    )

                    if t > min_thickness * 0.3 and t < min_t:
                        min_t = t

                if min_t < max_thickness * 1.5:
                    sample_thick[si] = min_t

            valid_mask = sample_thick > min_thickness * 0.3
            if not np.any(valid_mask):
                print("没有有效壁厚数据")
                return result

            src_pts = verts[sample_idx[valid_mask]]
            src_vals = sample_thick[valid_mask]

            print(f"有效采样: {len(src_vals)}, 中位壁厚: {np.median(src_vals):.2f}mm")

            self._report_progress(85, "插值...")

            thick_all = self._interpolate_nearest(verts, src_pts, src_vals)

            self._report_progress(90, "面颜色映射...")

            face_colors = {}
            exp = TopExp_Explorer(shape, TopAbs_FACE)
            fi = 0
            all_ts = []
            all_pts = []

            while exp.More():
                face = topods_Face(exp.Current())
                if fi in face_tri_map:
                    face_verts = set()
                    for ti in face_tri_map[fi]:
                        for vi in tris[ti]:
                            face_verts.add(vi)

                    fv_list = list(face_verts)
                    fv_ts = thick_all[fv_list]
                    fv_valid = fv_ts > min_thickness * 0.3

                    if np.any(fv_valid):
                        med_t = float(np.median(fv_ts[fv_valid]))
                        if med_t > 0:
                            face_colors[fi] = value_to_color(
                                med_t, min_thickness, max_thickness, self._colormap
                            )
                        all_ts.extend(fv_ts[fv_valid].tolist())
                        for vi in fv_list:
                            if thick_all[vi] > min_thickness * 0.3:
                                all_pts.append(
                                    (float(verts[vi,0]), float(verts[vi,1]), float(verts[vi,2]))
                                )
                fi += 1
                exp.Next()

            self._report_progress(97, "统计...")

            if all_ts:
                t_arr = np.array(all_ts)
                result.sample_count = len(t_arr)
                result.thickness_values = t_arr.tolist()
                result.sample_points = all_pts
                result.face_colors = face_colors

                p5 = float(np.percentile(t_arr, 5))
                p95 = float(np.percentile(t_arr, 95))
                result.min_thickness = max(p5, min_thickness * 0.5)
                result.max_thickness = min(p95, max_thickness * 1.5)
                result.avg_thickness = float(np.mean(t_arr))
                result.median_thickness = float(np.median(t_arr))

            self._report_progress(100, "完成")
            return result

        except Exception as e:
            print(f"壁厚分析错误: {e}")
            import traceback
            traceback.print_exc()
            return WallThicknessResult()

    def _triangulate_fast(self, shape, density):
        """快速三角化"""
        from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_FACE
        from OCC.Core.TopoDS import topods_Face
        from OCC.Core.BRep import BRep_Tool
        from OCC.Core.TopLoc import TopLoc_Location

        mesher = BRepMesh_IncrementalMesh(shape, density, False, 0.5, True)
        mesher.Perform()

        vertices_dict = {}
        vertices_list = []
        all_tris = []
        tri_faces = []
        face_tri_map = {}

        exp = TopExp_Explorer(shape, TopAbs_FACE)
        fi = 0

        while exp.More():
            face = topods_Face(exp.Current())
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation(face, loc)

            face_tris = []

            if tri is not None and tri.NbNodes() > 0 and tri.NbTriangles() > 0:
                trsf = loc.Transformation()
                local_to_global = {}

                for i in range(1, tri.NbNodes() + 1):
                    pnt = tri.Node(i)
                    pnt.Transform(trsf)
                    x, y, z = round(pnt.X(), 4), round(pnt.Y(), 4), round(pnt.Z(), 4)
                    key = (x, y, z)
                    if key not in vertices_dict:
                        idx = len(vertices_list)
                        vertices_dict[key] = idx
                        vertices_list.append((x, y, z))
                    local_to_global[i] = vertices_dict[key]

                for i in range(1, tri.NbTriangles() + 1):
                    tri_obj = tri.Triangle(i)
                    n1, n2, n3 = tri_obj.Get()
                    g1 = local_to_global[n1]
                    g2 = local_to_global[n2]
                    g3 = local_to_global[n3]
                    tri_idx = len(all_tris)
                    all_tris.append((g1, g2, g3))
                    tri_faces.append(fi)
                    face_tris.append(tri_idx)

            face_tri_map[fi] = face_tris
            fi += 1
            exp.Next()

        verts_arr = np.array(vertices_list, dtype=np.float64)
        tris_arr = np.array(all_tris, dtype=np.int64)

        return verts_arr, tris_arr, tri_faces, face_tri_map

    def _compute_normals(self, verts, tris, init_normals=None):
        """计算三角面和顶点法线

        init_normals: 初始法线方向（用于确保一致性）
        """
        v0 = verts[tris[:, 0]]
        v1 = verts[tris[:, 1]]
        v2 = verts[tris[:, 2]]

        tri_normals = np.cross(v1 - v0, v2 - v0)
        norms = np.linalg.norm(tri_normals, axis=1)
        norms[norms < 1e-8] = 1.0
        tri_normals = tri_normals / norms[:, np.newaxis]

        vert_normals = np.zeros_like(verts)
        vert_count = np.zeros(len(verts))

        for ti in range(len(tris)):
            for vi in tris[ti]:
                vert_normals[vi] += tri_normals[ti]
                vert_count[vi] += 1

        vert_count[vert_count < 1] = 1
        vert_normals = vert_normals / vert_count[:, np.newaxis]
        vn_norms = np.linalg.norm(vert_normals, axis=1)
        vn_norms[vn_norms < 1e-8] = 1.0
        vert_normals = vert_normals / vn_norms[:, np.newaxis]

        # 确保法线方向一致性（指向外部）
        if init_normals is not None:
            dots = np.sum(vert_normals * init_normals, axis=1)
            flip_mask = dots < 0
            vert_normals[flip_mask] *= -1

        return tri_normals, vert_normals

    def _build_tri_grid(self, verts, tris, cell_size):
        """构建三角面空间网格"""
        grid = {}

        for ti in range(len(tris)):
            tv = verts[tris[ti]]
            min_c = np.floor(np.min(tv, axis=0) / cell_size).astype(int)
            max_c = np.floor(np.max(tv, axis=0) / cell_size).astype(int)

            for cx in range(min_c[0], max_c[0] + 1):
                for cy in range(min_c[1], max_c[1] + 1):
                    for cz in range(min_c[2], max_c[2] + 1):
                        key = (cx, cy, cz)
                        if key not in grid:
                            grid[key] = []
                        grid[key].append(ti)

        return grid

    def _ray_cast_nearest(self, origin, direction, verts, tris, tri_grid, cell_size, max_dist, skip_tri=None, nrm=None):
        """沿射线找最近的三角面交点（3D DDA遍历网格）

        返回最近交点距离，找不到返回0
        skip_tri: 要跳过的三角形索引（起始三角形）
        nrm: 起始点法线方向（用于判断射线是否在模型内部）
        """
        dir_norm = np.linalg.norm(direction)
        if dir_norm < 1e-8:
            return 0.0
        dir_norm = direction / dir_norm

        eps = 1e-4
        # 射线起点向内偏移（沿法线反方向）
        if nrm is not None:
            start = origin - nrm * eps
        else:
            start = origin + dir_norm * eps

        best_t = max_dist

        step = np.where(dir_norm > 0, 1, -1)
        step = step.astype(int)

        start_cell = np.floor(start / cell_size).astype(int)

        t_delta = np.abs(cell_size / np.where(np.abs(dir_norm) < 1e-12, 1e-12, dir_norm))

        next_boundary = (start_cell + np.where(step > 0, 1, 0)) * cell_size
        t_max = np.abs((next_boundary - start) / np.where(np.abs(dir_norm) < 1e-12, 1e-12, dir_norm))

        cx, cy, cz = start_cell[0], start_cell[1], start_cell[2]
        tx, ty, tz = t_max[0], t_max[1], t_max[2]
        dx, dy, dz = t_delta[0], t_delta[1], t_delta[2]
        sx, sy, sz = step[0], step[1], step[2]

        checked = set()
        max_steps = int(max_dist / cell_size * 3) + 10

        for _ in range(max_steps):
            key = (cx, cy, cz)
            if key in checked:
                break
            checked.add(key)

            if key in tri_grid:
                for ti in tri_grid[key]:
                    # 跳过起始三角形
                    if skip_tri is not None and ti == skip_tri:
                        continue

                    t0, t1, t2 = tris[ti]

                    t = self._intersect_triangle(
                        start, dir_norm,
                        verts[t0], verts[t1], verts[t2]
                    )
                    if t is not None and eps < t < best_t:
                        best_t = t

            if tx < ty and tx < tz:
                cx += sx
                tx += dx
                if tx > max_dist:
                    break
            elif ty < tz:
                cy += sy
                ty += dy
                if ty > max_dist:
                    break
            else:
                cz += sz
                tz += dz
                if tz > max_dist:
                    break

        if best_t < max_dist:
            return best_t
        return 0.0

    def _intersect_triangle(self, origin, direction, v0, v1, v2):
        """Möller-Trumbore射线-三角形相交算法

        返回交点距离t，无交点返回None
        """
        eps = 1e-8

        edge1 = v1 - v0
        edge2 = v2 - v0
        h = np.cross(direction, edge2)
        a = np.dot(edge1, h)

        if -eps < a < eps:
            return None

        f = 1.0 / a
        s = origin - v0
        u = f * np.dot(s, h)

        if u < 0.0 or u > 1.0:
            return None

        q = np.cross(s, edge1)
        v = f * np.dot(direction, q)

        if v < 0.0 or u + v > 1.0:
            return None

        t = f * np.dot(edge2, q)

        if t > eps:
            return t

        return None

    def _generate_cone_directions(self, n=25):
        """生成均匀分布的方向向量（球形均匀分布，覆盖完整球面）"""
        directions = []
        golden_angle = np.pi * (3 - np.sqrt(5))
        n_directions = n
        for i in range(n_directions):
            y = 1 - (i / (n_directions - 1)) * 2
            radius = np.sqrt(max(0, 1 - y * y))
            theta = golden_angle * i
            x = np.cos(theta) * radius
            z = np.sin(theta) * radius
            directions.append(np.array([x, y, z]))
        return np.array(directions)

    def _rotate_vector(self, vec, target_normal):
        """将vec从+Z轴旋转到target_normal方向"""
        z_axis = np.array([0.0, 1.0, 0.0])
        nrm = target_normal / np.linalg.norm(target_normal)

        dot = np.dot(z_axis, nrm)
        if dot > 0.9999:
            return vec
        if dot < -0.9999:
            return -vec

        cross = np.cross(z_axis, nrm)
        cross_norm = np.linalg.norm(cross)
        if cross_norm < 1e-12:
            return vec

        cross = cross / cross_norm
        angle = np.arccos(dot)

        kx, ky, kz = cross
        cos_a = np.cos(angle)
        sin_a = np.sin(angle)

        R = np.array([
            [cos_a + kx*kx*(1-cos_a), kx*ky*(1-cos_a) - kz*sin_a, kx*kz*(1-cos_a) + ky*sin_a],
            [ky*kx*(1-cos_a) + kz*sin_a, cos_a + ky*ky*(1-cos_a), ky*kz*(1-cos_a) - kx*sin_a],
            [kz*kx*(1-cos_a) - ky*sin_a, kz*ky*(1-cos_a) + kx*sin_a, cos_a + kz*kz*(1-cos_a)]
        ])

        return R @ vec

    def _interpolate_nearest(self, query_pts, source_pts, source_vals):
        """最近邻插值（空间网格加速）"""
        n_query = len(query_pts)
        result = np.zeros(n_query)

        bbox_size = np.max(source_pts, axis=0) - np.min(source_pts, axis=0)
        cell_size = max(np.max(bbox_size) / 30.0, 1.0)

        grid = {}
        for i in range(len(source_pts)):
            cx = int(source_pts[i, 0] / cell_size)
            cy = int(source_pts[i, 1] / cell_size)
            cz = int(source_pts[i, 2] / cell_size)
            key = (cx, cy, cz)
            if key not in grid:
                grid[key] = []
            grid[key].append(i)

        for i in range(n_query):
            cx = int(query_pts[i, 0] / cell_size)
            cy = int(query_pts[i, 1] / cell_size)
            cz = int(query_pts[i, 2] / cell_size)

            best_d = float('inf')
            best_v = 0.0

            for ddx in range(-2, 3):
                for ddy in range(-2, 3):
                    for ddz in range(-2, 3):
                        key = (cx + ddx, cy + ddy, cz + ddz)
                        if key not in grid:
                            continue
                        for si in grid[key]:
                            d = np.linalg.norm(query_pts[i] - source_pts[si])
                            if d < best_d:
                                best_d = d
                                best_v = source_vals[si]

            result[i] = best_v

        return result

    def get_color(self, value, min_val, max_val):
        return value_to_color(value, min_val, max_val, self._colormap)

    def get_colormap(self):
        return self._colormap
