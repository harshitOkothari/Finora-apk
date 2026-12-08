"""Database layout (SQLite). Kept as Python text so it ships inside the app."""
TEXT = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE,
  name TEXT DEFAULT '',
  pw_salt TEXT DEFAULT '',
  pw_hash TEXT DEFAULT '',
  google_sub TEXT DEFAULT '',
  plan TEXT DEFAULT 'free',
  goal REAL DEFAULT 0,
  pdf_pw TEXT DEFAULT '',
  sms_key TEXT DEFAULT '',
  device TEXT DEFAULT '',
  remind_days INTEGER DEFAULT 3,
  email_remind INTEGER DEFAULT 1,
  remind_msg TEXT DEFAULT '',
  tv INTEGER DEFAULT 0,                        
  reset_hash TEXT DEFAULT '',
  reset_exp REAL DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS cards (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  name TEXT NOT NULL, kind TEXT NOT NULL, last4 TEXT DEFAULT '',
  credit_limit REAL DEFAULT 0,
  due_day INTEGER, due_date TEXT,
  carry REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  amount REAL NOT NULL,
  type TEXT NOT NULL DEFAULT 'debit',          
  merchant TEXT DEFAULT '',
  category TEXT DEFAULT 'Others',
  method TEXT NOT NULL DEFAULT 'upi',
  card_id INTEGER,
  txn_date TEXT NOT NULL,                      
  note TEXT DEFAULT '',
  source TEXT DEFAULT 'manual',                
  status TEXT DEFAULT 'confirmed',             
  raw_sms TEXT,
  share REAL,                                
  is_send INTEGER DEFAULT 0                    
);
CREATE INDEX IF NOT EXISTS idx_txn_user_date ON transactions(user_id, txn_date);
CREATE TABLE IF NOT EXISTS card_payments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, card_id INTEGER NOT NULL,
  amount REAL NOT NULL, paid_on TEXT NOT NULL, note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS budgets (
  user_id INTEGER NOT NULL, category TEXT NOT NULL, monthly_limit REAL NOT NULL,
  PRIMARY KEY (user_id, category)
);
CREATE TABLE IF NOT EXISTS recurring (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  name TEXT NOT NULL, amount REAL NOT NULL, category TEXT DEFAULT 'Bills & EMI',
  method TEXT DEFAULT 'upi', card_id INTEGER, day_of_month INTEGER NOT NULL,
  kind TEXT DEFAULT 'subscription', active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS category_rules (
  user_id INTEGER NOT NULL, keyword TEXT NOT NULL, category TEXT NOT NULL,
  PRIMARY KEY (user_id, keyword)
);
CREATE TABLE IF NOT EXISTS people (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, phone TEXT DEFAULT '', auto_remind INTEGER DEFAULT 0, remind_every INTEGER DEFAULT 0, last_reminded TEXT
);
CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, person_id INTEGER NOT NULL,
  kind TEXT NOT NULL,                          
  amount REAL NOT NULL, date TEXT NOT NULL, note TEXT DEFAULT '',
  txn_id INTEGER,
  rate REAL DEFAULT 0, rate_unit TEXT DEFAULT 'month',   
  due TEXT,                                                
  emi REAL DEFAULT 0, emi_first TEXT                     
);
CREATE TABLE IF NOT EXISTS investments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  name TEXT NOT NULL, kind TEXT DEFAULT 'stocks',
  invested REAL NOT NULL, current REAL NOT NULL, date TEXT
);
CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  title TEXT NOT NULL, remind_on TEXT NOT NULL, amount REAL DEFAULT 0, done INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notif_log (
  user_id INTEGER NOT NULL, k TEXT NOT NULL, day TEXT NOT NULL,
  PRIMARY KEY (user_id, k, day)
);
CREATE TABLE IF NOT EXISTS upgrade_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, email TEXT, message TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS contact_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, email TEXT, message TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS throttle (
  k TEXT PRIMARY KEY, n INTEGER DEFAULT 0, until REAL DEFAULT 0
);
"""
