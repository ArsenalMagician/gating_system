"""3D模型查看器模块

基于PyQt5和pythonocc实现的交互式3D查看器
使用qtViewer3d类确保鼠标交互正常工作
"""

from typing import Optional, List, Tuple
from dataclasses import dataclass

try:
    from OCC.Display.backend import load_backend, get_qt_modules
    load_backend("pyqt5")
    QtCore, QtGui, QtWidgets, QtOpenGL = get_qt_modules()
    from OCC.Display.qtDisplay import qtViewer3d
    from OCC.Display.OCCViewer import Viewer3d
    from OCC.Core.Quantity import Quantity_Color, Quantity_TypeOfColor
    from OCC.Core.Bnd import Bnd_Box
    from OCC.Core.BRepBndLib import brepbndlib_AddClose
    from OCC.Core.TopAbs import TopAbs_FACE
    from OCC.Core.TopExp import TopExp_Explorer
    from OCC.Core.TopoDS import TopoDS_Shape, topods_Face
    from OCC.Core.AIS import AIS_Shape
    PYTHONOCC_AVAILABLE = True
except ImportError:
    PYTHONOCC_AVAILABLE = False


class CustomViewer3d(qtViewer3d if PYTHONOCC_AVAILABLE else object):
    """自定义3D查看器，UG/NX风格鼠标交互

    鼠标操作（UG风格）：
    - 左键点击：选择
    - 中键拖拽：旋转
    - 右键拖拽：平移
    - 滚轮：缩放
    - Shift+左键拖拽：框选
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pan_mode = False
        self._rotate_mode = False
        self._zoom_mode = False

    def mousePressEvent(self, event):
        self.setFocus()
        ev = event.pos()
        self.dragStartPosX = ev.x()
        self.dragStartPosY = ev.y()

        if event.button() == QtCore.Qt.MouseButton.MiddleButton:
            self._rotate_mode = True
            self._display.StartRotation(self.dragStartPosX, self.dragStartPosY)
            self.cursor = "rotate"
        elif event.button() == QtCore.Qt.MouseButton.RightButton:
            self._pan_mode = True
            self.cursor = "pan"
        elif event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.cursor = "arrow"

    def mouseReleaseEvent(self, event):
        pt = event.pos()
        modifiers = event.modifiers()

        if event.button() == QtCore.Qt.MouseButton.MiddleButton:
            self._rotate_mode = False
        elif event.button() == QtCore.Qt.MouseButton.RightButton:
            self._pan_mode = False
            if self._zoom_area:
                [Xmin, Ymin, dx, dy] = self._drawbox
                self._display.ZoomArea(Xmin, Ymin, Xmin + dx, Ymin + dy)
                self._zoom_area = False
        elif event.button() == QtCore.Qt.MouseButton.LeftButton:
            if self._select_area:
                [Xmin, Ymin, dx, dy] = self._drawbox
                self._display.SelectArea(Xmin, Ymin, Xmin + dx, Ymin + dy)
                self._select_area = False
            elif modifiers == QtCore.Qt.Modifier.SHIFT:
                self._display.ShiftSelect(pt.x(), pt.y())
            else:
                dx = pt.x() - self.dragStartPosX
                dy = pt.y() - self.dragStartPosY
                if abs(dx) < 3 and abs(dy) < 3:
                    self._display.Select(pt.x(), pt.y())
                    if self._display.selected_shapes is not None:
                        self.sig_topods_selected.emit(self._display.selected_shapes)

        self.cursor = "arrow"

    def DrawBox(self, event):
        tolerance = 2
        pt = event.pos()
        dx = pt.x() - self.dragStartPosX
        dy = pt.y() - self.dragStartPosY
        if abs(dx) <= tolerance and abs(dy) <= tolerance:
            return
        self._drawbox = [self.dragStartPosX, self.dragStartPosY, dx, dy]

    def mouseMoveEvent(self, evt):
        pt = evt.pos()
        buttons = evt.buttons()
        modifiers = evt.modifiers()

        if self._rotate_mode and buttons == QtCore.Qt.MouseButton.MiddleButton:
            self.cursor = "rotate"
            self._display.Rotation(pt.x(), pt.y())
            self._drawbox = False
        elif self._pan_mode and buttons == QtCore.Qt.MouseButton.RightButton:
            dx = pt.x() - self.dragStartPosX
            dy = pt.y() - self.dragStartPosY
            self.dragStartPosX = pt.x()
            self.dragStartPosY = pt.y()
            self.cursor = "pan"
            self._display.Pan(dx, -dy)
            self._drawbox = False
        elif buttons == QtCore.Qt.MouseButton.LeftButton and modifiers == QtCore.Qt.Modifier.SHIFT:
            self._select_area = True
            self.DrawBox(evt)
            self.update()
        else:
            self._drawbox = False
            self._display.MoveTo(pt.x(), pt.y())
            if not self._rotate_mode and not self._pan_mode:
                self.cursor = "arrow"


@dataclass
class ViewerSettings:
    """查看器设置"""
    background_color = (0.9, 0.9, 0.9)
    shape_color = (0.7, 0.7, 0.75)
    display_mode = 'shaded'


class Model3DViewer(QtWidgets.QWidget):
    """3D模型查看器控件"""

    model_loaded = QtCore.pyqtSignal(str)
    model_unloaded = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._shape = None
        self._import_result = None
        self._viewer3d = None
        self._canva = None
        self.settings = ViewerSettings()

        if not PYTHONOCC_AVAILABLE:
            self._init_fallback_ui()
        else:
            self._init_viewer_ui()

    def _init_fallback_ui(self):
        """初始化备用UI（无pythonocc时）"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel("pythonocc 未安装，无法显示3D模型"))
        layout.addWidget(QtWidgets.QLabel("请运行: conda install -c conda-forge pythonocc-core"))
        self.setLayout(layout)

    def _init_viewer_ui(self):
        """初始化3D查看器UI"""
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self._canva = CustomViewer3d(self)
        main_layout.addWidget(self._canva, stretch=1)

        self.setLayout(main_layout)

    def _create_3d_viewer(self):
        """创建3D查看器"""
        if self._viewer3d is not None:
            return

        try:
            self._canva.InitDriver()

            bg_color = self.settings.background_color
            self._canva._display.set_bg_gradient_color(
                Quantity_Color(bg_color[0], bg_color[1], bg_color[2], Quantity_TypeOfColor.Quantity_TOC_RGB),
                Quantity_Color(bg_color[0]*0.8, bg_color[1]*0.8, bg_color[2]*0.8, Quantity_TypeOfColor.Quantity_TOC_RGB),
            )

            self._canva._display.display_triedron()
            self._canva._display.View_Iso()

            self._viewer3d = self._canva._display

        except Exception as e:
            self._viewer3d = None
            QtWidgets.QMessageBox.warning(self, "警告", f"创建3D视图失败: {str(e)}")

    def _on_import_clicked(self):
        """处理导入按钮点击"""
        self._create_3d_viewer()

        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "选择STEP文件",
            "",
            "STEP文件 (*.step *.stp);;所有文件 (*.*)"
        )

        if file_path:
            self.load_step_file(file_path)

    def _on_reset_view(self):
        """重置视图"""
        if self._viewer3d and self._shape:
            self._viewer3d.View_Iso()
            self._viewer3d.FitAll()

    def _set_display_mode(self, mode: str):
        """设置显示模式"""
        if not self._viewer3d or not self._shape:
            return

        self.settings.display_mode = mode

        if mode == 'shaded':
            self._viewer3d.SetModeShaded()
        elif mode == 'wireframe':
            self._viewer3d.SetModeWireFrame()
        elif mode == 'shaded_wire':
            self._viewer3d.SetModeShaded()

        self._viewer3d.Repaint()

    def display_wall_thickness(self, thickness_result, show_color_bar: bool = True):
        """显示壁厚着色

        Args:
            thickness_result: WallThicknessResult对象
            show_color_bar: 是否显示颜色标尺
        """
        if not self._viewer3d or not self._shape:
            return

        try:
            self._viewer3d.EraseAll()

            face_colors = thickness_result.face_colors
            colored_count = 0
            total_count = 0

            explorer = TopExp_Explorer(self._shape, TopAbs_FACE)
            fi = 0
            while explorer.More():
                face = topods_Face(explorer.Current())
                total_count += 1

                try:
                    ais_face = AIS_Shape(face)

                    if fi in face_colors:
                        color = face_colors[fi]
                        qcolor = Quantity_Color(
                            color[0], color[1], color[2],
                            Quantity_TypeOfColor.Quantity_TOC_RGB
                        )
                        ais_face.SetColor(qcolor)
                        colored_count += 1

                    self._viewer3d.DisplayShape(ais_face, update=False)
                except Exception:
                    try:
                        self._viewer3d.DisplayShape(face, update=False)
                    except Exception:
                        pass

                fi += 1
                explorer.Next()

            print(f"壁厚着色: {colored_count}/{total_count} 个面已着色")
            self._viewer3d.FitAll()

        except Exception as e:
            print(f"壁厚可视化错误: {e}")
            import traceback
            traceback.print_exc()

    def _get_face_avg_thickness(self, face, sample_points, thickness_values) -> float:
        """计算面的平均壁厚"""
        try:
            from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
            from OCC.Core.GeomLProp import GeomLProp_SLProps
            from OCC.Core.gp import gp_Pnt

            surf = BRepAdaptor_Surface(face)
            um = (surf.FirstParameter() + surf.LastParameter()) / 2
            vm = (surf.FirstVParameter() + surf.LastVParameter()) / 2

            props = GeomLProp_SLProps(surf.Surface(), um, vm, 1, 1e-6)
            pnt = props.Value()

            px, py, pz = pnt.X(), pnt.Y(), pnt.Z()

            nearest_dist = float('inf')
            nearest_thickness = 0.0

            for i, sp in enumerate(sample_points):
                dx = sp[0] - px
                dy = sp[1] - py
                dz = sp[2] - pz
                dist = dx * dx + dy * dy + dz * dz

                if dist < nearest_dist:
                    nearest_dist = dist
                    nearest_thickness = thickness_values[i]

            return nearest_thickness

        except Exception:
            return 0.0

    def _show_color_bar(self, min_val: float, max_val: float, colormap):
        """显示颜色标尺（在3D视图右侧）"""
        pass

    def reset_display(self):
        """重置显示为原始模型"""
        if not self._viewer3d or not self._shape:
            return

        self._viewer3d.EraseAll()
        self._viewer3d.DisplayShape(self._shape, update=True)
        self._viewer3d.FitAll()

    def load_step_file(self, file_path: str) -> bool:
        """加载STEP文件"""
        if not PYTHONOCC_AVAILABLE:
            QtWidgets.QMessageBox.warning(self, "错误", "pythonocc库未安装，无法加载模型")
            return False

        try:
            from src.step_importer import import_step_file

            result = import_step_file(file_path)
            if not result.success:
                QtWidgets.QMessageBox.warning(self, "导入失败", result.error_message)
                return False

            self._shape = result.shape
            self._import_result = result

            self._create_3d_viewer()

            self._viewer3d.EraseAll()
            self._viewer3d.DisplayShape(self._shape, update=True)
            self._viewer3d.FitAll()

            self.model_loaded.emit(file_path)

            return True

        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"加载失败: {str(e)}")
            return False

    def set_shape(self, shape: "TopoDS_Shape"):
        """直接设置TopoDS_Shape对象"""
        if not PYTHONOCC_AVAILABLE:
            return

        self._shape = shape
        self._create_3d_viewer()

        from src.step_importer import StepImporter
        importer = StepImporter()

        bbox = importer._compute_bounding_box(shape)
        volume = importer._compute_volume(shape)
        surface_area = importer._compute_surface_area(shape)

        import_result = type('obj', (object,), {
            'success': True,
            'bounding_box': bbox,
            'volume': volume,
            'surface_area': surface_area,
            'face_count': importer._count_faces(shape)
        })()

        self._viewer3d.EraseAll()
        self._viewer3d.DisplayShape(self._shape, update=True)
        self._viewer3d.FitAll()

        self._import_result = import_result
        self.model_loaded.emit("")

    def get_context(self):
        """获取交互上下文"""
        if self._viewer3d:
            return self._viewer3d.GetContext()
        return None

    def showEvent(self, event):
        """显示事件"""
        super().showEvent(event)
        if PYTHONOCC_AVAILABLE:
            self._create_3d_viewer()

    def closeEvent(self, event):
        """关闭事件"""
        if self._viewer3d:
            self._viewer3d.EraseAll()
        super().closeEvent(event)
