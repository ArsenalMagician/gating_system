"""壁厚检查面板

使用滚球法测量壁厚，并使用颜色标尺可视化（类似UG）
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QTextEdit, QDoubleSpinBox, QFormLayout,
    QProgressBar, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt5.QtGui import QPainter, QColor, QFont, QLinearGradient, QBrush

from src.wall_thickness import (
    WallThicknessAnalyzer, WallThicknessResult,
    create_rainbow_colormap, value_to_color
)


class WallThicknessThread(QThread):
    """壁厚分析线程"""
    finished_signal = pyqtSignal(object)
    progress_signal = pyqtSignal(int, str)
    error_signal = pyqtSignal(str)

    def __init__(self, shape, min_thickness: float, max_thickness: float,
                 sample_density: float):
        super().__init__()
        self._shape = shape
        self._min_thickness = min_thickness
        self._max_thickness = max_thickness
        self._sample_density = sample_density

    def run(self):
        try:
            analyzer = WallThicknessAnalyzer()

            def progress_cb(percent, msg):
                self.progress_signal.emit(percent, msg)

            analyzer.set_progress_callback(progress_cb)

            result = analyzer.analyze_shape(
                self._shape,
                min_thickness=self._min_thickness,
                max_thickness=self._max_thickness,
                sample_density=self._sample_density
            )

            self.finished_signal.emit(result)

        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error_signal.emit(str(e))


class ColorScaleBar(QWidget):
    """颜色标尺控件（类似UG风格）

    垂直显示彩虹色条，两侧标注壁厚值
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._min_val = 0.0
        self._max_val = 10.0
        self._colormap = create_rainbow_colormap(256)
        self._num_ticks = 6
        self.setMinimumWidth(80)
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def set_range(self, min_val: float, max_val: float):
        """设置数值范围"""
        self._min_val = min_val
        self._max_val = max_val
        self.update()

    def set_colormap(self, colormap):
        """设置颜色映射表"""
        self._colormap = colormap
        self.update()

    def paintEvent(self, event):
        """绘制颜色标尺"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect()
        bar_width = 20
        bar_x = rect.left() + 5
        bar_top = rect.top() + 10
        bar_height = rect.height() - 20

        gradient = QLinearGradient(0, bar_top + bar_height, 0, bar_top)
        n = len(self._colormap)
        for i in range(n):
            t = i / (n - 1)
            c = self._colormap[i]
            qcolor = QColor(int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))
            gradient.setColorAt(t, qcolor)

        painter.setBrush(QBrush(gradient))
        painter.setPen(QColor(100, 100, 100))
        painter.drawRect(bar_x, bar_top, bar_width, bar_height)

        painter.setPen(QColor(50, 50, 50))
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)

        text_x = bar_x + bar_width + 8
        for i in range(self._num_ticks):
            t = i / (self._num_ticks - 1)
            y = bar_top + bar_height * (1 - t)
            val = self._min_val + (self._max_val - self._min_val) * t

            painter.drawLine(bar_x + bar_width, int(y),
                             bar_x + bar_width + 4, int(y))

            text = f"{val:.1f}"
            painter.drawText(text_x, int(y) + 3, text)

        unit_x = bar_x + bar_width + 8
        unit_y = bar_top - 2
        painter.drawText(unit_x, unit_y, "mm")

        title_font = QFont()
        title_font.setPointSize(9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(bar_x, bar_top - 5, "壁厚")

        painter.end()


class WallThicknessPanel(QWidget):
    """壁厚检查面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._result = None
        self._shape = None
        self._analysis_thread = None
        self._viewer = None
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        param_group = QGroupBox("分析参数")
        param_layout = QFormLayout(param_group)

        self._min_thickness_spin = QDoubleSpinBox()
        self._min_thickness_spin.setRange(0.1, 100.0)
        self._min_thickness_spin.setValue(1.0)
        self._min_thickness_spin.setSingleStep(0.5)
        self._min_thickness_spin.setSuffix(" mm")
        param_layout.addRow("最小壁厚:", self._min_thickness_spin)

        self._max_thickness_spin = QDoubleSpinBox()
        self._max_thickness_spin.setRange(1.0, 500.0)
        self._max_thickness_spin.setValue(50.0)
        self._max_thickness_spin.setSingleStep(5.0)
        self._max_thickness_spin.setSuffix(" mm")
        param_layout.addRow("最大壁厚:", self._max_thickness_spin)

        self._sample_density_spin = QDoubleSpinBox()
        self._sample_density_spin.setRange(0.5, 20.0)
        self._sample_density_spin.setValue(3.0)
        self._sample_density_spin.setSingleStep(0.5)
        self._sample_density_spin.setSuffix(" mm")
        param_layout.addRow("采样间距:", self._sample_density_spin)

        self._analyze_btn = QPushButton("开始壁厚分析")
        self._analyze_btn.clicked.connect(self._on_analyze_clicked)
        param_layout.addRow(self._analyze_btn)

        self._reset_btn = QPushButton("恢复原始显示")
        self._reset_btn.clicked.connect(self._on_reset_clicked)
        param_layout.addRow(self._reset_btn)

        left_layout.addWidget(param_group)

        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        self._progress_bar.setFormat("%p% - %v")
        left_layout.addWidget(self._progress_bar)

        self._status_label = QLabel("等待分析...")
        self._status_label.setStyleSheet("color: #666;")
        left_layout.addWidget(self._status_label)

        result_group = QGroupBox("分析结果")
        result_layout = QVBoxLayout(result_group)
        self._result_text = QTextEdit()
        self._result_text.setReadOnly(True)
        self._result_text.setPlaceholderText("壁厚分析结果将显示在这里...")
        result_layout.addWidget(self._result_text)
        left_layout.addWidget(result_group, stretch=1)

        main_layout.addWidget(left_widget, stretch=1)

        separator = QFrame()
        separator.setFrameShape(QFrame.VLine)
        separator.setFrameShadow(QFrame.Sunken)
        main_layout.addWidget(separator)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        color_group = QGroupBox("颜色标尺")
        color_layout = QVBoxLayout(color_group)
        self._color_scale = ColorScaleBar()
        color_layout.addWidget(self._color_scale)
        right_layout.addWidget(color_group)

        right_layout.addStretch()

        main_layout.addWidget(right_widget)

        self.setLayout(main_layout)

    def set_shape(self, shape):
        """设置模型形状"""
        self._shape = shape
        self._result = None
        self._result_text.clear()
        self._status_label.setText("已加载模型，可开始壁厚分析")
        self._analyze_btn.setEnabled(True)

    def set_viewer(self, viewer):
        """设置3D查看器引用"""
        self._viewer = viewer

    def _on_analyze_clicked(self):
        """开始壁厚分析"""
        if self._shape is None:
            self._status_label.setText("请先导入STEP模型")
            return

        if self._analysis_thread and self._analysis_thread.isRunning():
            return

        min_t = self._min_thickness_spin.value()
        max_t = self._max_thickness_spin.value()
        density = self._sample_density_spin.value()

        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        self._analyze_btn.setEnabled(False)
        self._status_label.setText("正在进行壁厚分析...")
        self._result_text.clear()

        self._analysis_thread = WallThicknessThread(
            self._shape, min_t, max_t, density
        )
        self._analysis_thread.finished_signal.connect(self._on_analysis_finished)
        self._analysis_thread.progress_signal.connect(self._on_progress)
        self._analysis_thread.error_signal.connect(self._on_analysis_error)
        self._analysis_thread.start()

    def _on_progress(self, value: int, message: str):
        """进度更新"""
        self._progress_bar.setValue(value)
        self._status_label.setText(message)

    def _on_analysis_finished(self, result: WallThicknessResult):
        """分析完成"""
        self._result = result
        self._progress_bar.setVisible(False)
        self._analyze_btn.setEnabled(True)

        if result.sample_count == 0:
            self._status_label.setText("未检测到壁厚数据")
            return

        # 自动设置壁厚上下限（基于分析结果）
        if result.min_thickness > 0 and result.max_thickness > result.min_thickness:
            self._min_thickness_spin.setValue(max(0.1, result.min_thickness * 0.8))
            self._max_thickness_spin.setValue(result.max_thickness * 1.2)

        self._status_label.setText(
            f"分析完成 - 采样点: {result.sample_count}"
        )

        self._color_scale.set_range(result.min_thickness, result.max_thickness)

        text = f"""
═══════════════════════════
  壁厚分析结果
═══════════════════════════

采样点数: {result.sample_count}

───────────────────────────
  统计数据
───────────────────────────
最小壁厚: {result.min_thickness:.3f} mm
最大壁厚: {result.max_thickness:.3f} mm
平均壁厚: {result.avg_thickness:.3f} mm
中位壁厚: {result.median_thickness:.3f} mm

───────────────────────────
  颜色说明
───────────────────────────
红色 → 壁厚较大
黄色 → 壁厚中等
绿色 → 壁厚较小
青色 → 壁厚很小
蓝色 → 壁厚最小

壁厚越大，冷却越慢，
越容易产生缩孔、缩松缺陷。
"""
        self._result_text.setText(text.strip())

        if self._viewer and hasattr(self._viewer, 'display_wall_thickness'):
            self._viewer.display_wall_thickness(result, show_color_bar=False)

    def _on_analysis_error(self, error_msg: str):
        """分析错误"""
        self._progress_bar.setVisible(False)
        self._analyze_btn.setEnabled(True)
        self._status_label.setText(f"分析失败: {error_msg}")

    def _on_reset_clicked(self):
        """恢复原始显示"""
        if self._viewer and hasattr(self._viewer, 'reset_display'):
            self._viewer.reset_display()
        self._status_label.setText("已恢复原始显示")

    def get_result(self) -> WallThicknessResult:
        """获取分析结果"""
        return self._result
