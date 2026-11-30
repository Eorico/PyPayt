"""Exports the Py-Payt logo: emblem PNG, Windows .ico and a wordmark banner.

Run:  python tools/build_logo.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtWidgets import QApplication

from Gonzales_Pixel import LogoArt, pixel_text_image, scale_image


def wordmark(scale=8):
    emblem = LogoArt.emblem_image(scale)
    text = scale_image(pixel_text_image(LogoArt.GAME_NAME), scale)
    image = QImage(emblem.width() + scale * 4 + text.width(), max(emblem.height(), text.height()),
                   QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.drawImage(0, (image.height() - emblem.height()) // 2, emblem)
    p.drawImage(emblem.width() + scale * 4, (image.height() - text.height()) // 2, text)
    p.end()
    return image


if __name__ == "__main__":
    app = QApplication(sys.argv)
    out = ROOT / "public" / "assets"
    LogoArt.emblem_image(8).save(str(out / "PyPayt_Logo.png"))
    LogoArt.emblem_image(8).scaled(256, 256).save(str(out / "PyPayt_Logo.ico"))
    wordmark().save(str(out / "PyPayt_Wordmark.png"))
    print("Logo written to", out)
