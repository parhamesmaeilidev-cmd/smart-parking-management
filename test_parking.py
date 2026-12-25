import unittest
from datetime import datetime, timedelta

from parking import ParkingDatabase, calculate_fee


class ParkingTest(unittest.TestCase):
    def setUp(self):
        self.db = ParkingDatabase(":memory:")
        self.addCleanup(self.db.close)

    def test_layout(self):
        self.assertEqual(self.db.capacity(), (244, 0, 244))
        self.assertEqual(
            [
                r[0]
                for r in self.db.conn.execute(
                    "SELECT COUNT(*) FROM spots GROUP BY floor ORDER BY floor"
                )
            ],
            [70, 70, 72, 32],
        )

    def test_type_priority(self):
        for kind, code in [
            ("Car", "F1-A-001"),
            ("SUV", "F1-B-001"),
            ("Motorcycle", "F3-B-001"),
        ]:
            spot, _ = self.db.register_entry(kind, "Blue", kind)
            self.assertEqual(spot["code"], code)
        self.assertEqual(len(self.db.list_parked("Blue")), 3)

    def test_reject_duplicate(self):
        self.db.register_entry("test1", "blue", "Car")
        with self.assertRaises(ValueError):
            self.db.register_entry(" TEST1 ", "red", "SUV")
        self.assertEqual(self.db.capacity()[1], 1)

    def test_bad_input(self):
        for row in [("", "red", "Car"), ("A", "", "Car"), ("A", "red", "Truck")]:
            with self.assertRaises(ValueError):
                self.db.register_entry(*row)

    def test_billing_boundaries(self):
        self.assertEqual(calculate_fee("Car", 0), (1, 1, 30000))
        self.assertEqual(calculate_fee("Car", 3600), (60, 1, 30000))
        self.assertEqual(calculate_fee("Car", 3601), (61, 2, 50000))
        self.assertEqual(calculate_fee("Motorcycle", 7201)[2], 35000)
        with self.assertRaises(ValueError):
            calculate_fee("SUV", -1)

    def test_checkout(self):
        s, _ = self.db.register_entry("X1", "white", "SUV")
        with self.db.conn:
            self.db.conn.execute(
                "UPDATE vehicles SET entry_time=?",
                (
                    (datetime.now() - timedelta(minutes=90)).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                ),
            )
        self.assertEqual(self.db.register_exit(s["code"], "spot")[-1], 65000)
        self.assertIsNone(self.db.find_parked("X1"))
        self.assertEqual(self.db.capacity()[2], 244)
        with self.assertRaises(ValueError):
            self.db.register_exit("X1")
        self.assertEqual(
            self.db.register_entry("X1", "white", "SUV")[0]["code"], s["code"]
        )

    def test_size_limits(self):
        for n in range(60):
            self.db.register_entry(str(n), "red", "SUV")
        with self.assertRaises(ValueError):
            self.db.register_entry("X", "green", "SUV")
        self.assertEqual(self.db.capacity()[2], 184)

    def test_fallback_and_full_garage(self):
        for n in range(244):
            self.db.register_entry(str(n), "blue", "Motorcycle")
        self.assertEqual(self.db.capacity()[2], 0)
        with self.assertRaises(ValueError):
            self.db.register_entry("extra", "black", "Motorcycle")
