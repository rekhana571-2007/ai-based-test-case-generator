import sqlite3
from datetime import datetime

print("=" * 60)
print("📊 Setting up Database")
print("=" * 60)

try:
    conn = sqlite3.connect("project.db")
    cursor = conn.cursor()

    # ========== USERS TABLE ==========
    # ========== USERS TABLE ==========
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT NOT NULL,
        age INTEGER,
        gender TEXT,
        address TEXT,
        password TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    print("✅ Created: users table")
    # ========== USER PROFILE TABLE ==========
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_profile(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        fullname TEXT,
        college TEXT,
        department TEXT,
        year TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)
    print("✅ Created: user_profile table")

    # ========== UPLOADS TABLE ==========
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploads(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        filename TEXT NOT NULL,
        file_size INTEGER,
        extraction_status TEXT DEFAULT 'success',
        extracted_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ Created: uploads table")

    # ========== TEST CASES TABLE ==========
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS testcases(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        requirement TEXT NOT NULL,
        result TEXT NOT NULL,
        test_count INTEGER,
        generated_by TEXT DEFAULT 'gemini-2.5-flash',
        is_edited BOOLEAN DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ Created: testcases table")

    # ========== AUDIT LOG TABLE ==========
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT,
        action TEXT NOT NULL,
        details TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    print("✅ Created: audit_log table")

    # ========== CREATE INDEXES FOR PERFORMANCE ==========
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_uploads_email ON uploads(email)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_testcases_email ON testcases(email)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_log_email ON audit_log(email)")
    print("✅ Created: database indexes")

    # Commit changes
    conn.commit()
    conn.close()

    print("=" * 60)
    print("✅ Database Setup Complete!")
    print("=" * 60)
    print("Tables created:")
    print("  📋 users (with timestamps)")
    print("  👤 user_profile (separated)")
    print("  📁 uploads (with extraction tracking)")
    print("  🧪 testcases (enhanced)")
    print("  📊 audit_log (for activity tracking)")
    print("=" * 60)

except sqlite3.Error as e:
    print(f"❌ ERROR: Database setup failed: {e}")
    print("=" * 60)