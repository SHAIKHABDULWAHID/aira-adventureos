from memory_engine import (
    initialize_database,
    DB_PATH
)

initialize_database()

print("AdventureOS database created successfully!")

print("Database location:", DB_PATH)