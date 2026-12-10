"""One place for the render size.

1 = 1080x1920, 2 = 2160x3840 (4K). meta.json carries "scale": 2 for a 4K episode; an episode without
that key stays at 1080x1920, so an episode already rendered keeps the size it was built at (Atal Setu,
04, posts at 1080x1920). Every geometry constant in the renderer is written for 1080x1920 and multiplied
by the scale, so one number switches the whole look.
"""
BASE_W, BASE_H, FPS = 1080, 1920, 30


def scale_of(meta):
    try:
        k = int((meta or {}).get("scale", 1))
    except (TypeError, ValueError):
        k = 1
    return k if k in (1, 2, 3) else 1


def size(meta):
    k = scale_of(meta)
    return BASE_W * k, BASE_H * k


def px(v, k):
    return int(round(v * k))


def x264(k):
    """Encoder settings by size. Measured here: 1080x1920 veryfast crf14 runs at 7.5 fps, 2160x3840
    veryfast at 1.8 fps, and 2160x3840 ultrafast crf18 at 7.2 fps. Ultrafast at 4K keeps the wall clock
    close to today's 1080p run at the cost of a larger intermediate file; YouTube re-encodes anyway."""
    return ("ultrafast", 18) if k > 1 else ("veryfast", 14)
