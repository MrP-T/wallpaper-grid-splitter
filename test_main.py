import tempfile
import unittest
from pathlib import Path

from PIL import Image

from main import save_image_tiles


class SaveImageTilesTests(unittest.TestCase):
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
