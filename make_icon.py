"""Build the multi-resolution Windows icon from the player vector mark."""
from pathlib import Path
from struct import pack
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

assets = Path(__file__).resolve().parent / "assets"
renderer = QSvgRenderer(str(assets / "pf.svg"))
assert renderer.isValid()
sizes = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
header = pack("<HHH", 0, 1, len(sizes))
data = bytearray()
for size in sizes:
    img = QImage(size*4, size*4, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    with QPainter(img) as painter:
        renderer.render(painter)
    png = QBuffer()
    png.open(QIODevice.WriteOnly)
    assert img.scaledToWidth(size, Qt.SmoothTransformation).save(png, "PNG")
    offset = 6 + 16*len(sizes) + len(data)
    header += pack("<BBBBHHII", size%256, size%256, 0, 0, 1, 32, png.size(), offset)
    data.extend(png.data().data())
(assets / "pf.ico").write_bytes(header + data)
