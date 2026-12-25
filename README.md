# Smart Parking Manager

English desktop edition of a personal Python project by Parham Esmaeili, developed with AI assistance. A single operator can check vehicles in, search current stays by plate, color or space, and check vehicles out with a calculated fee. The allocation rules are deterministic, not machine learning.

![English interface with fictional vehicles](preview.png)

## Run

Extract the folder to a writable location. Use Python 3.10+ with Tkinter and SQLite. The standard Windows Python distribution can include both. From a terminal in this directory:

```sh
python -m tkinter
python app.py
```

Close the Tkinter test window before starting the app. On Windows, `py` can replace `python`. No pip dependencies. A local `parking_en.db` is created next to the code. It is separate from the original Persian edition; no migration is attempted. Use fictional data, and do not commit database files.

## Example

Enter `DEMO-01`, `Blue`, `Car` and click **Assign space**. On a new database the result is `F1-A-001`. Filter by `DEMO` or `F1-A-001`, select the row and click **Check out selected**. Confirm to calculate the fee, release the space and retain the stay in SQLite.

| Floor | Car | SUV | Motorcycle | Total |
|---|---:|---:|---:|---:|
| 1 | 40 | 30 | 0 | 70 |
| 2 | 40 | 30 | 0 | 70 |
| 3 | 40 | 0 | 32 | 72 |
| 4 | 32 | 0 | 0 | 32 |

`parking.py` prioritizes exact-size bays, then larger compatible bays in floor, section and number order. Transactions and unique indexes guard against overlapping active assignments. Vehicle type determines the fee even when a larger space is used. A started hour counts as a full hour, with a one-hour minimum. Example rates in tomans: car 30,000 + 20,000 per additional hour; SUV 40,000 + 25,000; motorcycle 15,000 + 10,000.

## Tests and scope

Run `python -m unittest -v` for in-memory database and billing tests, without the GUI. `app.py` contains the Tkinter client. Layout changes in `PARKING_LAYOUT` only affect newly created databases. This local demo uses the workstation clock, assumes a single operator and does not include accounts, gate sensors or payment collection.
