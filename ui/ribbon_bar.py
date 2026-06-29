"""Ribbon风格工具栏模块

Microsoft Office风格的功能区工具栏
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QToolButton, QLabel, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QSize
from PyQt5.QtGui import QIcon


class RibbonGroup(QWidget):
    """Ribbon功能组"""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self._title = title
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 2)
        layout.setSpacing(2)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(2)
        self._content_layout = content_layout
        layout.addLayout(content_layout, stretch=1)

        title_label = QLabel(self._title)
        title_label.setObjectName("ribbonGroupTitle")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        self.setLayout(layout)

    def add_widget(self, widget: QWidget):
        """添加控件到组"""
        self._content_layout.addWidget(widget)

    def add_separator(self):
        """添加分隔线"""
        separator = QFrame()
        separator.setFrameShape(QFrame.VLine)
        separator.setFrameShadow(QFrame.Sunken)
        separator.setObjectName("ribbonSeparator")
        self._content_layout.addWidget(separator)


class RibbonTab(QWidget):
    """Ribbon选项卡"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)
        layout.addStretch()
        self.setLayout(layout)

    def add_group(self, group: RibbonGroup):
        """添加功能组"""
        layout = self.layout()
        layout.insertWidget(layout.count() - 1, group)


class RibbonBar(QWidget):
    """Ribbon功能区栏"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tabs = {}
        self._init_ui()

    def _init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._tab_widget = QTabWidget()
        self._tab_widget.setObjectName("ribbonTabWidget")
        self._tab_widget.setTabPosition(QTabWidget.North)
        self._tab_widget.setDocumentMode(True)
        layout.addWidget(self._tab_widget)

        self.setLayout(layout)

    def add_tab(self, name: str, tab: RibbonTab) -> int:
        """添加选项卡"""
        index = self._tab_widget.addTab(tab, name)
        self._tabs[name] = tab
        return index

    def add_ribbon_group(self, tab_name: str, group: RibbonGroup):
        """添加功能组到指定选项卡"""
        if tab_name in self._tabs:
            self._tabs[tab_name].add_group(group)


def create_ribbon_button(text: str, icon_path: str = None, callback=None) -> QToolButton:
    """创建Ribbon按钮"""
    btn = QToolButton()
    btn.setText(text)
    btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
    btn.setObjectName("ribbonButton")
    btn.setCursor(Qt.PointingHandCursor)

    if icon_path:
        btn.setIcon(QIcon(icon_path))
        btn.setIconSize(QSize(32, 32))
    else:
        btn.setMinimumWidth(60)
        btn.setMinimumHeight(60)

    if callback:
        btn.clicked.connect(callback)

    return btn


def create_small_ribbon_button(text: str, icon_path: str = None, callback=None) -> QToolButton:
    """创建小型Ribbon按钮"""
    btn = QToolButton()
    btn.setText(text)
    btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    btn.setObjectName("ribbonSmallButton")
    btn.setCursor(Qt.PointingHandCursor)

    if icon_path:
        btn.setIcon(QIcon(icon_path))
        btn.setIconSize(QSize(16, 16))

    if callback:
        btn.clicked.connect(callback)

    return btn
