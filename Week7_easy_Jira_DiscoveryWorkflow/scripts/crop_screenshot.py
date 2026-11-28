import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCREENSHOTS = Path(__file__).resolve().parent.parent / "screenshots"


def main():
    parser = argparse.ArgumentParser(description="Обрезка подлинного снимка Jira из stdin.")
    parser.add_argument("geometry", help="Ширинаxвысота+x+y в пикселях исходного снимка")
    parser.add_argument("filename", help="Имя выходного PNG в screenshots")
    args = parser.parse_args()
    if not re.fullmatch(r"[1-9]\d*x[1-9]\d*\+\d+\+\d+", args.geometry):
        parser.error("Неверная геометрия кадра")
    if not re.fullmatch(r"0[1-4][a-z]?-[a-z-]+\.png", args.filename):
        parser.error("Неверное имя снимка")
    magick = shutil.which("magick")
    if not magick:
        parser.error("Для обрезки нужен установленный ImageMagick")
    capture = sys.stdin.buffer.read()
    if not capture:
        parser.error("Снимок не передан")
    SCREENSHOTS.mkdir(exist_ok=True)
    destination = SCREENSHOTS / args.filename
    subprocess.run(
        [magick, "-", "-crop", args.geometry, "+repage", "-strip", str(destination)],
        input=capture, check=True,
    )


if __name__ == "__main__":
    main()
