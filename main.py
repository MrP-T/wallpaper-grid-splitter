"""Wallpaper Grid Splitter.

A small Tkinter desktop app that splits PNG/JPG wallpaper images into a
selected grid and saves each section as a numbered PNG file.
"""

from __future__ import annotations

import json
import os
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # Drag/drop is optional at import time; Browse still works.
    DND_FILES = None
    TkinterDnD = None


APP_TITLE = "Wallpaper Grid Splitter"
APP_VERSION = "2.0"


def user_config_dir() -> Path:
    """Return the operating-system configuration directory for this app."""
    if sys.platform == "win32":
        config_root = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        config_root = Path.home() / "Library" / "Application Support"
    else:
        config_root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))

    return config_root / APP_TITLE


def default_settings_path() -> Path:
    """Return a writable per-user settings path."""
    return user_config_dir() / "settings.json"


SETTINGS_PATH = default_settings_path()
ASSETS_DIR = "assets"
GRID_OPTIONS = {
    "2 x 2": (2, 2),
    "2 x 3": (2, 3),
    "3 x 2": (3, 2),
    "3 x 3": (3, 3),
    "4 x 4": (4, 4),
}
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg"}
WHITE_TRIM_THRESHOLD = 245
MAX_DIVIDER_TRIM_PIXELS = 8
MIN_DETECTION_CONFIDENCE = 0.6


def resource_path(relative_path: str) -> Path:
    """Return a resource path that works from source and PyInstaller builds."""
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base_path / relative_path


@dataclass(frozen=True)
class SavedTile:
    """Information about a tile saved to disk."""

    path: Path
    size: tuple[int, int]


@dataclass(frozen=True)
class DetectedGrid:
    """Detected collage grid boundaries and confidence."""

    rows: int
    columns: int
    row_boundaries: list[tuple[int, int]]
    column_boundaries: list[tuple[int, int]]
    horizontal_dividers: list[tuple[int, int]]
    vertical_dividers: list[tuple[int, int]]
    confidence: float


@dataclass(frozen=True)
class DetectionReport:
    """Grid detection result plus diagnostics for the UI."""

    grid: DetectedGrid | None
    vertical_candidate_count: int
    horizontal_candidate_count: int
    reason: str


def load_settings(settings_path: Path = SETTINGS_PATH) -> dict[str, str]:
    """Read saved UI settings, ignoring missing or invalid settings files."""
    try:
        with settings_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError):
        return {}

    if not isinstance(data, dict):
        return {}

    return {
        key: value
        for key, value in data.items()
        if isinstance(key, str) and isinstance(value, str)
    }


def save_settings(
    grid_choice: str,
    output_folder: Path | None,
    settings_path: Path = SETTINGS_PATH,
) -> None:
    """Persist the selected grid and output folder for the next launch."""
    rows, columns = GRID_OPTIONS.get(grid_choice, GRID_OPTIONS["2 x 2"])
    data = {
        "grid_choice": grid_choice,
        "rows": str(rows),
        "columns": str(columns),
    }
    if output_folder is not None:
        data["output_folder"] = str(output_folder)

    settings_path.parent.mkdir(parents=True, exist_ok=True)
    with settings_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.write("\n")


def is_near_white_band(
    image: Image.Image,
    box: tuple[int, int, int, int],
    threshold: int = WHITE_TRIM_THRESHOLD,
) -> bool:
    """Return whether a whole one-pixel band is close enough to white."""
    if box[0] >= box[2] or box[1] >= box[3]:
        return False

    pixels = image.convert("RGB").crop(box).getdata()
    return all(
        red >= threshold and green >= threshold and blue >= threshold
        for red, green, blue in pixels
    )


def count_near_white_edge_pixels(
    image: Image.Image,
    side: str,
    max_pixels: int = MAX_DIVIDER_TRIM_PIXELS,
    threshold: int = WHITE_TRIM_THRESHOLD,
) -> int:
    """Count a thin near-white run from one tile edge."""
    width, height = image.size
    limit = min(max_pixels, width - 1 if side in {"left", "right"} else height - 1)
    count = 0

    for offset in range(limit):
        if side == "left":
            box = (offset, 0, offset + 1, height)
        elif side == "right":
            box = (width - offset - 1, 0, width - offset, height)
        elif side == "top":
            box = (0, offset, width, offset + 1)
        elif side == "bottom":
            box = (0, height - offset - 1, width, height - offset)
        else:
            raise ValueError(f"Unsupported side: {side}")

        if not is_near_white_band(image, box, threshold):
            break
        count += 1

    return count


def trim_divider_borders(
    image: Image.Image,
    trim_left: bool,
    trim_top: bool,
    trim_right: bool,
    trim_bottom: bool,
    max_pixels: int = MAX_DIVIDER_TRIM_PIXELS,
    threshold: int = WHITE_TRIM_THRESHOLD,
) -> Image.Image:
    """Trim near-white pixels only on tile sides that touch internal dividers."""
    left = (
        count_near_white_edge_pixels(image, "left", max_pixels, threshold)
        if trim_left
        else 0
    )
    top = (
        count_near_white_edge_pixels(image, "top", max_pixels, threshold)
        if trim_top
        else 0
    )
    right = (
        count_near_white_edge_pixels(image, "right", max_pixels, threshold)
        if trim_right
        else 0
    )
    bottom = (
        count_near_white_edge_pixels(image, "bottom", max_pixels, threshold)
        if trim_bottom
        else 0
    )

    width, height = image.size
    if left + right >= width or top + bottom >= height:
        return image

    if left == top == right == bottom == 0:
        return image

    return image.crop((left, top, width - right, height - bottom))


def tile_boundaries(length: int, parts: int) -> list[tuple[int, int]]:
    """Return integer tile boundaries with any remainder in the final part."""
    if parts <= 0:
        raise ValueError("Grid rows and columns must be positive.")
    if length < parts:
        raise ValueError("Image dimensions must be at least as large as the grid.")

    base_size = length // parts
    boundaries: list[tuple[int, int]] = []
    for index in range(parts):
        start = index * base_size
        end = length if index == parts - 1 else start + base_size
        boundaries.append((start, end))

    return boundaries


def line_channel_stats(image: Image.Image, axis: str) -> list[tuple[float, float]]:
    """Return mean brightness and uniformity for every column or row."""
    grayscale = image.convert("L")
    width, height = grayscale.size
    pixels = list(grayscale.getdata())
    stats: list[tuple[float, float]] = []

    if axis == "vertical":
        for x in range(width):
            values = [pixels[(y * width) + x] for y in range(height)]
            mean = sum(values) / height
            variance = sum((value - mean) ** 2 for value in values) / height
            stats.append((mean, variance**0.5))
    elif axis == "horizontal":
        for y in range(height):
            row_start = y * width
            values = pixels[row_start:row_start + width]
            mean = sum(values) / width
            variance = sum((value - mean) ** 2 for value in values) / width
            stats.append((mean, variance**0.5))
    else:
        raise ValueError(f"Unsupported axis: {axis}")

    return stats


def line_color_stats(image: Image.Image, axis: str) -> list[tuple[float, float, float]]:
    """Return mean RGB values for every column or row."""
    rgb_image = image.convert("RGB")
    width, height = rgb_image.size
    pixels = list(rgb_image.getdata())
    stats: list[tuple[float, float, float]] = []

    if axis == "vertical":
        for x in range(width):
            values = [pixels[(y * width) + x] for y in range(height)]
            stats.append(
                tuple(
                    sum(pixel[channel] for pixel in values) / height
                    for channel in range(3)
                )
            )
    elif axis == "horizontal":
        for y in range(height):
            row_start = y * width
            values = pixels[row_start:row_start + width]
            stats.append(
                tuple(
                    sum(pixel[channel] for pixel in values) / width
                    for channel in range(3)
                )
            )
    else:
        raise ValueError(f"Unsupported axis: {axis}")

    return stats


def color_distance(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> float:
    """Return Manhattan distance between two RGB colours."""
    return sum(abs(first[channel] - second[channel]) for channel in range(3))


def divider_candidate_scores(stats: list[tuple[float, float]]) -> list[float]:
    """Score possible divider pixels from brightness, uniformity, and contrast."""
    scores: list[float] = []
    for index, (brightness, deviation) in enumerate(stats):
        window = 1
        left_values = [value for value, _deviation in stats[max(0, index - window):index]]
        right_values = [
            value
            for value, _deviation in stats[index + 1:min(len(stats), index + window + 1)]
        ]
        left_mean = sum(left_values) / len(left_values) if left_values else brightness
        right_mean = sum(right_values) / len(right_values) if right_values else brightness
        weaker_edge_change = min(abs(brightness - left_mean), abs(brightness - right_mean))
        stronger_edge_change = max(abs(brightness - left_mean), abs(brightness - right_mean))
        neighbour_gap = abs(left_mean - right_mean)

        bright_line_score = max(0.0, min((brightness - 145.0) / 80.0, 1.0))
        dark_line_score = max(0.0, min((110.0 - brightness) / 80.0, 1.0))
        brightness_score = max(bright_line_score, dark_line_score)
        uniformity_score = max(0.0, min((70.0 - deviation) / 70.0, 1.0))
        weaker_edge_score = max(0.0, min(weaker_edge_change / 45.0, 1.0))
        stronger_edge_score = max(0.0, min(stronger_edge_change / 45.0, 1.0))
        continuity_score = max(0.0, min(neighbour_gap / 45.0, 1.0))

        edge_score = max(weaker_edge_score, stronger_edge_score * 0.82)
        if edge_score < 0.16 and continuity_score < 0.18:
            score = 0.0
        else:
            score = (
                (brightness_score * 0.18)
                + (uniformity_score * 0.18)
                + (edge_score * 0.44)
                + (continuity_score * 0.20)
            )
        scores.append(score)

    return scores


def group_detected_pixels(
    scores: list[float],
    threshold: float = 0.44,
) -> list[tuple[int, int, float]]:
    """Group neighbouring detected pixels into single divider spans."""
    groups: list[tuple[int, int, float]] = []
    start: int | None = None
    values: list[float] = []
    missed_pixels = 0

    for index, score in enumerate(scores):
        if score >= threshold:
            if start is None:
                start = index
                values = []
            values.append(score)
            missed_pixels = 0
        elif start is not None:
            missed_pixels += 1
            if missed_pixels <= 2 and score >= threshold * 0.62:
                values.append(score)
                continue
            groups.append((start, index - missed_pixels + 1, sum(values) / len(values)))
            start = None
            values = []
            missed_pixels = 0

    if start is not None:
        groups.append((start, len(scores), sum(values) / len(values)))

    return groups


def filter_divider_groups(
    groups: list[tuple[int, int, float]],
    length: int,
) -> list[tuple[int, int, float]]:
    """Keep plausible internal divider spans."""
    min_panel_size = max(length // 10, 4)
    max_line_width = max(length // 20, 6)
    filtered = [
        group
        for group in groups
        if group[0] >= min_panel_size
        and length - group[1] >= min_panel_size
        and group[1] - group[0] <= max_line_width
    ]

    if len(filtered) <= 3:
        return filtered

    return sorted(filtered, key=lambda group: group[2], reverse=True)[:3]


def trim_groups_to_score_cores(
    groups: list[tuple[int, int, float]],
    scores: list[float],
) -> list[tuple[int, int, float]]:
    """Trim broad candidate runs to their strongest divider-like core."""
    trimmed: list[tuple[int, int, float]] = []
    for start, end, _score in groups:
        group_scores = scores[start:end]
        if not group_scores:
            continue

        max_score = max(group_scores)
        cutoff = max(0.36, min(0.58, max_score * 0.76))
        core_indexes = [
            index
            for index in range(start, end)
            if scores[index] >= cutoff
        ]
        if not core_indexes:
            continue

        core_start = min(core_indexes)
        core_end = max(core_indexes) + 1
        core_values = scores[core_start:core_end]
        trimmed.append((core_start, core_end, sum(core_values) / len(core_values)))

    return trimmed


def boundaries_from_dividers(
    length: int,
    dividers: list[tuple[int, int, float]],
) -> list[tuple[int, int]]:
    """Convert divider spans into panel crop boundaries that exclude dividers."""
    boundaries: list[tuple[int, int]] = []
    start = 0
    for divider_start, divider_end, _score in sorted(dividers):
        if divider_start < start or divider_end <= divider_start or divider_end > length:
            raise ValueError("Detected divider bands must be ordered and non-overlapping.")
        if start < divider_start:
            boundaries.append((start, divider_start))
        start = divider_end

    if start < length:
        boundaries.append((start, length))

    return boundaries


def refine_divider_bands(
    stats: list[tuple[float, float]],
    color_stats: list[tuple[float, float, float]],
    dividers: list[tuple[int, int, float]],
) -> list[tuple[int, int, float]]:
    """Expand detected edge pixels to the full bright, uniform divider band."""
    refined: list[tuple[int, int, float]] = []
    for divider_start, divider_end, score in dividers:
        band_stats = stats[divider_start:divider_end]
        if not band_stats:
            continue

        lowest_deviation = min(deviation for _brightness, deviation in band_stats)
        continuous_stats = [
            (divider_start + index, brightness, deviation)
            for index, (brightness, deviation) in enumerate(band_stats)
            if deviation <= lowest_deviation + 8
        ]
        best_index, band_brightness, _deviation = max(
            continuous_stats,
            key=lambda item: min(
                color_distance(
                    color_stats[item[0]],
                    color_stats[divider_start - 1]
                    if divider_start > 0
                    else color_stats[item[0]],
                ),
                color_distance(
                    color_stats[item[0]],
                    color_stats[divider_end]
                    if divider_end < len(stats)
                    else color_stats[item[0]],
                ),
            ),
        )
        band_color = color_stats[best_index]

        core_indexes = [
            divider_start + index
            for index, (brightness, deviation) in enumerate(band_stats)
            if deviation <= 80
            and abs(brightness - band_brightness) <= 25
            and color_distance(color_stats[divider_start + index], band_color) <= 55
        ]
        if core_indexes:
            divider_start = min(core_indexes)
            divider_end = max(core_indexes) + 1

        start = divider_start
        while start > 0:
            brightness, deviation = stats[start - 1]
            if (
                deviation > 80
                or abs(brightness - band_brightness) > 35
                or color_distance(color_stats[start - 1], band_color) > 55
            ):
                break
            start -= 1

        end = divider_end
        while end < len(stats):
            brightness, deviation = stats[end]
            if (
                deviation > 80
                or abs(brightness - band_brightness) > 35
                or color_distance(color_stats[end], band_color) > 55
            ):
                break
            end += 1

        refined.append((start, end, score))

    merged: list[tuple[int, int, float]] = []
    for start, end, score in sorted(refined):
        if not merged:
            merged.append((start, end, score))
            continue

        previous_start, previous_end, previous_score = merged[-1]
        if start <= previous_end:
            merged[-1] = (
                previous_start,
                max(previous_end, end),
                max(previous_score, score),
            )
        else:
            merged.append((start, end, score))

    return merged


def has_detected_boundaries(
    row_boundaries: list[tuple[int, int]] | None,
    column_boundaries: list[tuple[int, int]] | None,
) -> bool:
    """Return whether the split is using detector-derived crop boundaries."""
    return row_boundaries is not None or column_boundaries is not None


def detect_axis_dividers(
    image: Image.Image,
    axis: str,
) -> tuple[list[tuple[int, int, float]], float]:
    """Detect divider spans for one axis and return an axis confidence."""
    length = image.width if axis == "vertical" else image.height
    stats = line_channel_stats(image, axis)
    color_stats = line_color_stats(image, axis)
    scores = divider_candidate_scores(stats)
    groups = trim_groups_to_score_cores(group_detected_pixels(scores), scores)
    groups = filter_divider_groups(groups, length)
    groups = refine_divider_bands(stats, color_stats, groups)

    if not groups:
        return [], 0.0

    confidence = min(sum(group[2] for group in groups) / len(groups), 1.0)
    return sorted(groups), confidence


def analyze_grid_detection(image: Image.Image) -> DetectionReport:
    """Detect a grid and return diagnostics explaining the result."""
    vertical_groups, vertical_confidence = detect_axis_dividers(image, "vertical")
    horizontal_groups, horizontal_confidence = detect_axis_dividers(image, "horizontal")

    columns = len(vertical_groups) + 1
    rows = len(horizontal_groups) + 1
    reason = (
        f"Candidates found: {len(vertical_groups)} vertical, "
        f"{len(horizontal_groups)} horizontal."
    )
    if columns < 2 or rows < 2 or columns > 4 or rows > 4:
        return DetectionReport(
            grid=None,
            vertical_candidate_count=len(vertical_groups),
            horizontal_candidate_count=len(horizontal_groups),
            reason=f"{reason} Supported grids need 2-4 columns and 2-4 rows.",
        )

    try:
        column_boundaries = boundaries_from_dividers(image.width, vertical_groups)
        row_boundaries = boundaries_from_dividers(image.height, horizontal_groups)
    except ValueError as exc:
        return DetectionReport(
            grid=None,
            vertical_candidate_count=len(vertical_groups),
            horizontal_candidate_count=len(horizontal_groups),
            reason=f"{reason} {exc}",
        )

    if len(column_boundaries) != columns or len(row_boundaries) != rows:
        return DetectionReport(
            grid=None,
            vertical_candidate_count=len(vertical_groups),
            horizontal_candidate_count=len(horizontal_groups),
            reason=f"{reason} Candidate bands did not produce complete crop regions.",
        )

    confidence = min(vertical_confidence, horizontal_confidence)
    grid = DetectedGrid(
        rows=rows,
        columns=columns,
        row_boundaries=row_boundaries,
        column_boundaries=column_boundaries,
        horizontal_dividers=[(start, end) for start, end, _score in horizontal_groups],
        vertical_dividers=[(start, end) for start, end, _score in vertical_groups],
        confidence=confidence,
    )

    if confidence < MIN_DETECTION_CONFIDENCE:
        reason = (
            f"{reason} Possible grid detected with low confidence "
            f"({confidence:.2f})."
        )
    else:
        reason = f"{reason} Grid confidence: {confidence:.2f}."

    return DetectionReport(
        grid=grid,
        vertical_candidate_count=len(vertical_groups),
        horizontal_candidate_count=len(horizontal_groups),
        reason=reason,
    )


def detect_grid(image: Image.Image) -> DetectedGrid | None:
    """Detect a 2-4 row/column collage grid from full-resolution dividers."""
    return analyze_grid_detection(image).grid


def save_image_tiles(
    image: Image.Image,
    output_folder: Path,
    base_name: str,
    rows: int,
    columns: int,
    trim_dividers: bool = True,
    row_boundaries: list[tuple[int, int]] | None = None,
    column_boundaries: list[tuple[int, int]] | None = None,
) -> list[SavedTile]:
    """Split an image into tiles and save each tile as a numbered PNG."""
    image_width, image_height = image.size

    using_detected_boundaries = has_detected_boundaries(row_boundaries, column_boundaries)
    if column_boundaries is None:
        column_boundaries = tile_boundaries(image_width, columns)
    if row_boundaries is None:
        row_boundaries = tile_boundaries(image_height, rows)
    if len(column_boundaries) != columns or len(row_boundaries) != rows:
        raise ValueError("Boundary counts must match the selected grid.")

    output_folder.mkdir(parents=True, exist_ok=True)

    saved_tiles: list[SavedTile] = []
    tile_number = 1
    for row, (upper, lower) in enumerate(row_boundaries):
        for column, (left, right) in enumerate(column_boundaries):
            # Crop coordinates are based on the original image, not the preview.
            tile = image.crop((left, upper, right, lower))
            if trim_dividers and not using_detected_boundaries:
                tile = trim_divider_borders(
                    tile,
                    trim_left=column > 0,
                    trim_top=row > 0,
                    trim_right=column < columns - 1,
                    trim_bottom=row < rows - 1,
                )

            output_path = output_folder / f"{base_name}_{tile_number:02d}.png"
            tile.save(output_path, format="PNG")
            saved_tiles.append(SavedTile(output_path, tile.size))
            tile_number += 1

    return saved_tiles


def find_supported_images(folder: Path) -> list[Path]:
    """Return supported image files directly inside a folder."""
    return sorted(
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def process_image_folder(
    input_folder: Path,
    output_folder: Path,
    rows: int,
    columns: int,
    trim_dividers: bool = True,
    detect_automatically: bool = False,
) -> tuple[int, int, list[str], list[str]]:
    """Split every supported image in a folder and report successes/errors."""
    image_paths = find_supported_images(input_folder)
    processed_count = 0
    saved_count = 0
    errors: list[str] = []
    tile_dimensions: list[str] = []

    for image_path in image_paths:
        try:
            with Image.open(image_path) as image:
                image.load()
                target_folder = output_folder / image_path.stem
                row_boundaries = None
                column_boundaries = None
                image_rows = rows
                image_columns = columns
                if detect_automatically:
                    detection_report = analyze_grid_detection(image)
                    detected_grid = detection_report.grid
                    if detected_grid is None:
                        raise ValueError(
                            f"could not detect a supported grid. {detection_report.reason}"
                        )
                    if detected_grid.confidence < MIN_DETECTION_CONFIDENCE:
                        raise ValueError(
                            (
                                "low-confidence automatic detection; review manually. "
                                f"{detection_report.reason}"
                            )
                        )
                    image_rows = detected_grid.rows
                    image_columns = detected_grid.columns
                    row_boundaries = detected_grid.row_boundaries
                    column_boundaries = detected_grid.column_boundaries

                saved_tiles = save_image_tiles(
                    image,
                    target_folder,
                    image_path.stem,
                    image_rows,
                    image_columns,
                    trim_dividers,
                    row_boundaries,
                    column_boundaries,
                )
        except ValueError as exc:
            errors.append(f"{image_path.name}: {exc}")
            continue
        except OSError as exc:
            errors.append(f"{image_path.name}: {exc}")
            continue

        processed_count += 1
        saved_count += len(saved_tiles)
        tile_dimensions.extend(
            f"{image_path.stem}/{tile.path.name}: {tile.size[0]} x {tile.size[1]}"
            for tile in saved_tiles
        )

    return processed_count, saved_count, errors, tile_dimensions


class ToolTip:
    """Small tooltip for Tkinter widgets."""

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self.widget = widget
        self.text = text
        self.window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, _event: tk.Event) -> None:
        if self.window is not None:
            return

        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        self.window.wm_geometry(f"+{x}+{y}")
        label = ttk.Label(
            self.window,
            text=self.text,
            background="#ffffe0",
            relief="solid",
            borderwidth=1,
            padding=(6, 3),
            wraplength=260,
        )
        label.pack()

    def _hide(self, _event: tk.Event) -> None:
        if self.window is not None:
            self.window.destroy()
            self.window = None


class WallpaperGridSplitterApp:
    """Main application window and UI event coordinator."""

    def __init__(self) -> None:
        settings = load_settings()
        saved_grid = settings.get("grid_choice", "2 x 2")
        if saved_grid not in GRID_OPTIONS:
            saved_grid = "2 x 2"

        self.root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.minsize(900, 620)
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.window_icon: tk.PhotoImage | None = None

        self.grid_choice = tk.StringVar(value=saved_grid)
        self.trim_divider_borders = tk.BooleanVar(value=True)
        self.detect_grid_automatically = tk.BooleanVar(value=False)
        self.detected_grid_text = tk.StringVar(value="")
        self.status_text = tk.StringVar(value="Choose an image to begin.")
        self.image_path: Path | None = None
        self.input_folder: Path | None = None
        self.output_folder = self._restore_output_folder(settings.get("output_folder"))
        self.original_image: Image.Image | None = None
        self.detected_grid: DetectedGrid | None = None
        self.detection_report: DetectionReport | None = None
        self.preview_photo: ImageTk.PhotoImage | None = None
        self.preview_bounds: tuple[int, int, int, int] | None = None

        self._build_ui()
        self._set_window_icon()
        self._enable_drag_and_drop()
        if self.output_folder is not None:
            self.status_text.set(f"Output folder: {self.output_folder}")

    def _restore_output_folder(self, folder_text: str | None) -> Path | None:
        """Restore the previous output folder when it still exists."""
        if not folder_text:
            return None

        folder = Path(folder_text)
        if folder.is_dir():
            return folder

        return None

    def _build_ui(self) -> None:
        """Create the static window layout."""
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = ttk.Frame(self.root, padding=(16, 14, 16, 8))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        title = ttk.Label(header, text=APP_TITLE, font=("TkDefaultFont", 18, "bold"))
        title.grid(row=0, column=0, sticky="w")

        main = ttk.Frame(self.root, padding=16)
        main.grid(row=1, column=0, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=0)
        main.rowconfigure(0, weight=1)

        preview_frame = ttk.LabelFrame(main, text="Preview", padding=10)
        preview_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            preview_frame,
            background="#202124",
            highlightthickness=0,
            width=640,
            height=440,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_canvas.create_text(
            320,
            220,
            text="Drop or browse for a PNG/JPG image",
            fill="#f1f3f4",
            font=("TkDefaultFont", 14),
        )
        self.preview_canvas.bind("<Configure>", lambda _event: self._render_preview())

        controls = ttk.LabelFrame(main, text="Controls", padding=12)
        controls.grid(row=0, column=1, sticky="ns")

        ttk.Label(controls, text="Grid size").grid(row=0, column=0, sticky="w")
        self.grid_menu = ttk.OptionMenu(
            controls,
            self.grid_choice,
            self.grid_choice.get(),
            *GRID_OPTIONS.keys(),
            command=lambda _choice: self._render_preview(),
        )
        self.grid_menu.grid(row=1, column=0, sticky="ew", pady=(4, 10))
        ToolTip(self.grid_menu, "Manual grid size used when automatic detection is off.")

        auto_detect_check = ttk.Checkbutton(
            controls,
            text="Detect grid automatically",
            variable=self.detect_grid_automatically,
            command=self._on_auto_detect_toggle,
        )
        auto_detect_check.grid(row=2, column=0, sticky="w", pady=(0, 14))
        ToolTip(auto_detect_check, "Detect divider bands and crop by their positions.")

        ttk.Label(
            controls,
            textvariable=self.detected_grid_text,
            wraplength=180,
        ).grid(row=3, column=0, sticky="w", pady=(0, 14))

        trim_check = ttk.Checkbutton(
            controls,
            text="Trim divider borders",
            variable=self.trim_divider_borders,
        )
        trim_check.grid(row=4, column=0, sticky="w", pady=(0, 14))
        ToolTip(trim_check, "Remove thin divider pixels from manual grid splits.")

        browse_button = ttk.Button(controls, text="Browse Image", command=self._browse_image)
        browse_button.grid(
            row=5,
            column=0,
            sticky="ew",
        )
        ToolTip(browse_button, "Choose a single PNG or JPG collage image.")

        folder_button = ttk.Button(
            controls,
            text="Choose Image Folder",
            command=self._choose_input_folder,
        )
        folder_button.grid(
            row=6,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )
        ToolTip(folder_button, "Choose a folder for batch image processing.")

        output_button = ttk.Button(
            controls,
            text="Choose Output Folder",
            command=self._choose_output_folder,
        )
        output_button.grid(
            row=7,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )
        ToolTip(output_button, "Choose where exported PNG panels will be saved.")

        split_image_button = ttk.Button(
            controls,
            text="Split Image",
            command=self._split_image,
        )
        split_image_button.grid(
            row=8,
            column=0,
            sticky="ew",
            pady=(18, 0),
        )
        ToolTip(split_image_button, "Export the selected image into wallpaper panels.")

        split_folder_button = ttk.Button(
            controls,
            text="Split Folder",
            command=self._split_folder,
        )
        split_folder_button.grid(
            row=9,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )
        ToolTip(split_folder_button, "Process each supported image in the selected folder.")

        status = ttk.Label(self.root, textvariable=self.status_text, padding=(16, 8))
        status.grid(row=2, column=0, sticky="ew")

    def _set_window_icon(self) -> None:
        """Use the packaged PNG icon when it is available."""
        icon_path = resource_path(f"{ASSETS_DIR}/icon.png")
        if not icon_path.is_file():
            return

        try:
            self.window_icon = tk.PhotoImage(file=str(icon_path))
            self.root.iconphoto(True, self.window_icon)
        except tk.TclError:
            self.window_icon = None

    def _enable_drag_and_drop(self) -> None:
        """Register file-drop handling when tkinterdnd2 is installed."""
        if DND_FILES is None:
            self.status_text.set(
                "Choose an image to begin. Install tkinterdnd2 for drag and drop."
            )
            return

        self.preview_canvas.drop_target_register(DND_FILES)
        self.preview_canvas.dnd_bind("<<Drop>>", self._handle_drop)
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self._handle_drop)

    def _handle_drop(self, event: tk.Event) -> None:
        """Load a dropped image or select a dropped folder for batch processing."""
        dropped_paths = self.root.tk.splitlist(event.data)
        if not dropped_paths:
            return

        path = Path(dropped_paths[0])
        if path.is_dir():
            self._set_input_folder(path)
        else:
            self._load_image(path)

    def _browse_image(self) -> None:
        """Open a file picker and load the selected image."""
        selected = filedialog.askopenfilename(
            title="Choose wallpaper image",
            filetypes=(
                ("Image files", "*.png *.jpg *.jpeg"),
                ("PNG files", "*.png"),
                ("JPEG files", "*.jpg *.jpeg"),
                ("All files", "*.*"),
            ),
        )
        if selected:
            self._load_image(Path(selected))

    def _choose_input_folder(self) -> None:
        """Open a folder picker for batch image processing."""
        selected = filedialog.askdirectory(title="Choose folder of collage images")
        if selected:
            self._set_input_folder(Path(selected))

    def _set_input_folder(self, folder: Path) -> None:
        """Store a batch folder and preview its first supported image."""
        try:
            image_paths = find_supported_images(folder)
        except OSError as exc:
            messagebox.showerror("Folder error", f"Could not open the folder:\n{exc}")
            return

        self.input_folder = folder
        if not image_paths:
            self.status_text.set(f"No PNG/JPG images found in {folder}")
            messagebox.showerror(
                "No images",
                "The selected folder does not contain PNG or JPG images.",
            )
            return

        self._load_image(image_paths[0])
        self.status_text.set(f"Folder selected: {folder} ({len(image_paths)} images)")

    def _choose_output_folder(self) -> None:
        """Open a folder picker for the split image output location."""
        selected = filedialog.askdirectory(title="Choose output folder")
        if selected:
            self.output_folder = Path(selected)
            self.status_text.set(f"Output folder: {self.output_folder}")

    def _on_auto_detect_toggle(self) -> None:
        """Enable or disable automatic grid detection controls."""
        if self.detect_grid_automatically.get():
            self.grid_menu.configure(state="disabled")
            self._update_detected_grid()
            self._render_preview()
        else:
            self.grid_menu.configure(state="normal")
            self.detected_grid = None
            self.detection_report = None
            self.detected_grid_text.set("")
            self._render_preview()

    def _update_detected_grid(self) -> None:
        """Refresh automatic grid detection for the currently loaded image."""
        if self.original_image is None:
            self.detected_grid = None
            self.detection_report = None
            self.detected_grid_text.set("")
            return

        self.detection_report = analyze_grid_detection(self.original_image)
        self.detected_grid = self.detection_report.grid
        if self.detected_grid is None:
            self.detected_grid_text.set(
                f"Grid detection failed. {self.detection_report.reason}"
            )
            return

        if self.detected_grid.confidence < MIN_DETECTION_CONFIDENCE:
            label = (
                f"Possible grid detected: {self.detected_grid.columns} columns × "
                f"{self.detected_grid.rows} rows - confidence low."
            )
        else:
            label = (
                f"Detected grid: {self.detected_grid.columns} columns × "
                f"{self.detected_grid.rows} rows"
            )
        self.detected_grid_text.set(f"{label} {self.detection_report.reason}")

    def _load_image(self, path: Path) -> None:
        """Validate and open an image file for preview and splitting."""
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            messagebox.showerror(
                "Unsupported file",
                "Please choose a PNG or JPG image.",
            )
            return

        try:
            image = Image.open(path)
            image.load()
        except OSError as exc:
            messagebox.showerror("Image error", f"Could not open the image:\n{exc}")
            return

        self.image_path = path
        self.original_image = image
        if self.detect_grid_automatically.get():
            self._update_detected_grid()
        self.status_text.set(f"Loaded {path.name} ({image.width} x {image.height})")
        self._render_preview()

    def _render_preview(self) -> None:
        """Draw the selected image scaled to fit the preview canvas."""
        self.preview_canvas.delete("all")

        if self.original_image is None:
            self.preview_canvas.create_text(
                max(self.preview_canvas.winfo_width() // 2, 1),
                max(self.preview_canvas.winfo_height() // 2, 1),
                text="Drop or browse for a PNG/JPG image",
                fill="#f1f3f4",
                font=("TkDefaultFont", 14),
            )
            self.preview_bounds = None
            return

        canvas_width = max(self.preview_canvas.winfo_width(), 1)
        canvas_height = max(self.preview_canvas.winfo_height(), 1)
        image_width, image_height = self.original_image.size
        scale = min(canvas_width / image_width, canvas_height / image_height)
        preview_size = (
            max(int(image_width * scale), 1),
            max(int(image_height * scale), 1),
        )

        preview = self.original_image.copy()
        preview.thumbnail(preview_size, Image.Resampling.LANCZOS)
        self.preview_photo = ImageTk.PhotoImage(preview)

        x = (canvas_width - preview.width) // 2
        y = (canvas_height - preview.height) // 2
        self.preview_bounds = (x, y, preview.width, preview.height)
        self.preview_canvas.create_image(x, y, image=self.preview_photo, anchor="nw")
        self._draw_grid_lines()

    def _draw_grid_lines(self) -> None:
        """Draw the selected row/column guide lines over the preview."""
        if self.preview_bounds is None:
            return

        x, y, width, height = self.preview_bounds
        right = x + width
        bottom = y + height
        if self.detect_grid_automatically.get() and self.detected_grid is not None:
            image_width, image_height = self.original_image.size
            for divider_start, divider_end in self.detected_grid.vertical_dividers:
                for divider_x in (divider_start, divider_end):
                    line_x = x + (width * divider_x / image_width)
                    self.preview_canvas.create_line(
                        line_x,
                        y,
                        line_x,
                        bottom,
                        fill="#57d9ff",
                        width=2,
                    )

            for divider_start, divider_end in self.detected_grid.horizontal_dividers:
                for divider_y in (divider_start, divider_end):
                    line_y = y + (height * divider_y / image_height)
                    self.preview_canvas.create_line(
                        x,
                        line_y,
                        right,
                        line_y,
                        fill="#57d9ff",
                        width=2,
                    )
            return

        rows, columns = GRID_OPTIONS[self.grid_choice.get()]

        for column in range(1, columns):
            line_x = x + (width * column / columns)
            self.preview_canvas.create_line(
                line_x,
                y,
                line_x,
                bottom,
                fill="#ffdd57",
                width=2,
            )

        for row in range(1, rows):
            line_y = y + (height * row / rows)
            self.preview_canvas.create_line(
                x,
                line_y,
                right,
                line_y,
                fill="#ffdd57",
                width=2,
            )

    def _split_plan(
        self,
        image: Image.Image,
        confirm_low_confidence: bool,
    ) -> tuple[int, int, list[tuple[int, int]] | None, list[tuple[int, int]] | None] | None:
        """Return rows, columns, and optional detected crop boundaries."""
        if not self.detect_grid_automatically.get():
            rows, columns = GRID_OPTIONS[self.grid_choice.get()]
            return rows, columns, None, None

        self.detection_report = analyze_grid_detection(image)
        detected_grid = self.detection_report.grid
        self.detected_grid = detected_grid
        if detected_grid is None:
            messagebox.showerror(
                "Grid detection failed",
                (
                    "Could not detect a supported collage grid in this image.\n\n"
                    f"{self.detection_report.reason}"
                ),
            )
            return None

        detected_label = f"{detected_grid.columns} columns × {detected_grid.rows} rows"
        self.detected_grid_text.set(
            f"Detected grid: {detected_label}. {self.detection_report.reason}"
        )
        if (
            confirm_low_confidence
            and detected_grid.confidence < MIN_DETECTION_CONFIDENCE
            and not messagebox.askyesno(
                "Possible grid detected",
                (
                    f"Possible grid detected: {detected_grid.columns} columns × "
                    f"{detected_grid.rows} rows - confidence low.\n\n"
                    f"{self.detection_report.reason}\n\n"
                    "Use these lines?"
                ),
            )
        ):
            return None

        return (
            detected_grid.rows,
            detected_grid.columns,
            detected_grid.row_boundaries,
            detected_grid.column_boundaries,
        )

    def _split_image(self) -> None:
        """Split the original image into the selected grid and save PNG files."""
        if self.original_image is None or self.image_path is None:
            messagebox.showerror("No image", "Please choose an image first.")
            return

        if self.output_folder is None:
            messagebox.showerror("No output folder", "Please choose an output folder.")
            return

        image_width, image_height = self.original_image.size

        base_name = self.image_path.stem
        split_plan = self._split_plan(self.original_image, confirm_low_confidence=True)
        if split_plan is None:
            return
        rows, columns, row_boundaries, column_boundaries = split_plan

        try:
            saved_tiles = save_image_tiles(
                self.original_image,
                self.output_folder,
                base_name,
                rows,
                columns,
                self.trim_divider_borders.get(),
                row_boundaries,
                column_boundaries,
            )
        except ValueError:
            messagebox.showerror(
                "Image size mismatch",
                (
                    "The image dimensions must be at least as large as the selected grid.\n\n"
                    f"Image: {image_width} x {image_height}\n"
                    f"Grid: {columns} columns x {rows} rows"
                ),
            )
            return
        except OSError as exc:
            messagebox.showerror("Save error", f"Could not save the split images:\n{exc}")
            return

        total_tiles = len(saved_tiles)
        dimensions = "\n".join(
            f"{tile.path.name}: {tile.size[0]} x {tile.size[1]}"
            for tile in saved_tiles
        )
        self.status_text.set(f"Saved {total_tiles} PNG files to {self.output_folder}")
        messagebox.showinfo(
            "Split complete",
            (
                f"Saved {total_tiles} PNG files to:\n{self.output_folder}"
                f"\n\nTile dimensions:\n{dimensions}"
            ),
        )

    def _split_folder(self) -> None:
        """Split every supported image in the selected folder."""
        if self.input_folder is None:
            messagebox.showerror("No input folder", "Please choose an image folder.")
            return

        if self.output_folder is None:
            messagebox.showerror("No output folder", "Please choose an output folder.")
            return

        rows, columns = GRID_OPTIONS[self.grid_choice.get()]
        if self.detect_grid_automatically.get() and self.original_image is not None:
            split_plan = self._split_plan(
                self.original_image,
                confirm_low_confidence=True,
            )
            if split_plan is None:
                return

        try:
            (
                processed_count,
                saved_count,
                errors,
                tile_dimensions,
            ) = process_image_folder(
                self.input_folder,
                self.output_folder,
                rows,
                columns,
                self.trim_divider_borders.get(),
                self.detect_grid_automatically.get(),
            )
        except OSError as exc:
            messagebox.showerror(
                "Folder error",
                f"Could not process the selected folder:\n{exc}",
            )
            return

        if processed_count == 0 and not errors:
            messagebox.showerror(
                "No images",
                "The selected folder does not contain PNG or JPG images.",
            )
            return

        summary = (
            f"Processed {processed_count} images and saved {saved_count} PNG files."
        )
        if tile_dimensions:
            summary += "\n\nTile dimensions:\n" + "\n".join(tile_dimensions)
        if errors:
            shown_errors = "\n".join(errors[:8])
            remaining = len(errors) - 8
            if remaining > 0:
                shown_errors += f"\n...and {remaining} more."
            summary += f"\n\nSkipped {len(errors)} images:\n{shown_errors}"

        self.status_text.set(summary.splitlines()[0])
        messagebox.showinfo("Folder split complete", summary)

    def run(self) -> None:
        """Start Tkinter's event loop."""
        self.root.mainloop()

    def _close(self) -> None:
        """Save settings before closing the application."""
        try:
            save_settings(self.grid_choice.get(), self.output_folder)
        except OSError as exc:
            messagebox.showerror("Settings error", f"Could not save settings:\n{exc}")
            return

        self.root.destroy()


def main() -> None:
    """Start the desktop application."""
    app = WallpaperGridSplitterApp()
    app.run()


if __name__ == "__main__":
    main()
