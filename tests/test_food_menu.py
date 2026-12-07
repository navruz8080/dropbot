import unittest
from decimal import Decimal

from services.food_menu import FoodInputError, clean_name, parse_price, photo_ext


class FoodMenuInputTests(unittest.TestCase):
    def test_name_is_trimmed(self):
        self.assertEqual(clean_name("  Чайхона   Рохат "), "Чайхона Рохат")

    def test_empty_name_is_rejected(self):
        with self.assertRaises(FoodInputError):
            clean_name("   ")

    def test_price_accepts_comma_and_rounds(self):
        self.assertEqual(parse_price("12,5"), Decimal("12.50"))

    def test_zero_price_is_rejected(self):
        with self.assertRaises(FoodInputError):
            parse_price("0")

    def test_jpeg_extension_is_normalized(self):
        self.assertEqual(photo_ext("sign.JPEG"), ".jpg")
        with self.assertRaises(FoodInputError):
            photo_ext("menu.pdf")
