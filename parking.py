"""Space allocation, occupancy and billing for Smart Parking Manager."""

import math
import sqlite3
from datetime import datetime
from pathlib import Path

DB_FILE = Path(__file__).with_name("parking_en.db")

VEHICLE_TYPES = ("Car", "SUV", "Motorcycle")

TYPE_RANK = {"Motorcycle": 1, "Car": 2, "SUV": 3}

RATES = {"Car": (30000, 20000), "SUV": (40000, 25000), "Motorcycle": (15000, 10000)}

PARKING_LAYOUT = [
    (1, "A", 40, "Car"),
    (1, "B", 30, "SUV"),
    (2, "A", 40, "Car"),
    (2, "B", 30, "SUV"),
    (3, "A", 40, "Car"),
    (3, "B", 32, "Motorcycle"),
    (4, "A", 32, "Car"),
]


def calculate_fee(kind, seconds):
    """Any started hour is billable. Integer amounts are in tomans."""
    if seconds < 0:
        raise ValueError("Check the system clock: departure precedes arrival.")
    minutes = max(1, math.ceil(seconds / 60))
    hours = math.ceil(minutes / 60)
    first, extra = RATES[kind]
    return minutes, hours, first + (hours - 1) * extra


class ParkingDatabase:
    """Local store for a four-floor garage. Times are local to this workstation."""

    def __init__(self, path=DB_FILE):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._create_tables()
        self._init_spots()

    def close(self):
        self.conn.close()

    def _create_tables(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS spots (
            code         TEXT PRIMARY KEY,          
            floor        INTEGER NOT NULL,
            section      TEXT NOT NULL,
            number       INTEGER NOT NULL,
            vehicle_type TEXT NOT NULL,             
            is_occupied  INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS vehicles (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            plate        TEXT NOT NULL,
            color        TEXT NOT NULL,
            vehicle_type TEXT NOT NULL,
            spot_code    TEXT NOT NULL REFERENCES spots(code),
            entry_time   TEXT NOT NULL,
            exit_time    TEXT,
            duration_min INTEGER,
            cost         INTEGER,
            status       TEXT NOT NULL DEFAULT 'parked'   -- parked | exited
        );
        CREATE UNIQUE INDEX IF NOT EXISTS active_plate ON vehicles(plate) WHERE status='parked';
        CREATE UNIQUE INDEX IF NOT EXISTS active_space ON vehicles(spot_code) WHERE status='parked';
        """)
        self.conn.commit()

    def _init_spots(self):

        if self.conn.execute("SELECT COUNT(*) AS c FROM spots").fetchone()["c"]:
            return
        data = []
        for floor, section, count, vtype in PARKING_LAYOUT:
            for num in range(1, count + 1):
                data.append(
                    (f"F{floor}-{section}-{num:03d}", floor, section, num, vtype)
                )
        self.conn.executemany(
            "INSERT INTO spots (code, floor, section, number, vehicle_type) VALUES (?,?,?,?,?)",
            data,
        )
        self.conn.commit()

    def capacity(self):
        total = self.conn.execute("SELECT COUNT(*) c FROM spots").fetchone()["c"]
        occ = self.conn.execute(
            "SELECT COUNT(*) c FROM spots WHERE is_occupied=1"
        ).fetchone()["c"]
        return total, occ, total - occ

    def _free_spot_for(self, vehicle_type):

        rank = TYPE_RANK[vehicle_type]
        return self.conn.execute(
            """SELECT * FROM spots
               WHERE is_occupied = 0
                 AND CASE vehicle_type
                       WHEN 'Motorcycle' THEN 1
                       WHEN 'Car'      THEN 2
                       ELSE 3 END >= ?
               ORDER BY (vehicle_type = ?) DESC, floor, section, number
               LIMIT 1""",
            (rank, vehicle_type),
        ).fetchone()

    def register_entry(self, plate, color, vehicle_type):
        plate, color = plate.strip().upper(), color.strip()
        if not plate or not color or vehicle_type not in TYPE_RANK:
            raise ValueError("Enter the plate, color and vehicle type.")
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            return self._check_in(plate, color, vehicle_type)

    def _check_in(self, plate, color, vehicle_type):
        if self.conn.execute(
            "SELECT 1 FROM vehicles WHERE plate=? AND status='parked'", (plate,)
        ).fetchone():
            raise ValueError("This plate is already checked in.")
        spot = self._free_spot_for(vehicle_type)
        if spot is None:
            raise ValueError("No compatible spaces are available.")
        entry_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute(
            "UPDATE spots SET is_occupied=1 WHERE code=?", (spot["code"],)
        )
        self.conn.execute(
            """INSERT INTO vehicles
                       (plate, color, vehicle_type, spot_code, entry_time, status)
                   VALUES (?,?,?,?,?,'parked')""",
            (plate, color, vehicle_type, spot["code"], entry_time),
        )
        return dict(spot, is_occupied=1), entry_time

    def find_parked(self, key, by="plate"):
        col = "v.plate" if by == "plate" else "v.spot_code"
        return self.conn.execute(
            f"""SELECT v.*, s.floor, s.section, s.number, s.vehicle_type AS spot_type
                FROM vehicles v JOIN spots s ON s.code = v.spot_code
                WHERE {col} = ? AND v.status = 'parked'
                ORDER BY v.id DESC LIMIT 1""",
            (key.strip().upper(),),
        ).fetchone()

    def register_exit(self, key, by="plate"):
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            return self._check_out(key, by)

    def _check_out(self, key, by):
        row = self.find_parked(key, by)
        if row is None:
            raise ValueError("No active stay found.")
        exit_dt = datetime.now().replace(microsecond=0)
        entry_dt = datetime.fromisoformat(row["entry_time"])
        minutes, hours, cost = calculate_fee(
            row["vehicle_type"], (exit_dt - entry_dt).total_seconds()
        )
        self.conn.execute(
            """UPDATE vehicles
                   SET exit_time=?, duration_min=?, cost=?, status='exited'
                   WHERE id=?""",
            (exit_dt.strftime("%Y-%m-%d %H:%M:%S"), minutes, cost, row["id"]),
        )
        self.conn.execute(
            "UPDATE spots SET is_occupied=0 WHERE code=?", (row["spot_code"],)
        )
        return dict(row), exit_dt.strftime("%Y-%m-%d %H:%M:%S"), minutes, hours, cost

    def list_parked(self, text=""):
        query = """SELECT v.*, s.floor, s.section, s.number
                   FROM vehicles v JOIN spots s ON s.code = v.spot_code
                   WHERE v.status = 'parked'"""
        params = []
        if text:
            like = f"%{text}%"
            query += " AND (v.plate LIKE ? OR v.spot_code LIKE ? OR v.color LIKE ?)"
            params = [like, like, like]
        query += " ORDER BY v.id DESC"
        return self.conn.execute(query, params).fetchall()
