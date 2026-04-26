import mysql.connector
import os

# Connect to MySQL
conn = mysql.connector.connect(
    host="127.0.0.1",
    port=3306,
    user="root",
    password=os.getenv("DB_PASSWORD", "")
)

cur = conn.cursor()

# Drop the existing database
print("Dropping existing database...")
cur.execute("DROP DATABASE IF EXISTS face_attendance")
conn.commit()

print("Database dropped. Reading db_init.sql...")

# Read and execute db_init.sql
with open("db_init.sql", "r") as f:
    sql_script = f.read()

# Execute each statement
print("Creating new database and tables...")
for statement in sql_script.split(";"):
    statement = statement.strip()
    if statement:
        try:
            cur.execute(statement)
        except Exception as e:
            print(f"Error executing statement: {e}")

conn.commit()
cur.close()
conn.close()

print("Database recreated successfully!")
