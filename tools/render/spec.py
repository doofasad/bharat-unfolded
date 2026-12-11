"""One place for the render size.

2 = 2160x3840 (4K) and 1 = 1080x1920. 4K is the default: an episode whose meta.json says nothing about
scale renders at 4K, because the owner's standard is 4K and a default of 1 meant every episode built
before the writer started writing "scale": 2 came out at 1080x1920 without anyone deciding that.
An episode that was already built at 1080x1920 keeps it by carrying "scale": 1 explicitly; that is the
only way to opt out. Every geometry constant in the renderer is written for 1080x1920 and multiplied by
the scale, so one number switches the whole look.
"""
BASE_W, BASE_H, FPS = 1080, 1920, 30


DEFAULT_SCALE = 2          # 4K. See the module docstring: this used to be 1, and that was a bug.


def scale_of(meta):
    try:
        k = int((meta or {}).get("scale", DEFAULT_SCALE))
    except (TypeError, ValueError):
        k = DEFAULT_SCALE
    return k if k in (1, 2, 3) else DEFAULT_SCALE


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
