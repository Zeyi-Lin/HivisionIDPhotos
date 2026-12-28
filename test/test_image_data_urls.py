"""Data URLs must identify the format of their encoded image bytes."""

import base64
import io
import unittest

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app
from hivision.utils import bytes_2_base64, resize_image_to_kb_base64


class ImageDataURLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = np.full((40, 30, 3), 127, dtype=np.uint8)
        stream = io.BytesIO()
        Image.fromarray(cls.image).save(stream, format="PNG")
        cls.png = stream.getvalue()
        stream = io.BytesIO()
        Image.fromarray(np.full((40, 30, 4), 127, dtype=np.uint8)).save(
            stream, format="PNG"
        )
        cls.rgba = stream.getvalue()

    def assert_image_url(self, url, expected_format):
        header, payload = url.split(",", 1)
        image_bytes = base64.b64decode(payload, validate=True)
        with Image.open(io.BytesIO(image_bytes)) as image:
            self.assertEqual(image.format, expected_format)
            image.load()
        self.assertEqual(header, "data:" + Image.MIME[expected_format] + ";base64")
        return image_bytes

    def test_byte_encoder_preserves_payload(self):
        for image_format in ("PNG", "JPEG"):
            with self.subTest(image_format=image_format):
                stream = io.BytesIO()
                Image.fromarray(self.image).save(stream, format=image_format)
                image_bytes = stream.getvalue()
                self.assertEqual(
                    self.assert_image_url(bytes_2_base64(image_bytes), image_format),
                    image_bytes,
                )

    def test_resize_helper_returns_jpeg_data_urls(self):
        for mode in ("exact", "max", "min"):
            with self.subTest(mode=mode):
                target = 0.5 if mode == "min" else 5
                self.assert_image_url(
                    resize_image_to_kb_base64(self.image, target, mode=mode), "JPEG"
                )

    def test_api_output_matches_data_url_media_type(self):
        client = TestClient(app)
        for endpoint in ("set_kb", "add_background", "generate_layout_photos"):
            for transport in ("upload", "base64"):
                for sized in (True,) if endpoint == "set_kb" else (False, True):
                    with self.subTest(
                        endpoint=endpoint, transport=transport, sized=sized
                    ):
                        data = {"dpi": "150"}
                        if sized:
                            data["kb"] = "50"
                        image_bytes = (
                            self.rgba if endpoint == "add_background" else self.png
                        )
                        if transport == "base64":
                            data["input_image_base64"] = bytes_2_base64(image_bytes)
                            response = client.post("/" + endpoint, data=data)
                        else:
                            response = client.post(
                                "/" + endpoint,
                                data=data,
                                files={
                                    "input_image": (
                                        "input.png",
                                        image_bytes,
                                        "image/png",
                                    )
                                },
                            )
                        self.assertEqual(response.status_code, 200, response.text)
                        result = response.json()
                        self.assertTrue(result["status"])
                        output = self.assert_image_url(
                            result["image_base64"], "JPEG" if sized else "PNG"
                        )
                        if sized:
                            self.assertEqual(len(output), 50 * 1024)
                        with Image.open(io.BytesIO(output)) as image:
                            np.testing.assert_allclose(
                                image.info["dpi"], (150, 150), atol=0.02
                            )


if __name__ == "__main__":
    unittest.main()
