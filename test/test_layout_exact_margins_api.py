import base64
import io
import unittest

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app


class LayoutExactMarginsAPITests(unittest.TestCase):
    def test_photos_that_fit_exactly_within_margins_are_included(self):
        client = TestClient(app)
        for height, width, count in (
            (413, 307, 10),
            (307, 413, 10),
            (1105, 413, 3),
            (413, 1105, 3),
            (1105, 1655, 1),
            (1655, 1105, 1),
            (413, 1655, 2),
            (1655, 413, 2),
            (413, 295, 10),
            (413, 309, 9),
            (1106, 1655, 0),
            (1105, 1656, 0),
            (1104, 1654, 1),
        ):
            stream = io.BytesIO()
            Image.new("RGB", (width, height), (230, 30, 70)).save(stream, format="PNG")
            image_bytes = stream.getvalue()
            for encoded in (False, True):
                with self.subTest(height=height, width=width, encoded=encoded):
                    data = {"height": str(height), "width": str(width)}
                    files = None
                    if encoded:
                        data["input_image_base64"] = base64.b64encode(
                            image_bytes
                        ).decode()
                    else:
                        files = {"input_image": ("input.png", image_bytes, "image/png")}
                    response = client.post(
                        "/generate_layout_photos", data=data, files=files
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertTrue(response.json()["status"])
                    payload = response.json()["image_base64"].split(",", 1)[1]
                    output = Image.open(io.BytesIO(base64.b64decode(payload)))
                    self.assertEqual(output.size, (1795, 1205))
                    self.assertAlmostEqual(output.info["dpi"][0], 300, delta=1)
                    mask = np.any(np.asarray(output.convert("RGB")) != 255, axis=2)
                    components, _, stats, _ = cv2.connectedComponentsWithStats(
                        mask.astype(np.uint8)
                    )
                    self.assertEqual(components - 1, count)
                    for x, y, w, h, area in stats[1:]:
                        self.assertGreaterEqual(x, 70)
                        self.assertGreaterEqual(y, 50)
                        self.assertLessEqual(x + w, 1795 - 70)
                        self.assertLessEqual(y + h, 1205 - 50)
                        self.assertIn((w, h), ((width, height), (height, width)))
                        self.assertEqual(area, width * height)


if __name__ == "__main__":
    unittest.main()
