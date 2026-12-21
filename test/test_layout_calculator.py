import unittest

import cv2
import numpy as np

from hivision.creator.layout_calculator import generate_layout_image


class LayoutResizeTests(unittest.TestCase):
    def test_resize_each_dimension_before_placing_photos(self):
        for shape in [(4, 7), (4, 2), (2, 5), (2, 7), (4, 5)]:
            for rotated in [False, True]:
                with self.subTest(shape=shape, rotated=rotated):
                    image = np.arange(shape[0] * shape[1] * 3, dtype=np.uint8)
                    image = image.reshape((*shape, 3))
                    expected = cv2.resize(image, (5, 4))
                    if rotated:
                        expected = cv2.flip(cv2.transpose(expected), 0)

                    result = generate_layout_image(
                        image,
                        [[2, 3], [12, 3]],
                        rotated,
                        width=5,
                        height=4,
                        LAYOUT_WIDTH=24,
                        LAYOUT_HEIGHT=16,
                    )

                    for x, y in [(2, 3), (12, 3)]:
                        np.testing.assert_array_equal(
                            result[
                                y : y + expected.shape[0], x : x + expected.shape[1]
                            ],
                            expected,
                        )
                    np.testing.assert_array_equal(result[0, 0], [255, 255, 255])
                    self.assertEqual(result.shape, (16, 24, 3))


if __name__ == "__main__":
    unittest.main()
