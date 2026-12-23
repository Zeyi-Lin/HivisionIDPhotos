import base64
import io
import unittest

from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app


class BackgroundRenderAPITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, raise_server_exceptions=False)
        stream = io.BytesIO()
        Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(stream, format="PNG")
        self.image = stream.getvalue()

    def request(self, render, use_base64):
        data = {"color": "ff0000"}
        if render is not None:
            data["render"] = str(render)
        if use_base64:
            data["input_image_base64"] = base64.b64encode(self.image).decode()
            return self.client.post("/add_background", data=data)
        return self.client.post(
            "/add_background",
            data=data,
            files={"input_image": ("input.png", self.image, "image/png")},
        )

    def test_invalid_modes_are_rejected(self):
        for use_base64 in (False, True):
            for render in (-4, -3, -2, -1, 3, 100):
                with self.subTest(render=render, use_base64=use_base64):
                    response = self.request(render, use_base64)
                    self.assertEqual(response.status_code, 422, response.text)
                    self.assertEqual(
                        response.json()["detail"][0]["loc"], ["body", "render"]
                    )

    def test_supported_modes_and_default_still_render(self):
        for use_base64 in (False, True):
            outputs = {}
            for render in (None, 0, 1, 2):
                with self.subTest(render=render, use_base64=use_base64):
                    response = self.request(render, use_base64)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertTrue(response.json()["status"])
                    encoded = response.json()["image_base64"].split(",", 1)[1]
                    image = Image.open(io.BytesIO(base64.b64decode(encoded)))
                    self.assertEqual(image.size, (16, 16))
                    outputs[render] = image.convert("RGB").tobytes()
            self.assertEqual(outputs[None], outputs[0])
            self.assertEqual(len(set(outputs.values())), 3)


if __name__ == "__main__":
    unittest.main()
