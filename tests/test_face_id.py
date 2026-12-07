"""Номер лица: стабильно и в диапазоне 0…47."""
import unittest

from services.face_id import FACE_COUNT, pick_face_id


class FaceIdTests(unittest.TestCase):
    def test_range_and_stable(self):
        self.assertEqual(FACE_COUNT, 48)
        a = pick_face_id(317295540)
        b = pick_face_id(317295540)
        self.assertEqual(a, b)
        self.assertTrue(0 <= a < FACE_COUNT)
        self.assertNotEqual(pick_face_id(1), pick_face_id(2))

    def test_negative_ids(self):
        self.assertTrue(0 <= pick_face_id(-7) < FACE_COUNT)


if __name__ == "__main__":
    unittest.main()
