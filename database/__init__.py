from database.config import PostgreSQLManager, MongoDBManager

def initialize_databases():
    print("=== Initializing Databases ===\n")
    
    print("1. Setting up PostgreSQL...")
    pg_manager = PostgreSQLManager()
    
    if pg_manager.connect():
        if pg_manager.create_tables():
            print("✓ PostgreSQL setup complete\n")
        else:
            print("✗ PostgreSQL table creation failed\n")
    else:
        print("✗ PostgreSQL connection failed\n")
        print("Please update database/config.py with your PostgreSQL credentials:")
    
    pg_manager.close()
    
    print("2. Setting up MongoDB...")
    mongo_manager = MongoDBManager()
    
    if mongo_manager.connect():
        print("✓ MongoDB setup complete\n")
    else:
        print("✗ MongoDB connection failed\n")
        print("Please ensure MongoDB is running on localhost:27017\n")
    
    mongo_manager.close()
    
    print("=== Database Initialization Complete ===")
    print("\nTo configure databases:")
    print("1. Open database/config.py")
    print("2. Update POSTGRESQL_CONFIG with your credentials")
    print("3. Create PostgreSQL database: CREATE DATABASE call_analysis_db;")
    print("4. Ensure MongoDB is running")

if __name__ == "__main__":
    initialize_databases()
