# discogs_image_resizer

Converts HEIC photos (the iPhone default) to JPEGs that Discogs accepts.

## Setup

```
python3 -m pip install -r requirements.txt
```

## Use

```
python3 discogs_image_resizer.py                        # every HEIC in this folder
python3 discogs_image_resizer.py ~/Desktop/new_records  # every HEIC in that folder
python3 discogs_image_resizer.py front.heic back.heic   # just these
```

JPEGs go into a `discogs` folder beside the originals, which are never changed.
Subfolders aren't searched. JPEG and PNG files work too if you name them directly.

| Option | What it does |
|---|---|
| `--size PIXELS` | Longest side (default 600) |
| `-o FOLDER` | Put the JPEGs somewhere else |
| `--overwrite` | Replace JPEGs that already exist (they're skipped otherwise) |

## What it does to each photo

- Scales the longest side to 600 px, keeping the aspect ratio and never enlarging.
- Keeps tall, thin photos (spines, obi strips) at least 150 px wide, even if that leaves
  them taller than 600 px.
- Turns the photo upright.
- Converts iPhone Display P3 colour to sRGB.
- Removes all metadata, including the GPS location of where the photo was taken.
- Keeps the file under 4 MB, lowering JPEG quality only if it has to.

## Discogs' limits

From [Database Guidelines 13, Images](https://support.discogs.com/hc/en-us/articles/360005006874-Database-Guidelines-13-Images),
checked December 2026: `.jpg`, `.gif` or `.png`, at least 150 px wide, at most 4 MB, and a
full size of 600x600. Bigger uploads are allowed, but Discogs scales them down for display.
The limits are constants at the top of `discogs_image_resizer.py`.

## Test

```
python3 selftest.py
```
