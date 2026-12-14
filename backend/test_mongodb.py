from app.database.connection import database, check_database_connection

try:
    check_database_connection()

    print("MongoDB Atlas connected successfully!")
    print("Database name:", database.name)

except Exception as error:
    print("MongoDB connection failed.")
    print("Error:", error)