"""热节识别面板

显示热节识别结果和局部热节模数
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QGroupBox, QTextEdit, QDoubleSpinBox, QSpinBox,
    QFormLayout, QProgressBar, QListWidget, QListWidgetItem,
    QSplitter
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal

from src.hot_spot_detection import HotSpotDetector, HotSpotDetectionResult, HotSpotRegion


class HotSpotDetectionThread(QThread):
    """热节检测线程"""
    finished_signal = pyqtSignal(object)
    progress_signal = pyqtSignal(int, str)
    error_signal = pyqtSignal(str)

    def __init__(self, shape, voxel_size: float, num_spots: int):
        super().__init__()
        self._shape = shape
        self._voxel_size = voxel_size
        self._num_spots = num_spots

    def run(self):
        try:
            self.progress_signal.emit(10, "初始化体素化...")

            detector = HotSpotDetector(voxel_size=self._voxel_size)

            self.progress_signal.emit(30, "体素化模型...")

            result = detector.detect_from_shape(
                self._shape,
                num_hot_spots=self._num_spots
            )

            self.progress_signal.emit(100, "完成")
            self.finished_signal.emit(result)

        except Exception as e:
            self.error_signal.emit(str(e))


class HotSpotPanel(QWidget):
    """热节识别面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._result = None
        self._shape = None
        self._detection_thread = None
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)

        param_group = QGroupBox("检测参数")
        param_layout = QFormLayout(param_group)

        self._voxel_size_spin = QDoubleSpinBox()
        self._voxel_size_spin.setRange(0.5, 20.0)
        self._voxel_size_spin.setValue(3.0)
        self._voxel_size_spin.setSingleStep(0.5)
        self._voxel_size_spin.setSuffix(" mm")
        param_layout.addRow("体素大小:", self._voxel_size_spin)

        self._num_spots_spin = QSpinBox()
        self._num_spots_spin.setRange(1, 20)
        self._num_spots_spin.setValue(5)
        param_layout.addRow("最大热节数:", self._num_spots_spin)

        self._detect_btn = QPushButton("识别热节")
        self._detect_btn.clicked.connect(self._on_detect_clicked)
        param_layout.addRow(self._detect_btn)

        main_layout.addWidget(param_group)

        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        self._progress_bar.setFormat("%p% - %v")
        main_layout.addWidget(self._progress_bar)

        self._status_label = QLabel("等待检测...")
        self._status_label.setStyleSheet("color: #666;")
        main_layout.addWidget(self._status_label)

        splitter = QSplitter(Qt.Vertical)

        list_group = QGroupBox("热节列表（按大小排序）")
        list_layout = QVBoxLayout(list_group)
        self._hot_spot_list = QListWidget()
        self._hot_spot_list.itemClicked.connect(self._on_hot_spot_selected)
        list_layout.addWidget(self._hot_spot_list)
        splitter.addWidget(list_group)

        detail_group = QGroupBox("热节详情")
        detail_layout = QVBoxLayout(detail_group)
        self._detail_text = QTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setPlaceholderText("选择一个热节查看详情...")
        detail_layout.addWidget(self._detail_text)
        splitter.addWidget(detail_group)

        splitter.setSizes([150, 200])
        main_layout.addWidget(splitter, stretch=1)

        self.setLayout(main_layout)

    def set_shape(self, shape):
        """设置模型形状"""
        self._shape = shape
        self._result = None
        self._hot_spot_list.clear()
        self._detail_text.clear()
        self._status_label.setText("已加载模型，可开始检测热节")
        self._detect_btn.setEnabled(True)

    def _on_detect_clicked(self):
        """开始检测热节"""
        if self._shape is None:
            self._status_label.setText("请先导入STEP模型")
            return

        if self._detection_thread and self._detection_thread.isRunning():
            return

        voxel_size = self._voxel_size_spin.value()
        num_spots = self._num_spots_spin.value()

        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        self._detect_btn.setEnabled(False)
        self._status_label.setText("正在检测热节...")
        self._hot_spot_list.clear()
        self._detail_text.clear()

        self._detection_thread = HotSpotDetectionThread(
            self._shape, voxel_size, num_spots
        )
        self._detection_thread.finished_signal.connect(self._on_detection_finished)
        self._detection_thread.progress_signal.connect(self._on_progress)
        self._detection_thread.error_signal.connect(self._on_detection_error)
        self._detection_thread.start()

    def _on_progress(self, value: int, message: str):
        """进度更新"""
        self._progress_bar.setValue(value)
        self._status_label.setText(message)

    def _on_detection_finished(self, result: HotSpotDetectionResult):
        """检测完成"""
        self._result = result
        self._progress_bar.setVisible(False)
        self._detect_btn.setEnabled(True)

        if result.num_hot_spots == 0:
            self._status_label.setText("未检测到明显热节")
            return

        self._status_label.setText(
            f"检测到 {result.num_hot_spots} 个热节 "
            f"(最大热节半径: {result.max_distance:.2f} mm)"
        )

        self._hot_spot_list.clear()
        for i, spot in enumerate(result.hot_spots):
            item_text = (
                f"#{spot.rank}  模数: {spot.local_modulus:.2f} mm  "
                f"半径: {spot.max_radius:.2f} mm"
            )
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, spot)
            self._hot_spot_list.addItem(item)

        if self._hot_spot_list.count() > 0:
            self._hot_spot_list.setCurrentRow(0)

    def _on_detection_error(self, error_msg: str):
        """检测错误"""
        self._progress_bar.setVisible(False)
        self._detect_btn.setEnabled(True)
        self._status_label.setText(f"检测失败: {error_msg}")

    def _on_hot_spot_selected(self, item: QListWidgetItem):
        """热节被选中"""
        spot = item.data(Qt.UserRole)
        if spot:
            self._display_hot_spot_detail(spot)

    def _display_hot_spot_detail(self, spot: HotSpotRegion):
        """显示热节详情"""
        type_names = {
            "internal": "内部热节",
            "surface": "表面热节",
            "edge": "棱边热节",
            "corner": "角部热节"
        }
        type_name = type_names.get(spot.spot_type.value, "未知")

        text = f"""
═══════════════════════════
  热节 #{spot.rank} - {type_name}
═══════════════════════════

位置:
  X = {spot.center[0]:.2f} mm
  Y = {spot.center[1]:.2f} mm
  Z = {spot.center[2]:.2f} mm

几何参数:
  最大内切球半径 = {spot.max_radius:.3f} mm
  热节体积 ≈ {spot.volume:.2f} mm³
  体素数量 = {spot.voxel_count}

───────────────────────────
  热节模数
───────────────────────────
  M = {spot.local_modulus:.4f} mm

───────────────────────────
  说明
───────────────────────────
热节模数越大，冷却越慢，
越容易产生缩孔、缩松缺陷。

局部模数基于内切球半径估算:
  M ≈ R / 2
"""
        self._detail_text.setText(text.strip())

    def get_result(self) -> HotSpotDetectionResult:
        """获取检测结果"""
        return self._result
