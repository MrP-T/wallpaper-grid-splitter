import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from main import (
    DetectedGrid,
    DetectionReport,
    analyze_grid_detection,
    default_settings_path,
    detect_grid,
    process_image_folder,
    resource_path,
    save_image_tiles,
)


PANEL_COLORS = [
    (180, 40, 40),
    (40, 150, 70),
    (40, 80, 190),
    (190, 160, 40),
    (130, 50, 170),
    (35, 150, 160),
    (110, 70, 30),
    (70, 70, 70),
]


def generated_collage(
    columns: int,
    rows: int,
    panel_width: int = 18,
    panel_height: int = 16,
    divider_width: int = 1,
    divider_color: tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    width = (columns * panel_width) + ((columns - 1) * divider_width)
    height = (rows * panel_height) + ((rows - 1) * divider_width)
    image = Image.new("RGB", (width, height), divider_color)

    color_index = 0
    for row in range(rows):
        for column in range(columns):
            left = column * (panel_width + divider_width)
            upper = row * (panel_height + divider_width)
            color = PANEL_COLORS[color_index % len(PANEL_COLORS)]
            color_index += 1
            for x in range(left, left + panel_width):
                for y in range(upper, upper + panel_height):
                    image.putpixel((x, y), color)

    return image


def interrupt_dividers(image: Image.Image, divider_color: tuple[int, int, int]) -> None:
    """Add short content-coloured interruptions to divider lines."""
    width, height = image.size
    for x in range(width // 3, width // 3 + 4):
        for y in range(height):
            if image.getpixel((x, y)) == divider_color:
                image.putpixel((x, y), PANEL_COLORS[0])
    for y in range(height // 2, height // 2 + 3):
        for x in range(width):
            if image.getpixel((x, y)) == divider_color:
                image.putpixel((x, y), PANEL_COLORS[1])


class SaveImageTilesTests(unittest.TestCase):
    def test_default_settings_path_uses_linux_config_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict("os.environ", {"XDG_CONFIG_HOME": temp_dir}):
                with patch("sys.platform", "linux"):
                    self.assertEqual(
                        default_settings_path(),
                        Path(temp_dir) / "Wallpaper Grid Splitter" / "settings.json",
                    )

    def test_resource_path_uses_pyinstaller_extract_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch("sys._MEIPASS", temp_dir, create=True):
                self.assertEqual(
                    resource_path("assets/icon.png"),
                    Path(temp_dir) / "assets/icon.png",
                )

    def test_automatic_batch_skips_low_confidence_detection(self) -> None:
        image = generated_collage(columns=2, rows=2)
        low_confidence_grid = DetectedGrid(
            rows=2,
            columns=2,
            row_boundaries=[(0, 16), (17, 33)],
            column_boundaries=[(0, 18), (19, 37)],
            horizontal_dividers=[(16, 17)],
            vertical_dividers=[(18, 19)],
            confidence=0.2,
        )
        low_confidence_report = DetectionReport(
            grid=low_confidence_grid,
            vertical_candidate_count=1,
            horizontal_candidate_count=1,
            reason=(
                "Candidates found: 1 vertical, 1 horizontal. "
                "Possible grid detected with low confidence (0.20)."
            ),
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            input_folder = Path(temp_dir) / "input"
            output_folder = Path(temp_dir) / "output"
            input_folder.mkdir()
            image.save(input_folder / "collage.png")

            with patch("main.analyze_grid_detection", return_value=low_confidence_report):
                processed_count, saved_count, errors, tile_dimensions = process_image_folder(
                    input_folder,
                    output_folder,
                    rows=2,
                    columns=2,
                    trim_dividers=True,
                    detect_automatically=True,
                )

        self.assertEqual(processed_count, 0)
        self.assertEqual(saved_count, 0)
        self.assertEqual(tile_dimensions, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("low-confidence automatic detection", errors[0])

    def assert_detected_split_keeps_content_and_removes_dividers(
        self,
        divider_width: int,
    ) -> None:
        image = generated_collage(
            columns=3,
            rows=2,
            panel_width=18,
            panel_height=16,
            divider_width=divider_width,
        )
        detected_grid = detect_grid(image)
        self.assertIsNotNone(detected_grid)

        with tempfile.TemporaryDirectory() as temp_dir:
            saved_tiles = save_image_tiles(
                image,
                Path(temp_dir),
                f"divider-{divider_width}",
                rows=detected_grid.rows,
                columns=detected_grid.columns,
                trim_dividers=True,
                row_boundaries=detected_grid.row_boundaries,
                column_boundaries=detected_grid.column_boundaries,
            )

            self.assertEqual([tile.size for tile in saved_tiles], [(18, 16)] * 6)
            for tile, expected_color in zip(saved_tiles, PANEL_COLORS):
                with Image.open(tile.path) as output:
                    self.assertEqual(output.size, (18, 16))
                    self.assertEqual(set(output.getdata()), {expected_color})

    def test_detected_crop_removes_1_pixel_divider_without_losing_content(self) -> None:
        self.assert_detected_split_keeps_content_and_removes_dividers(divider_width=1)

    def test_detected_crop_removes_2_pixel_divider_without_losing_content(self) -> None:
        self.assert_detected_split_keeps_content_and_removes_dividers(divider_width=2)

    def test_detected_crop_removes_3_pixel_divider_without_losing_content(self) -> None:
        self.assert_detected_split_keeps_content_and_removes_dividers(divider_width=3)

    def test_detected_crop_removes_wider_divider_without_losing_content(self) -> None:
        self.assert_detected_split_keeps_content_and_removes_dividers(divider_width=5)

    def test_detected_crop_does_not_trim_near_white_content_edges(self) -> None:
        image = generated_collage(columns=2, rows=2, divider_width=3)
        near_white_content = (248, 248, 248)
        for x in range(0, 18):
            for y in range(0, 16):
                image.putpixel((x, y), near_white_content)

        detected_grid = detect_grid(image)
        self.assertIsNotNone(detected_grid)

        with tempfile.TemporaryDirectory() as temp_dir:
            saved_tiles = save_image_tiles(
                image,
                Path(temp_dir),
                "near-white-content",
                rows=detected_grid.rows,
                columns=detected_grid.columns,
                trim_dividers=True,
                row_boundaries=detected_grid.row_boundaries,
                column_boundaries=detected_grid.column_boundaries,
            )

            with Image.open(saved_tiles[0].path) as output:
                self.assertEqual(output.size, (18, 16))
                self.assertEqual(set(output.getdata()), {near_white_content})

    def test_detects_generated_2_by_2_collage(self) -> None:
        image = generated_collage(columns=2, rows=2)

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (2, 2))

    def test_detects_generated_collage_with_1_pixel_dividers(self) -> None:
        image = generated_collage(columns=3, rows=2, divider_width=1)

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (3, 2))
        self.assertEqual(detected_grid.vertical_dividers, [(18, 19), (37, 38)])
        self.assertEqual(detected_grid.horizontal_dividers, [(16, 17)])

    def test_detects_generated_collage_with_2_pixel_dividers(self) -> None:
        image = generated_collage(columns=2, rows=3, divider_width=2)

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (2, 3))
        self.assertEqual(detected_grid.vertical_dividers, [(18, 20)])
        self.assertEqual(detected_grid.horizontal_dividers, [(16, 18), (34, 36)])

    def test_detects_generated_collage_with_slightly_grey_dividers(self) -> None:
        image = generated_collage(
            columns=4,
            rows=4,
            divider_width=2,
            divider_color=(220, 220, 220),
        )

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (4, 4))
        self.assertGreaterEqual(detected_grid.confidence, 0.6)

    def test_detects_generated_collage_with_dark_dividers(self) -> None:
        image = generated_collage(
            columns=3,
            rows=3,
            divider_width=2,
            divider_color=(12, 12, 12),
        )

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (3, 3))

    def test_detects_generated_collage_with_coloured_dividers(self) -> None:
        image = generated_collage(
            columns=3,
            rows=2,
            divider_width=2,
            divider_color=(150, 30, 150),
        )

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (3, 2))

    def test_detects_generated_collage_with_low_contrast_grey_dividers(self) -> None:
        image = generated_collage(
            columns=2,
            rows=3,
            divider_width=2,
            divider_color=(150, 150, 150),
        )

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (2, 3))

    def test_detects_generated_collage_with_partially_interrupted_dividers(self) -> None:
        divider_color = (230, 230, 230)
        image = generated_collage(
            columns=3,
            rows=3,
            divider_width=2,
            divider_color=divider_color,
        )
        interrupt_dividers(image, divider_color)

        detected_grid = detect_grid(image)

        self.assertIsNotNone(detected_grid)
        self.assertEqual((detected_grid.columns, detected_grid.rows), (3, 3))

    def test_detection_report_explains_failed_detection(self) -> None:
        image = Image.new("RGB", (40, 40), (80, 120, 160))

        report = analyze_grid_detection(image)

        self.assertIsNone(report.grid)
        self.assertIn("Candidates found:", report.reason)
        self.assertEqual(report.vertical_candidate_count, 0)
        self.assertEqual(report.horizontal_candidate_count, 0)

    def test_saves_using_detected_divider_boundaries(self) -> None:
        image = generated_collage(columns=3, rows=2, divider_width=2)
        detected_grid = detect_grid(image)
        self.assertIsNotNone(detected_grid)

        with tempfile.TemporaryDirectory() as temp_dir:
            saved_tiles = save_image_tiles(
                image,
                Path(temp_dir),
                "detected-test",
                rows=detected_grid.rows,
                columns=detected_grid.columns,
                trim_dividers=False,
                row_boundaries=detected_grid.row_boundaries,
                column_boundaries=detected_grid.column_boundaries,
            )

            self.assertEqual([tile.size for tile in saved_tiles], [(18, 16)] * 6)

    def test_final_row_and_column_receive_remainder_pixels(self) -> None:
        image = Image.new("RGB", (11, 10), "black")

        with tempfile.TemporaryDirectory() as temp_dir:
            saved_tiles = save_image_tiles(
                image,
                Path(temp_dir),
                "remainder-test",
                rows=3,
                columns=4,
                trim_dividers=False,
            )

            self.assertEqual(
                [tile.size for tile in saved_tiles],
                [
                    (2, 3),
                    (2, 3),
                    (2, 3),
                    (5, 3),
                    (2, 3),
                    (2, 3),
                    (2, 3),
                    (5, 3),
                    (2, 4),
                    (2, 4),
                    (2, 4),
                    (5, 4),
                ],
            )

            row_heights = [
                saved_tiles[0].size[1],
                saved_tiles[4].size[1],
                saved_tiles[8].size[1],
            ]
            column_widths = [tile.size[0] for tile in saved_tiles[:4]]
            self.assertEqual(sum(row_heights), image.height)
            self.assertEqual(sum(column_widths), image.width)

    def test_trims_white_divider_lines_from_generated_2_by_2_image(self) -> None:
        image = Image.new("RGB", (24, 24), "white")

        for x in range(0, 11):
            for y in range(0, 11):
                image.putpixel((x, y), (255, 0, 0))
        for x in range(13, 24):
            for y in range(0, 11):
                image.putpixel((x, y), (0, 255, 0))
        for x in range(0, 11):
            for y in range(13, 24):
                image.putpixel((x, y), (0, 0, 255))
        for x in range(13, 24):
            for y in range(13, 24):
                image.putpixel((x, y), (255, 255, 0))

        with tempfile.TemporaryDirectory() as temp_dir:
            saved_tiles = save_image_tiles(
                image,
                Path(temp_dir),
                "divider-test",
                rows=2,
                columns=2,
                trim_dividers=True,
            )

            self.assertEqual(
                [tile.size for tile in saved_tiles],
                [(11, 11), (11, 11), (11, 11), (11, 11)],
            )

            expected_corner_colors = [
                (255, 0, 0),
                (0, 255, 0),
                (0, 0, 255),
                (255, 255, 0),
            ]
            for tile, expected_color in zip(saved_tiles, expected_corner_colors):
                with Image.open(tile.path) as output:
                    self.assertEqual(output.size, (11, 11))
                    self.assertEqual(output.getpixel((0, 0)), expected_color)
                    self.assertEqual(output.getpixel((10, 10)), expected_color)


if __name__ == "__main__":
    unittest.main()
