import sqlite3
import os
from datetime import datetime

DB_PATH = 'prices.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Products table
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        url TEXT UNIQUE,
        site TEXT,
        initial_price REAL,
        current_price REAL,
        target_price REAL,
        thumbnail TEXT,
        last_updated DATETIME
    )''')
    
    # Price history table
    c.execute('''CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER,
        price REAL,
        timestamp DATETIME,
        FOREIGN KEY (product_id) REFERENCES products (id)
    )''')
    
    # Auto-migrate: add missing columns to existing databases
    try:
        existing = [row[1] for row in c.execute("PRAGMA table_info(products)").fetchall()]
        if 'target_price' not in existing:
            c.execute('ALTER TABLE products ADD COLUMN target_price REAL')
        if 'thumbnail' not in existing:
            c.execute('ALTER TABLE products ADD COLUMN thumbnail TEXT')
    except: pass
    
    conn.commit()
    conn.close()

def add_product(name, url, site, price, thumbnail, target_price=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now = datetime.now().isoformat()
    try:
        c.execute('INSERT INTO products (name, url, site, initial_price, current_price, target_price, thumbnail, last_updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                  (name, url, site, price, price, target_price, thumbnail, now))
        product_id = c.lastrowid
        c.execute('INSERT INTO price_history (product_id, price, timestamp) VALUES (?, ?, ?)', (product_id, price, now))
        conn.commit()
        return product_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def set_target_price(product_id, target_price):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE products SET target_price = ? WHERE id = ?', (target_price, product_id))
    conn.commit()
    conn.close()

def update_price(product_id, price):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now = datetime.now().isoformat()
    c.execute('UPDATE products SET current_price = ?, last_updated = ? WHERE id = ?', (price, now, product_id))
    c.execute('INSERT INTO price_history (product_id, price, timestamp) VALUES (?, ?, ?)', (product_id, price, now))
    conn.commit()
    conn.close()

def get_products():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT * FROM products')
    products = [dict(row) for row in c.fetchall()]
    conn.close()
    return products

def get_history(product_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute('SELECT price, timestamp FROM price_history WHERE product_id = ? ORDER BY timestamp ASC', (product_id,))
    history = [dict(row) for row in c.fetchall()]
    conn.close()
    return history

if __name__ == '__main__':
    init_db()
