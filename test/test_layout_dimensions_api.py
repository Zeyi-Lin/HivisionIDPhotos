import base64
import io
import unittest

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app


class LayoutDimensionsAPITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, raise_server_exceptions=False)
        stream = io.BytesIO()
        Image.new("RGB", (295, 413), (230, 30, 70)).save(stream, format="PNG")
        self.image_bytes = stream.getvalue()

    def request(self, dimensions, encoded):
        data = {name: str(value) for name, value in dimensions.items()}
        files = None
        if encoded:
            data["input_image_base64"] = base64.b64encode(self.image_bytes).decode()
        else:
            files = {"input_image": ("input.png", self.image_bytes, "image/png")}
        return self.client.post("/generate_layout_photos", data=data, files=files)

    def test_nonpositive_dimensions_are_validation_errors(self):
        for field in ("height", "width"):
            for value in (0, -1, -30):
                for encoded in (False, True):
                    with self.subTest(field=field, value=value, encoded=encoded):
                        response = self.request({field: value}, encoded)
                        self.assertEqual(response.status_code, 422, response.text)
                        errors = response.json()["detail"]
                        self.assertTrue(
                            any(error["loc"] == ["body", field] for error in errors)
                        )

    def test_positive_dimensions_and_defaults_still_render(self):
        for dimensions in (
            {},
            {"height": 413, "width": 295},
            {"height": 1, "width": 1},
        ):
            for encoded in (False, True):
                with self.subTest(dimensions=dimensions, encoded=encoded):
                    response = self.request(dimensions, encoded)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertTrue(response.json()["status"])
                    payload = response.json()["image_base64"].split(",", 1)[1]
                    output = Image.open(io.BytesIO(base64.b64decode(payload)))
                    self.assertEqual(output.size, (1795, 1205))
                    self.assertAlmostEqual(output.info["dpi"][0], 300, delta=1)
                    self.assertTrue(np.any(np.asarray(output.convert("RGB")) != 255))

    def test_openapi_describes_positive_dimensions_and_defaults(self):
        schema = self.client.get("/openapi.json").json()
        request = schema["paths"]["/generate_layout_photos"]["post"]["requestBody"]
        ref = request["content"]["multipart/form-data"]["schema"]["$ref"]
        properties = schema["components"]["schemas"][ref.rsplit("/", 1)[1]][
            "properties"
        ]
        for field, default in (("height", 413), ("width", 295)):
            with self.subTest(field=field):
                self.assertEqual(properties[field]["default"], default)
                self.assertEqual(properties[field]["exclusiveMinimum"], 0)


if __name__ == "__main__":
    unittest.main()
