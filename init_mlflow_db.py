#!/usr/bin/env python3
"""Initialize MLflow database in PostgreSQL."""

import time
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

def init_database():
    """Create crypto_manipulation database if it doesn't exist."""
    max_retries = 30
    
    for attempt in range(max_retries):
        try:
            conn = psycopg2.connect(
                host='postgres',
                user='postgres',
                password='postgres',
                dbname='postgres'
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cursor = conn.cursor()
            
            # Check if database exists
            cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                ('crypto_manipulation',)
            )
            
            if not cursor.fetchone():
                cursor.execute('CREATE DATABASE crypto_manipulation')
                print('Database crypto_manipulation created successfully')
            else:
                print('Database crypto_manipulation already exists')
            
            cursor.close()
            conn.close()
            return True
            
        except Exception as e:
            if attempt < max_retries - 1:
                print(f'Attempt {attempt + 1}/{max_retries}: {e}')
                time.sleep(1)
            else:
                print(f'Failed to create database after {max_retries} attempts')
                raise

if __name__ == '__main__':
    init_database()
