"""Colors and formatting shared by the charts in both notebooks."""
from pathlib import Path

BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"  # distinct for colorblind readers
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
SOURCE = "Sources: ESPN, Basketball-Reference, NBA.com"
DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"


def style(ax):
    """Light grid, no border, gray tick labels."""
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(colors=MUTED, length=0)


def finish(fig, title, note, filename, top=1):
    """Add the title and source note, then save the chart to dashboard/."""
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, color=INK)
    fig.text(0.01, -0.03, f"{note} {SOURCE}", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, top))
    fig.savefig(DASHBOARD / filename, dpi=200, bbox_inches="tight", facecolor="white")
