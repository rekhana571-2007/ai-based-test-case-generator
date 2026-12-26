import sqlite3

from config import DATABASE

conn = sqlite3.connect(DATABASE)
cursor = conn.cursor()

columns = [
    ("fullname", "TEXT"),
    ("college", "TEXT"),
    ("department", "TEXT"),
    ("year", "TEXT")
]

for column, datatype in columns:

    try:
        cursor.execute(
            f"ALTER TABLE users ADD COLUMN {column} {datatype}"
        )
        print(f"Added column: {column}")

    except sqlite3.OperationalError:
        print(f"Column already exists: {column}")

conn.commit()
conn.close()

print("Database updated successfully!")