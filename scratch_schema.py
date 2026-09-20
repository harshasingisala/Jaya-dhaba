import sqlite3
db = sqlite3.connect('restaurant.db')
columns = db.execute("PRAGMA table_info(audit_log);").fetchall()
for col in columns:
    print(col)
