#!/usr/bin/env python3
"""Self-test: makes synthetic HEICs in a temp folder, converts them, checks the results."""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

import discogs_image_resizer as d

SCRIPT = Path(d.__file__).resolve()
ORIENTATION, MAKE, GPS_IFD = 0x0112, 0x010F, 0x8825


def run(*args):
    result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return result.returncode, result.stdout


def check(name, ok):
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        sys.exit(1)


def quadrants(size):
    """Red top-left, green top-right, blue bottom-left, white bottom-right."""
    w, h = size
    image = Image.new("RGB", size, "white")
    image.paste((220, 0, 0), (0, 0, w // 2, h // 2))
    image.paste((0, 200, 0), (w // 2, 0, w, h // 2))
    image.paste((0, 0, 220), (0, h // 2, w // 2, h))
    return image


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        exif = Image.Exif()
        exif[MAKE] = "Apple"
        exif[GPS_IFD] = {1: "N", 2: (37.0, 46.0, 30.0)}
        quadrants((4032, 3024)).save(tmp / "landscape.HEIC", exif=exif)
        quadrants((3024, 4032)).save(tmp / "portrait.heic")
        quadrants((200, 4000)).save(tmp / "spine.heic")
        quadrants((400, 300)).save(tmp / "small.heic")
        before = {p.name: p.read_bytes() for p in tmp.iterdir()}
        check("test photo really has GPS data",
              bool(Image.open(tmp / "landscape.HEIC").getexif().get_ifd(GPS_IFD)))

        code, out = run(tmp)
        check("folder converts", code == 0 and "4 converted" in out)
        result = {p.stem: Image.open(p) for p in (tmp / "discogs").iterdir()}
        check("output is JPEG", all(i.format == "JPEG" for i in result.values()))
        check("landscape is 600x450", result["landscape"].size == (600, 450))
        check("portrait is 450x600", result["portrait"].size == (450, 600))
        check("spine stays 150 px wide", result["spine"].size == (150, 3000))
        check("small photo isn't enlarged", result["small"].size == (400, 300))
        check("metadata is gone", not result["landscape"].getexif()
              and b"Apple" not in (tmp / "discogs/landscape.jpg").read_bytes())
        check("originals unchanged",
              before == {p.name: p.read_bytes() for p in tmp.iterdir() if p.is_file()})

        code, out = run(tmp)
        check("second run skips existing files", code == 0 and "4 skipped" in out)
        run(tmp / "landscape.HEIC", "--size", 1200, "--overwrite")
        check("--size and --overwrite",
              Image.open(tmp / "discogs/landscape.jpg").size == (1200, 900))

        # Orientation 6: the camera was turned, so the stored pixels need a clockwise turn
        exif = Image.Exif()
        exif[ORIENTATION] = 6
        quadrants((800, 600)).save(tmp / "turned.jpg", exif=exif)
        run(tmp / "turned.jpg")
        turned = Image.open(tmp / "discogs/turned.jpg").convert("RGB")
        r, g, b = turned.getpixel((300, 100))
        check("rotated photo comes out upright",
              turned.size == (450, 600) and r > 180 and g < 60 and b < 60)

        original = (tmp / "turned.jpg").read_bytes()
        run(tmp / "turned.jpg", "-o", tmp, "--overwrite")
        check("never overwrites the original", (tmp / "turned.jpg").read_bytes() == original)

        (tmp / "broken.heic").write_bytes(b"not a photo")
        code, out = run(tmp / "broken.heic", tmp / "missing.heic", tmp / "small.heic", "--overwrite")
        check("bad files are reported, the rest still convert",
              code == 1 and "1 converted" in out and "2 failed" in out)

        # Static is the worst case for JPEG: at full quality this is well over 4 MB
        noise = Image.effect_noise((2400, 2400), 100).convert("RGB")
        full = tmp / "full.jpg"
        noise.save(full, quality=d.JPEG_QUALITY, subsampling=0)
        check("quality drops to stay under 4 MB", full.stat().st_size > d.MAX_BYTES
              and len(d.encode_jpeg(noise)) <= d.MAX_BYTES)
    print("\nAll passed.")


if __name__ == "__main__":
    main()
