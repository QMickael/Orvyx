import sys

from PyQt6.QtGui import QIcon

from orvyx.editor.app import OrvyxApp
from orvyx.editor.ui.main_window import MainWindow


app = None

def main():
    global app
    app = OrvyxApp(sys.argv)
    app.qt_app.setWindowIcon(QIcon("orvyx/editor/assets/icons/orvyx.png"))

    window = MainWindow(app)
    window.setWindowIcon(QIcon("orvyx/editor/assets/icons/orvyx.png"))
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
