"""Wallpaper Grid Splitter.

A small Tkinter desktop app that splits PNG/JPG wallpaper images into a
selected grid and saves each section as a numbered PNG file.
"""

from __future__ import annotations

import json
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
SETTINGS_PATH = Path(__file__).with_name("settings.json")
GRID_OPTIONS = {
    "2 x 2": (2, 2),
    "3 x 2": (3, 2),
    "3 x 3": (3, 3),
    "4 x 4": (4, 4),
}
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg"}
WHITE_TRIM_THRESHOLD = 245
MAX_DIVIDER_TRIM_PIXELS = 8


@dataclass(frozen=True)
class SavedTile:
    """Information about a tile saved to disk."""

    path: Path
    size: tuple[int, int]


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


def save_image_tiles(
    image: Image.Image,
    output_folder: Path,
    base_name: str,
    rows: int,
    columns: int,
    trim_dividers: bool = True,
) -> list[SavedTile]:
    """Split an image into tiles and save each tile as a numbered PNG."""
    image_width, image_height = image.size

    column_boundaries = tile_boundaries(image_width, columns)
    row_boundaries = tile_boundaries(image_height, rows)
    output_folder.mkdir(parents=True, exist_ok=True)

    saved_tiles: list[SavedTile] = []
    tile_number = 1
    for row, (upper, lower) in enumerate(row_boundaries):
        for column, (left, right) in enumerate(column_boundaries):
            # Crop coordinates are based on the original image, not the preview.
            tile = image.crop((left, upper, right, lower))
            if trim_dividers:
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
                saved_tiles = save_image_tiles(
                    image,
                    target_folder,
                    image_path.stem,
                    rows,
                    columns,
                    trim_dividers,
                )
        except ValueError:
            errors.append(
                f"{image_path.name}: dimensions are smaller than {columns} x {rows}"
            )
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


class WallpaperGridSplitterApp:
    """Main application window and UI event coordinator."""

    def __init__(self) -> None:
        settings = load_settings()
        saved_grid = settings.get("grid_choice", "2 x 2")
        if saved_grid not in GRID_OPTIONS:
            saved_grid = "2 x 2"

        self.root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
        self.root.title(APP_TITLE)
        self.root.minsize(900, 620)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self.grid_choice = tk.StringVar(value=saved_grid)
        self.trim_divider_borders = tk.BooleanVar(value=True)
        self.status_text = tk.StringVar(value="Choose an image to begin.")
        self.image_path: Path | None = None
        self.input_folder: Path | None = None
        self.output_folder = self._restore_output_folder(settings.get("output_folder"))
        self.original_image: Image.Image | None = None
        self.preview_photo: ImageTk.PhotoImage | None = None
        self.preview_bounds: tuple[int, int, int, int] | None = None

        self._build_ui()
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
        grid_menu = ttk.OptionMenu(
            controls,
            self.grid_choice,
            self.grid_choice.get(),
            *GRID_OPTIONS.keys(),
            command=lambda _choice: self._render_preview(),
        )
        grid_menu.grid(row=1, column=0, sticky="ew", pady=(4, 14))

        ttk.Checkbutton(
            controls,
            text="Trim divider borders",
            variable=self.trim_divider_borders,
        ).grid(row=2, column=0, sticky="w", pady=(0, 14))

        ttk.Button(controls, text="Browse Image", command=self._browse_image).grid(
            row=3,
            column=0,
            sticky="ew",
        )
        ttk.Button(
            controls,
            text="Choose Image Folder",
            command=self._choose_input_folder,
        ).grid(
            row=4,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )
        ttk.Button(
            controls,
            text="Choose Output Folder",
            command=self._choose_output_folder,
        ).grid(
            row=5,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )
        ttk.Button(controls, text="Split Image", command=self._split_image).grid(
            row=6,
            column=0,
            sticky="ew",
            pady=(18, 0),
        )
        ttk.Button(controls, text="Split Folder", command=self._split_folder).grid(
            row=7,
            column=0,
            sticky="ew",
            pady=(8, 0),
        )

        status = ttk.Label(self.root, textvariable=self.status_text, padding=(16, 8))
        status.grid(row=2, column=0, sticky="ew")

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

        rows, columns = GRID_OPTIONS[self.grid_choice.get()]
        x, y, width, height = self.preview_bounds
        right = x + width
        bottom = y + height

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

    def _split_image(self) -> None:
        """Split the original image into the selected grid and save PNG files."""
        if self.original_image is None or self.image_path is None:
            messagebox.showerror("No image", "Please choose an image first.")
            return

        if self.output_folder is None:
            messagebox.showerror("No output folder", "Please choose an output folder.")
            return

        rows, columns = GRID_OPTIONS[self.grid_choice.get()]
        image_width, image_height = self.original_image.size

        base_name = self.image_path.stem

        try:
            saved_tiles = save_image_tiles(
                self.original_image,
                self.output_folder,
                base_name,
                rows,
                columns,
                self.trim_divider_borders.get(),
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
