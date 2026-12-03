import sqlite3
import sys

username = sys.argv[1]

conn = sqlite3.connect("forum.db")
conn.execute("UPDATE users SET role = 'admin' WHERE username = ?", (username,))
conn.commit()
conn.close()

print(f"{username} is now an admin")

#Assign administrator by running this command in virtual environment
#python make_admin.py insert_username