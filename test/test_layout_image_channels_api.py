import base64
import io
import unittest

from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app


class LayoutImageChannelsAPITests(unittest.TestCase):
    def test_base64_matches_uploaded_image_for_supported_png_modes(self):
        client = TestClient(app, raise_server_exceptions=False)
        for mode, color in (
            ("RGB", (230, 30, 70)),
            ("RGBA", (230, 30, 70, 255)),
            ("RGBA", (230, 30, 70, 0)),
            ("L", 80),
            ("LA", (80, 128)),
        ):
            stream = io.BytesIO()
            Image.new(mode, (295, 413), color).save(stream, format="PNG")
            image_bytes = stream.getvalue()
            encoded = base64.b64encode(image_bytes).decode()
            for kb in (None, 200):
                with self.subTest(mode=mode, color=color, kb=kb):
                    data = {"dpi": "300"}
                    if kb is not None:
                        data["kb"] = str(kb)
                    uploaded = client.post(
                        "/generate_layout_photos",
                        data=data,
                        files={"input_image": ("input.png", image_bytes, "image/png")},
                    )
                    self.assertEqual(uploaded.status_code, 200, uploaded.text)
                    for prefix in ("", "data:image/png;base64,"):
                        response = client.post(
                            "/generate_layout_photos",
                            data={**data, "input_image_base64": prefix + encoded},
                        )
                        self.assertEqual(response.status_code, 200, response.text)
                        self.assertTrue(response.json()["status"])
                        outputs = []
                        for result in (uploaded, response):
                            payload = result.json()["image_base64"].split(",", 1)[1]
                            output = Image.open(io.BytesIO(base64.b64decode(payload)))
                            self.assertEqual(output.size, (1795, 1205))
                            self.assertAlmostEqual(output.info["dpi"][0], 300, delta=1)
                            self.assertNotEqual(
                                output.convert("RGB").getextrema(),
                                ((255, 255), (255, 255), (255, 255)),
                            )
                            outputs.append(output.convert("RGB").tobytes())
                        self.assertEqual(*outputs)


if __name__ == "__main__":
    unittest.main()
