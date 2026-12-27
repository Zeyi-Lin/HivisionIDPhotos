import base64
import io
import unittest
from unittest.mock import Mock, patch

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from deploy_api import app
from hivision import IDCreator
from hivision.creator.choose_handler import choose_handler
from hivision.error import FaceError


class FacePlusPlusFaceCountTests(unittest.TestCase):
    def setUp(self):
        self.image = np.full((200, 150, 4), 255, dtype=np.uint8)
        buffer = io.BytesIO()
        Image.fromarray(self.image).save(buffer, format="PNG")
        self.png = buffer.getvalue()

    def test_creator_reports_detected_face_count(self):
        for count in (0, 2, 5):
            with self.subTest(count=count):
                creator = IDCreator()
                choose_handler(creator, face_detect_option="face_plusplus")
                response = Mock(status_code=200)
                response.json.return_value = {"face_num": count, "faces": []}
                with patch(
                    "hivision.creator.face_detector.requests.post",
                    return_value=response,
                ), self.assertRaises(FaceError) as error:
                    creator(self.image, crop_only=True)
                self.assertEqual(error.exception.face_num, count)
                self.assertIn(str(count), str(error.exception))

    def test_crop_api_returns_face_failure_for_non_single_faces(self):
        with TestClient(app, raise_server_exceptions=False) as client:
            for count in (0, 2, 5):
                for transport in ("upload", "base64"):
                    with self.subTest(count=count, transport=transport):
                        response = Mock(status_code=200)
                        response.json.return_value = {"face_num": count, "faces": []}
                        data = {"face_detect_model": "face_plusplus"}
                        files = None
                        if transport == "upload":
                            files = {
                                "input_image": ("portrait.png", self.png, "image/png")
                            }
                        else:
                            data["input_image_base64"] = base64.b64encode(
                                self.png
                            ).decode()
                        with patch(
                            "hivision.creator.face_detector.requests.post",
                            return_value=response,
                        ) as post:
                            result = client.post(
                                "/idphoto_crop", data=data, files=files
                            )
                        post.assert_called_once()
                        self.assertEqual(result.status_code, 200, result.text)
                        self.assertEqual(result.json(), {"status": False})

    def test_crop_api_preserves_single_face_success(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "face_num": 1,
            "faces": [
                {
                    "face_rectangle": {
                        "left": 50,
                        "top": 30,
                        "width": 40,
                        "height": 50,
                    },
                    "attributes": {"headpose": {"roll_angle": 0}},
                }
            ],
        }
        with TestClient(app) as client:
            for transport in ("upload", "base64"):
                with self.subTest(transport=transport):
                    data = {"face_detect_model": "face_plusplus"}
                    files = None
                    if transport == "upload":
                        files = {"input_image": ("portrait.png", self.png, "image/png")}
                    else:
                        data["input_image_base64"] = base64.b64encode(self.png).decode()
                    with patch(
                        "hivision.creator.face_detector.requests.post",
                        return_value=response,
                    ):
                        result = client.post("/idphoto_crop", data=data, files=files)
                    self.assertEqual(result.status_code, 200)
                    self.assertTrue(result.json()["status"])
                    image = Image.open(
                        io.BytesIO(
                            base64.b64decode(
                                result.json()["image_base64_standard"].split(",", 1)[-1]
                            )
                        )
                    )
                    self.assertEqual(image.size, (295, 413))
                    self.assertIn("image_base64_hd", result.json())


if __name__ == "__main__":
    unittest.main()
