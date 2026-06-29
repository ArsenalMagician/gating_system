"""浇注系统设计软件入口"""

import sys
import traceback
import logging

from ui.main_window import MainWindow

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('gating_system.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def handle_exception(exc_type, exc_value, exc_traceback):
    """全局异常处理"""
    logger.error("未处理的异常:", exc_info=(exc_type, exc_value, exc_traceback))
    traceback.print_exception(exc_type, exc_value, exc_traceback)
    
    try:
        from PyQt5.QtWidgets import QMessageBox, QApplication
        app = QApplication.instance()
        if app:
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Critical)
            msg.setWindowTitle("程序崩溃")
            msg.setText(f"程序发生未处理的异常:\n{exc_type.__name__}: {exc_value}")
            msg.setDetailedText('\n'.join(traceback.format_exception(exc_type, exc_value, exc_traceback)))
            msg.exec_()
    except Exception:
        pass

    sys.__excepthook__(exc_type, exc_value, exc_traceback)


sys.excepthook = handle_exception


def load_style_sheet(app):
    """加载Office风格样式表"""
    from pathlib import Path
    style_file = Path(__file__).parent / "styles" / "office.qss"
    if style_file.exists():
        with open(style_file, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
        return True
    return False


def main():
    """主函数"""
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QFont

    app = QApplication(sys.argv)
    app.setApplicationName("浇注系统设计软件")
    app.setOrganizationName("GatingSystem")

    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    load_style_sheet(app)

    window = MainWindow()
    window.show()

    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
