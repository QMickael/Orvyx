import sys

from app import OrvyxApp
from ui.main_window import MainWindow


app = None


def main():
    global app
    app = OrvyxApp(sys.argv)

    window = MainWindow(app)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
