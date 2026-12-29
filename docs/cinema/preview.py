"""Run with the project PySide6 interpreter."""
from pathlib import Path
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

app = QGuiApplication([])
engine = QQmlApplicationEngine()
engine.load(str(Path(__file__).with_name("Cinema.qml").resolve()))
raise SystemExit(app.exec() if engine.rootObjects() else 1)
