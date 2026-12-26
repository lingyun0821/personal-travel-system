CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    interests TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT,
    popularity REAL DEFAULT 0,
    rating REAL DEFAULT 0,
    tags TEXT
);

CREATE TABLE IF NOT EXISTS facilities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT,
    description TEXT
);

CREATE TABLE IF NOT EXISTS roads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_point INTEGER NOT NULL,
    end_point INTEGER NOT NULL,
    distance REAL NOT NULL,
    ideal_speed REAL DEFAULT 1,
    congestion REAL DEFAULT 1,
    walkable INTEGER DEFAULT 1,
    bikeable INTEGER DEFAULT 0,
    shuttle_available INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS diaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    destination TEXT,
    content TEXT,
    image_path TEXT,
    video_path TEXT,
    views INTEGER DEFAULT 0,
    rating REAL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS diary_ratings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    diary_id INTEGER NOT NULL,
    score REAL NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, diary_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (diary_id) REFERENCES diaries(id)
);