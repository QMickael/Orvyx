import sys
from pathlib import Path

from PySide6.QtGui import QIcon

from orvyx.editor.app import OrvyxApp
from orvyx.editor.ui.main_window import MainWindow

ICON_PATH = Path(__file__).parent / "assets" / "icons" / "orvyx_256.png"

app = None

def main():
    global app
    app = OrvyxApp(sys.argv)
    icon = QIcon(str(ICON_PATH))
    app.qt_app.setWindowIcon(icon)
    window = MainWindow(app)
    window.setWindowIcon(icon)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
