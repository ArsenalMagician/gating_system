"""热节模数计算面板

提供热节模数的计算和显示界面
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QGroupBox, QTextEdit, QFormLayout,
    QTabWidget, QDoubleSpinBox
)
from PyQt5.QtCore import Qt

from src.hot_spot_modulus import HotSpotModulusCalculator, ModulusUnit, ModulusResult


class ModulusCalcPanel(QWidget):
    """热节模数计算面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)

        self._unit_combo = QComboBox()
        self._unit_combo.addItems(["mm", "cm"])
        self._unit_combo.setCurrentIndex(0)

        unit_layout = QHBoxLayout()
        unit_layout.addWidget(QLabel("单位:"))
        unit_layout.addWidget(self._unit_combo)
        unit_layout.addStretch()
        main_layout.addLayout(unit_layout)

        tab_widget = QTabWidget()

        tab_widget.addTab(self._create_shape_tab(), "几何体型")
        tab_widget.addTab(self._create_custom_tab(), "自定义V/S")

        main_layout.addWidget(tab_widget, stretch=1)

        result_group = QGroupBox("计算结果")
        result_layout = QVBoxLayout(result_group)
        self._result_text = QTextEdit()
        self._result_text.setReadOnly(True)
        self._result_text.setPlaceholderText("计算结果将显示在这里...")
        result_layout.addWidget(self._result_text)
        main_layout.addWidget(result_group)

        self.setLayout(main_layout)

    def _create_shape_tab(self) -> QWidget:
        """创建几何体型选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        shape_layout = QHBoxLayout()
        shape_layout.addWidget(QLabel("体型:"))
        self._shape_combo = QComboBox()
        self._shape_combo.addItems([
            "板状体",
            "圆杆",
            "立方体",
            "球体",
            "长方体",
            "圆柱体",
            "圆筒",
            "T形接头",
            "L形角接"
        ])
        self._shape_combo.currentIndexChanged.connect(self._on_shape_changed)
        shape_layout.addWidget(self._shape_combo, stretch=1)
        layout.addLayout(shape_layout)

        self._param_widget = QWidget()
        self._param_layout = QFormLayout(self._param_widget)
        layout.addWidget(self._param_widget)

        calc_btn = QPushButton("计算模数")
        calc_btn.clicked.connect(self._on_calc_shape)
        layout.addWidget(calc_btn)

        layout.addStretch()
        return widget

    def _create_custom_tab(self) -> QWidget:
        """创建自定义V/S选项卡"""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form_layout = QFormLayout()

        self._volume_input = QDoubleSpinBox()
        self._volume_input.setRange(0.001, 1e9)
        self._volume_input.setValue(1000.0)
        self._volume_input.setDecimals(3)
        form_layout.addRow("体积 (V):", self._volume_input)

        self._surface_input = QDoubleSpinBox()
        self._surface_input.setRange(0.001, 1e9)
        self._surface_input.setValue(600.0)
        self._surface_input.setDecimals(3)
        form_layout.addRow("散热面积 (S):", self._surface_input)

        layout.addLayout(form_layout)

        calc_btn = QPushButton("计算模数")
        calc_btn.clicked.connect(self._on_calc_custom)
        layout.addWidget(calc_btn)

        layout.addStretch()
        return widget

    def _on_shape_changed(self, index: int):
        """体型改变时更新参数输入"""
        while self._param_layout.count() > 0:
            item = self._param_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        shape_name = self._shape_combo.currentText()

        self._inputs = {}

        if shape_name == "板状体":
            self._add_param("厚度", 20.0)
        elif shape_name == "圆杆":
            self._add_param("直径", 20.0)
        elif shape_name == "立方体":
            self._add_param("边长", 50.0)
        elif shape_name == "球体":
            self._add_param("直径", 50.0)
        elif shape_name == "长方体":
            self._add_param("长度", 100.0)
            self._add_param("宽度", 50.0)
            self._add_param("高度", 30.0)
        elif shape_name == "圆柱体":
            self._add_param("直径", 50.0)
            self._add_param("高度", 80.0)
        elif shape_name == "圆筒":
            self._add_param("外径", 60.0)
            self._add_param("内径", 40.0)
            self._add_param("高度", 80.0)
        elif shape_name == "T形接头":
            self._add_param("板厚", 20.0)
            self._add_param("肋厚", 15.0)
            self._add_param("肋高", 40.0)
        elif shape_name == "L形角接":
            self._add_param("厚度1", 20.0)
            self._add_param("厚度2", 25.0)

    def _add_param(self, name: str, default_value: float):
        """添加参数输入框"""
        spin_box = QDoubleSpinBox()
        spin_box.setRange(0.001, 1e6)
        spin_box.setValue(default_value)
        spin_box.setDecimals(3)
        self._param_layout.addRow(f"{name}:", spin_box)
        self._inputs[name] = spin_box

    def _get_unit(self) -> ModulusUnit:
        """获取当前单位"""
        return ModulusUnit.MM if self._unit_combo.currentIndex() == 0 else ModulusUnit.CM

    def _on_calc_shape(self):
        """计算几何体型模数"""
        try:
            unit = self._get_unit()
            shape_name = self._shape_combo.currentText()

            values = {name: spin.value() for name, spin in self._inputs.items()}

            result = None
            calc = HotSpotModulusCalculator

            if shape_name == "板状体":
                result = calc.plate_modulus(values["厚度"], unit)
            elif shape_name == "圆杆":
                result = calc.rod_modulus(values["直径"], unit)
            elif shape_name == "立方体":
                result = calc.cube_modulus(values["边长"], unit)
            elif shape_name == "球体":
                result = calc.sphere_modulus(values["直径"], unit)
            elif shape_name == "长方体":
                result = calc.box_modulus(values["长度"], values["宽度"], values["高度"], unit)
            elif shape_name == "圆柱体":
                result = calc.cylinder_modulus(values["直径"], values["高度"], unit)
            elif shape_name == "圆筒":
                result = calc.ring_modulus(values["外径"], values["内径"], values["高度"], unit)
            elif shape_name == "T形接头":
                result = calc.t_joint_modulus(values["板厚"], values["肋厚"], values["肋高"], unit)
            elif shape_name == "L形角接":
                result = calc.l_joint_modulus(values["厚度1"], values["厚度2"], unit)

            if result:
                self._display_result(result)

        except Exception as e:
            self._result_text.setText(f"计算错误: {str(e)}")

    def _on_calc_custom(self):
        """计算自定义V/S模数"""
        try:
            unit = self._get_unit()
            volume = self._volume_input.value()
            surface = self._surface_input.value()

            result = HotSpotModulusCalculator.from_shape_volume_surface(
                volume, surface, unit, "自定义形体"
            )
            self._display_result(result)

        except Exception as e:
            self._result_text.setText(f"计算错误: {str(e)}")

    def _display_result(self, result: ModulusResult):
        """显示计算结果"""
        unit_str = result.unit.value

        solidification_time = HotSpotModulusCalculator.calculate_solidification_time(result.modulus)
        riser_modulus = HotSpotModulusCalculator.estimate_riser_modulus(result.modulus, 1.2)

        text = f"""
{result.description}

═══════════════════════════
  热节模数 M = {result.modulus:.4f} {unit_str}
═══════════════════════════

体积 V = {result.volume:.4f} {unit_str}³
散热面积 S = {result.surface_area:.4f} {unit_str}²

───────────────────────────
  相关计算
───────────────────────────

相对凝固时间:
  T ≈ {solidification_time:.4f} (相对值)

推荐冒口模数 (比例1.2):
  M_冒口 ≈ {riser_modulus:.4f} {unit_str}

───────────────────────────
  说明
───────────────────────────
热节模数越大，冷却速度越慢，
越容易形成缩孔、缩松缺陷。

"""
        self._result_text.setText(text.strip())

    def set_from_step_model(self, volume: float, surface_area: float,
                            unit: ModulusUnit = ModulusUnit.MM):
        """从STEP模型结果设置并计算"""
        try:
            result = HotSpotModulusCalculator.from_shape_volume_surface(
                volume, surface_area, unit,
                "STEP导入模型 (整体模数)"
            )
            self._display_result(result)
        except Exception as e:
            self._result_text.setText(f"计算错误: {str(e)}")
