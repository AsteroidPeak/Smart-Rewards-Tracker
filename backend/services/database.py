"""
Database connection module
Handles MySQL connection and queries
"""

import mysql.connector
from mysql.connector import Error

class Database:
    """Database connection class"""
    
    def __init__(self):
        """Initialize database connection"""
        self.connection = None
        
    def connect(self):
        """Establish MySQL connection"""
        try:
            self.connection = mysql.connector.connect(
                host='localhost',        # MySQL server location
                database='SmartRewardsTracker',  # Our database name
                user='root',            # MySQL username
                password='password123'  # Replace with your MySQL password
            )
            
            if self.connection.is_connected():
                print("✓ Successfully connected to MySQL database")
                return True
                
        except Error as e:
            print(f"✗ Error connecting to MySQL: {e}")
            return False
    
    def disconnect(self):
        """Close MySQL connection"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("✓ MySQL connection closed")
    
    def execute_query(self, query, params=None):
        """
        Execute INSERT, UPDATE, DELETE queries
        Returns: Number of rows affected
        """
        try:
            cursor = self.connection.cursor()
            cursor.execute(query, params or ())
            self.connection.commit()
            affected_rows = cursor.rowcount
            cursor.close()
            return affected_rows
            
        except Error as e:
            print(f"✗ Error executing query: {e}")
            self.connection.rollback()
            return 0
    
    def fetch_all(self, query, params=None):
        """
        Execute SELECT query and return all results
        Returns: List of tuples
        """
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, params or ())
            results = cursor.fetchall()
            cursor.close()
            return results
            
        except Error as e:
            print(f"✗ Error fetching data: {e}")
            return []
    
    def fetch_one(self, query, params=None):
        """
        Execute SELECT query and return single result
        Returns: Dictionary or None
        """
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, params or ())
            result = cursor.fetchone()
            cursor.close()
            return result
            
        except Error as e:
            print(f"✗ Error fetching data: {e}")
            return None
