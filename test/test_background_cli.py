import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image


class BackgroundCliTests(unittest.TestCase):
    def test_rgb_colors_in_png_and_sized_jpeg(self):
        root = Path(__file__).resolve().parents[1]
        cases = [
            ((0, 0, 0, 0), "ff0000"),
            ((0, 0, 0, 0), "0000ff"),
            ((210, 30, 70, 255), "000000"),
            ((10, 40, 200, 128), "ff0000"),
            ((0, 0, 0, 0), "00ff00"),
            ((0, 0, 0, 0), "808080"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            for pixel, color in cases:
                source = directory / "input.png"
                Image.new("RGBA", (16, 16), pixel).save(source)
                alpha = pixel[3] / 255
                background = np.array(list(bytes.fromhex(color)), dtype=np.uint8)
                expected = (
                    np.array(pixel[:3]) * alpha + background * (1 - alpha)
                ).astype(np.uint8)
                for sized in [False, True]:
                    with self.subTest(pixel=pixel, color=color, sized=sized):
                        target = directory / ("output.jpg" if sized else "output.png")
                        command = [
                            sys.executable,
                            str(root / "inference.py"),
                            "-t",
                            "add_background",
                            "-i",
                            str(source),
                            "-o",
                            str(target),
                            "-c",
                            color,
                        ]
                        if sized:
                            command.extend(["-k", "10"])
                        subprocess.run(
                            command,
                            cwd=root,
                            env={**os.environ, "GRADIO_ANALYTICS_ENABLED": "False"},
                            check=True,
                            capture_output=True,
                            timeout=30,
                        )
                        with Image.open(target) as image:
                            self.assertEqual(image.size, (16, 16))
                            actual = np.array(image.convert("RGB"), dtype=int)
                        tolerance = 2 if sized else 0
                        self.assertLessEqual(np.abs(actual - expected).max(), tolerance)


if __name__ == "__main__":
    unittest.main()
