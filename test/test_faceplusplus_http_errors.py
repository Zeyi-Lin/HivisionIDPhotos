import contextlib
import io
import json
import unittest
from unittest.mock import patch

import numpy as np
import requests

from hivision import IDCreator
from hivision.creator.choose_handler import choose_handler
from hivision.error import APIError


class FacePlusPlusHTTPErrorTests(unittest.TestCase):
    def setUp(self):
        self.image = np.full((200, 150, 4), 255, dtype=np.uint8)

    def create_photo(self, status, payload):
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(payload).encode()
        response.headers["Content-Type"] = "application/json"
        creator = IDCreator()
        choose_handler(creator, face_detect_option="face_plusplus")
        with patch(
            "hivision.creator.face_detector.requests.post", return_value=response
        ) as post, patch.dict(
            "os.environ",
            {"FACE_PLUS_API_KEY": "test-key", "FACE_PLUS_API_SECRET": "test-secret"},
        ), contextlib.redirect_stdout(io.StringIO()):
            try:
                return creator(self.image, crop_only=True)
            finally:
                post.assert_called_once()

    def test_unhandled_http_status_preserves_provider_error(self):
        for status in (429, 500, 502, 503, 504):
            with self.subTest(status=status):
                message = f"provider error {status}"
                with self.assertRaises(APIError) as error:
                    self.create_photo(status, {"error_message": message})
                self.assertEqual(error.exception.status_code, status)
                self.assertIn(str(status), str(error.exception))
                self.assertIn(message, str(error.exception))

    def test_unhandled_status_without_error_message(self):
        with self.assertRaises(APIError) as error:
            self.create_photo(503, {})
        self.assertEqual(error.exception.status_code, 503)
        self.assertIn("503", str(error.exception))

    def test_existing_http_error_statuses_remain_api_errors(self):
        for status in (400, 401, 403, 413):
            with self.subTest(status=status):
                with self.assertRaises(APIError) as error:
                    self.create_photo(status, {"error_message": "existing error"})
                self.assertEqual(error.exception.status_code, status)

    def test_single_face_response_still_creates_photo(self):
        result = self.create_photo(
            200,
            {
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
            },
        )
        self.assertEqual(result.standard.shape, (413, 295, 4))


if __name__ == "__main__":
    unittest.main()
