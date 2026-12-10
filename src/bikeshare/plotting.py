"""Shared matplotlib style so every chart looks consistent."""
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import config  # noqa: E402

plt.rcParams.update({
    "figure.figsize": (10, 5.5),
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 12.5,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e4e7eb",
    "grid.linewidth": 0.8,
    "legend.frameon": False,
    "svg.hashsalt": "bikeshare",
})


def _wrap_to_fit(fig, text_obj, margin_px: float = 8.0) -> bool:
    """Wrap a title onto several lines if it runs past the right edge of the figure."""
    original = text_obj.get_text()
    if not original or "\n" in original:
        return False
    renderer = fig.canvas.get_renderer()
    limit = fig.bbox.x1 - margin_px
    if text_obj.get_window_extent(renderer).x1 <= limit:
        return False
    for width in range(len(original) - 1, 30, -2):
        text_obj.set_text(textwrap.fill(original, width=width))
        if text_obj.get_window_extent(renderer).x1 <= limit:
            return True
    return True


def finish(fig, path, note: str = config.SOURCE_NOTE, extra_note: str | None = None):
    """Add a source caption, keep titles inside the figure, tighten the layout and save at 150 dpi."""
    text = note if extra_note is None else f"{extra_note}\n{note}"
    fig.text(0.01, 0.01, text, fontsize=7.5, color="#52606d", ha="left", va="bottom")
    bottom = 0.10 if extra_note else 0.07
    fig.tight_layout(rect=(0, bottom, 1, 1))
    titles = [t for ax in fig.axes for t in (ax._left_title, ax.title, ax._right_title)]
    titles += [fig._suptitle] if fig._suptitle is not None else []
    if any([_wrap_to_fit(fig, t) for t in titles]):
        fig.tight_layout(rect=(0, bottom, 1, 1))
    fig.savefig(path, dpi=150, metadata={"Software": None})
    plt.close(fig)
    return path
