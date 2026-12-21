#!/usr/bin/env python3
"""Convert HEIC photos to JPEGs that are the right format and size for Discogs.

A folder means its .heic and .heif files (not subfolders); no arguments means the
current folder. JPEG and PNG files are converted too when named directly. Output goes
to a "discogs" folder beside each original unless -o is given. Originals are never
changed.

Examples:
  discogs_image_resizer.py                        # every HEIC here -> ./discogs
  discogs_image_resizer.py ~/Desktop/new_records  # -> ~/Desktop/new_records/discogs
  discogs_image_resizer.py front.heic back.heic   # just these two
  discogs_image_resizer.py --size 1200 -o ~/Out   # bigger, into ~/Out
"""

import argparse
import io
import sys
from pathlib import Path

try:
    from PIL import Image, ImageCms, ImageOps
    from pillow_heif import register_heif_opener
except ImportError as e:
    sys.exit(f"Missing dependency ({e.name}). Run: python3 -m pip install -r requirements.txt")

register_heif_opener()

# Discogs Database Guidelines, section 13 (Images): .jpg/.gif/.png, at least 150 px wide,
# at most 4 MB, and a "full size" of 600x600. Larger images are scaled down for display.
DEFAULT_SIZE = 600
MIN_WIDTH = 150
MAX_BYTES = 4_000_000  # the stricter reading of "4MB"

JPEG_QUALITY = 92  # starting point; lowered only if a file would exceed MAX_BYTES
FOLDER_EXTS = (".heic", ".heif")


def target_size(width, height, size):
    """Fit the longest side to `size`, never enlarging.

    Tall, thin photos (spines, obi strips) keep at least MIN_WIDTH across, even if that
    leaves them taller than `size`, because Discogs rejects anything narrower.
    """
    scale = min(1, size / max(width, height))
    if width * scale < MIN_WIDTH:
        scale = min(1, MIN_WIDTH / width)
    return max(1, round(width * scale)), max(1, round(height * scale))


def to_srgb(image):
    """Convert to 8-bit sRGB. iPhones shoot Display P3, which looks dull if mislabelled."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        icc = image.info.get("icc_profile")
        rgba = image.convert("RGBA")
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    else:
        icc = image.info.get("icc_profile")
    if icc:
        try:
            return ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"), outputMode="RGB")
        except (ImageCms.PyCMSError, OSError):
            pass  # unusable profile: fall back to a plain conversion
    return image.convert("RGB")


def encode_jpeg(image):
    """JPEG bytes under MAX_BYTES, carrying no metadata (so no GPS location)."""
    # Whatever is left in .info could be written back out by save()
    image.info = {}
    for quality in range(JPEG_QUALITY, 20, -8):
        buffer = io.BytesIO()
        # subsampling=0 keeps small coloured text on labels crisp
        image.save(buffer, "JPEG", quality=quality, subsampling=0, optimize=True)
        if buffer.tell() <= MAX_BYTES:
            return buffer.getvalue()
    raise ValueError("can't get under Discogs' 4 MB limit; use a smaller --size")


def convert(src, size):
    """Return (JPEG bytes, original size, new size) for one photo."""
    with Image.open(src) as original:
        image = ImageOps.exif_transpose(original)
        before = image.size
        image = to_srgb(image)
    image = image.resize(target_size(*before, size), Image.LANCZOS)
    return encode_jpeg(image), before, image.size


def find_photos(paths):
    """Expand folders into their HEIC files; keep named files as they are."""
    photos = []
    for path in paths:
        if path.is_dir():
            photos += sorted(p for p in path.iterdir()
                             if p.suffix.lower() in FOLDER_EXTS and not p.name.startswith("."))
        else:
            photos.append(path)
    return list(dict.fromkeys(photos))


def size_arg(text):
    value = int(text)
    if value < MIN_WIDTH:
        raise argparse.ArgumentTypeError(f"Discogs needs at least {MIN_WIDTH} pixels")
    return value


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", type=Path, default=[Path(".")],
                        help="photos or folders (default: current folder)")
    parser.add_argument("-o", "--output", type=Path, metavar="FOLDER",
                        help='output folder (default: "discogs" beside each original)')
    parser.add_argument("--size", type=size_arg, default=DEFAULT_SIZE, metavar="PIXELS",
                        help=f"longest side in pixels (default: {DEFAULT_SIZE})")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace JPEGs that already exist in the output folder")
    args = parser.parse_args()

    photos = find_photos(args.paths)
    if not photos:
        print("No HEIC files found.")
        return 1

    converted = skipped = failed = 0
    written = set()  # so two originals with the same name can't replace each other
    for src in photos:
        dst = (args.output or src.parent / "discogs") / (src.stem + ".jpg")
        key = str(dst).lower()  # macOS file names ignore case
        if key in written:
            print(f"FAILED  {src}: another photo in this run already became {dst}")
            failed += 1
            continue
        if dst.exists() and (not args.overwrite or (src.exists() and dst.samefile(src))):
            print(f"skipped {src}: {dst} already exists")
            skipped += 1
            continue
        try:
            data, before, after = convert(src, args.size)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        except (OSError, ValueError, Image.DecompressionBombError) as e:
            print(f"FAILED  {src}: {e}")
            failed += 1
            continue
        written.add(key)
        converted += 1
        print(f"{src.name} {before[0]}x{before[1]} -> {dst} "
              f"{after[0]}x{after[1]}, {len(data) / 1000:.0f} KB")
        if after[0] < MIN_WIDTH:
            print(f"        warning: Discogs rejects images under {MIN_WIDTH} px wide")

    print(f"\n{converted} converted, {skipped} skipped, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
