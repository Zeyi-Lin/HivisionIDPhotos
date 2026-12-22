import io
import unittest

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app


class WatermarkApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        image = Image.fromarray(np.full((160, 240, 3), 255, dtype=np.uint8))
        output = io.BytesIO()
        image.save(output, format="PNG")
        self.image = output.getvalue()

    def tearDown(self):
        self.client.close()

    def post(self, data=None, params=None):
        return self.client.post(
            "/watermark",
            data={"text": "TEST", **(data or {})},
            params=params,
            files={"input_image": ("input.png", self.image, "image/png")},
        )

    def test_form_parameters_match_legacy_query_parameters(self):
        default = self.post().json()
        self.assertTrue(default["status"])
        for name, value in {
            "size": "32",
            "opacity": "0",
            "angle": "0",
            "color": "#ff0000",
            "space": "60",
        }.items():
            with self.subTest(parameter=name):
                query = self.post(params={name: value}).json()
                form = self.post(data={name: value}).json()
                self.assertTrue(query["status"])
                self.assertTrue(form["status"])
                self.assertNotEqual(query["image_base64"], default["image_base64"])
                self.assertEqual(form["image_base64"], query["image_base64"])

    def test_form_parameter_takes_precedence(self):
        expected = self.post(params={"size": "32"}).json()
        actual = self.post(data={"size": "32"}, params={"size": "16"}).json()
        self.assertEqual(actual["image_base64"], expected["image_base64"])

    def test_invalid_numeric_parameters_are_rejected(self):
        for name in ["size", "opacity", "angle", "space"]:
            with self.subTest(parameter=name):
                self.assertEqual(self.post(data={name: "invalid"}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
