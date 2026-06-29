"""主窗口模块

浇注系统设计软件主窗口 - Ribbon风格
"""

import sys
from typing import Optional

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QMenu, QAction, QFileDialog, QMessageBox,
    QDockWidget, QTextEdit, QLabel, QStatusBar, QToolBar
)
from PyQt5.QtCore import Qt, pyqtSlot
from PyQt5.QtGui import QIcon, QKeySequence

from ui.ribbon_bar import RibbonBar, RibbonTab, RibbonGroup, create_ribbon_button


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        self.setWindowTitle("浇注系统设计软件")
        self.setMinimumSize(1200, 800)

        self._create_title_bar()
        self._create_menu_bar()
        self._create_ribbon()
        self._create_3d_viewer()
        self._create_properties_panel()
        self._create_status_bar()
        self._connect_signals()

    def _create_title_bar(self):
        """创建标题栏区域（模拟Office风格）"""
        pass

    def _create_menu_bar(self):
        """创建菜单栏"""
        menubar = self.menuBar()
        menubar.setObjectName("ribbonMenuBar")

        file_menu = menubar.addMenu("文件")

        import_step_action = QAction("导入STEP模型...", self)
        import_step_action.setShortcut(QKeySequence("Ctrl+O"))
        import_step_action.triggered.connect(self._on_import_step)
        file_menu.addAction(import_step_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("帮助")
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _create_ribbon(self):
        """创建Ribbon功能区"""
        ribbon_widget = QWidget()
        ribbon_widget.setObjectName("ribbonWidget")
        ribbon_layout = QVBoxLayout(ribbon_widget)
        ribbon_layout.setContentsMargins(0, 0, 0, 0)
        ribbon_layout.setSpacing(0)

        self._ribbon_bar = RibbonBar()
        self._ribbon_bar.setObjectName("mainRibbonBar")
        ribbon_layout.addWidget(self._ribbon_bar)

        self._create_home_tab()
        self._create_view_tab()

        self.addToolBar(Qt.TopToolBarArea, self._create_toolbar_from_widget(ribbon_widget))

    def _create_home_tab(self):
        """创建'开始'选项卡"""
        tab = RibbonTab()

        file_group = RibbonGroup("文件")
        import_btn = create_ribbon_button("导入\nSTEP", callback=self._on_import_step)
        import_btn.setObjectName("ribbonActionButton")
        file_group.add_widget(import_btn)
        tab.add_group(file_group)

        view_group = RibbonGroup("视图")
        reset_btn = create_ribbon_button("重置\n视角", callback=self._on_reset_view)
        view_group.add_widget(reset_btn)
        tab.add_group(view_group)

        display_group = RibbonGroup("显示模式")
        shaded_btn = create_ribbon_button("着色", callback=lambda: self._set_display_mode('shaded'))
        shaded_btn.setObjectName("ribbonActionButton")
        display_group.add_widget(shaded_btn)

        wireframe_btn = create_ribbon_button("线框", callback=lambda: self._set_display_mode('wireframe'))
        wireframe_btn.setObjectName("ribbonActionButton")
        display_group.add_widget(wireframe_btn)

        both_btn = create_ribbon_button("着色\n+线框", callback=lambda: self._set_display_mode('shaded_wire'))
        both_btn.setObjectName("ribbonActionButton")
        display_group.add_widget(both_btn)
        tab.add_group(display_group)

        self._ribbon_bar.add_tab("开始", tab)

    def _create_view_tab(self):
        """创建'视图'选项卡"""
        tab = RibbonTab()

        view_group = RibbonGroup("视角")
        iso_btn = create_ribbon_button("等轴测", callback=self._on_reset_view)
        view_group.add_widget(iso_btn)
        tab.add_group(view_group)

        self._ribbon_bar.add_tab("视图", tab)

    def _create_toolbar_from_widget(self, widget: QWidget) -> QToolBar:
        """将widget封装为toolbar"""
        toolbar = QToolBar("Ribbon")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.addWidget(widget)
        toolbar.setObjectName("ribbonToolBar")
        return toolbar

    def _create_3d_viewer(self):
        """创建3D查看器"""
        from ui.model_viewer import Model3DViewer

        self._3d_viewer = Model3DViewer()
        self.setCentralWidget(self._3d_viewer)

    def _create_properties_panel(self):
        """创建属性面板（标签页：模型属性 + 热节模数 + 热节识别 + 壁厚检查）"""
        self._properties_dock = QDockWidget("模型信息", self)
        self._properties_dock.setAllowedAreas(Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)

        from PyQt5.QtWidgets import QTabWidget
        from ui.modulus_panel import ModulusCalcPanel
        from ui.hot_spot_panel import HotSpotPanel
        from ui.wall_thickness_panel import WallThicknessPanel

        tab_widget = QTabWidget()

        prop_widget = QWidget()
        prop_layout = QVBoxLayout(prop_widget)
        self._properties_text = QTextEdit()
        self._properties_text.setReadOnly(True)
        self._properties_text.setPlaceholderText("加载模型后显示属性信息...")
        prop_layout.addWidget(self._properties_text)
        tab_widget.addTab(prop_widget, "模型属性")

        self._modulus_panel = ModulusCalcPanel()
        tab_widget.addTab(self._modulus_panel, "热节模数")

        self._hot_spot_panel = HotSpotPanel()
        tab_widget.addTab(self._hot_spot_panel, "热节识别")

        self._wall_thickness_panel = WallThicknessPanel()
        tab_widget.addTab(self._wall_thickness_panel, "壁厚检查")

        self._properties_dock.setWidget(tab_widget)
        self.addDockWidget(Qt.RightDockWidgetArea, self._properties_dock)

    def _create_status_bar(self):
        """创建状态栏"""
        self._status_label = QLabel("就绪")
        self._progress_label = QLabel("")
        statusbar = QStatusBar()
        statusbar.addWidget(self._status_label, 1)
        statusbar.addWidget(self._progress_label)
        self.setStatusBar(statusbar)

    def _connect_signals(self):
        """连接信号"""
        if hasattr(self._3d_viewer, 'model_loaded'):
            self._3d_viewer.model_loaded.connect(self._on_model_loaded)
            self._3d_viewer.model_unloaded.connect(self._on_model_unloaded)

    @pyqtSlot(str)
    def _on_model_loaded(self, file_path: str):
        """模型加载处理"""
        self._status_label.setText(f"已加载: {file_path}")

        viewer = self._3d_viewer
        if hasattr(viewer, '_import_result') and viewer._import_result:
            result = viewer._import_result
            bbox = result.bounding_box
            info = f"""文件: {file_path}

边界框:
  X: {bbox[0]:.2f} ~ {bbox[3]:.2f} (宽度: {bbox[3] - bbox[0]:.2f})
  Y: {bbox[1]:.2f} ~ {bbox[4]:.2f} (深度: {bbox[4] - bbox[1]:.2f})
  Z: {bbox[2]:.2f} ~ {bbox[5]:.2f} (高度: {bbox[5] - bbox[2]:.2f})

体积: {result.volume:.2f}
表面积: {result.surface_area:.2f}
面数量: {result.face_count}
"""
            self._properties_text.setPlainText(info)

            if hasattr(self, '_modulus_panel'):
                from src.hot_spot_modulus import ModulusUnit
                self._modulus_panel.set_from_step_model(
                    result.volume, result.surface_area, ModulusUnit.MM
                )

            if hasattr(self, '_hot_spot_panel') and hasattr(viewer, '_shape') and viewer._shape:
                self._hot_spot_panel.set_shape(viewer._shape)

            if hasattr(self, '_wall_thickness_panel') and hasattr(viewer, '_shape') and viewer._shape:
                self._wall_thickness_panel.set_shape(viewer._shape)
                self._wall_thickness_panel.set_viewer(viewer)

    @pyqtSlot()
    def _on_model_unloaded(self):
        """模型卸载处理"""
        self._status_label.setText("就绪")
        self._properties_text.clear()

    def _on_import_step(self):
        """处理导入STEP"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择STEP文件",
            "",
            "STEP文件 (*.step *.stp);;所有文件 (*.*)"
        )

        if file_path:
            self._3d_viewer.load_step_file(file_path)

    def _on_reset_view(self):
        """重置视角"""
        if hasattr(self._3d_viewer, '_on_reset_view'):
            self._3d_viewer._on_reset_view()

    def _set_display_mode(self, mode: str):
        """设置显示模式"""
        if hasattr(self._3d_viewer, '_set_display_mode'):
            self._3d_viewer._set_display_mode(mode)

    def _on_toggle_wireframe(self, checked: bool = None):
        """切换线框模式"""
        if hasattr(self._3d_viewer, '_on_toggle_wireframe'):
            self._3d_viewer._on_toggle_wireframe()

    def _on_about(self):
        """关于对话框"""
        QMessageBox.about(
            self,
            "关于",
            "浇注系统设计软件 v0.1\n\n"
            "用于设计和分析浇注系统的专业工具\n\n"
            "支持STEP模型导入和3D可视化"
        )

    def load_step_file(self, file_path: str) -> bool:
        """加载STEP文件

        Args:
            file_path: 文件路径

        Returns:
            是否成功
        """
        return self._3d_viewer.load_step_file(file_path)


def main():
    """主函数"""
    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
