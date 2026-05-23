import sqlite3

# Check cybersentinel.db (the correct one)
conn = sqlite3.connect('cybersentinel.db')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables in cybersentinel.db:', tables)

if tables:
    for table_name in [t[0] for t in tables]:
        print(f'\n=== {table_name} ===')
        cursor.execute(f'SELECT * FROM {table_name}')
        rows = cursor.fetchall()
        print(f'Row count: {len(rows)}')
        for row in rows[:5]:  # Show first 5 rows
            print(row)

conn.close()
