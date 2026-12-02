CREATE TABLE control (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    accepting INTEGER NOT NULL DEFAULT 1 CHECK(accepting IN (0, 1)),
    rate_secret BLOB NOT NULL
);

INSERT INTO control(id, rate_secret)
VALUES (1, randomblob(32));

CREATE TABLE submissions (
    seq INTEGER PRIMARY KEY,
    receipt TEXT NOT NULL UNIQUE,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload_hash TEXT NOT NULL,
    version TEXT NOT NULL,
    consent_version TEXT NOT NULL,
    received_at TEXT NOT NULL,
    answers TEXT NOT NULL CHECK(json_valid(answers))
);

CREATE TABLE rate_windows (
    client_token TEXT PRIMARY KEY,
    window_start INTEGER NOT NULL,
    used INTEGER NOT NULL CHECK(used > 0)
);

CREATE INDEX rate_expiry ON rate_windows(window_start);

CREATE TABLE publication (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    through_seq INTEGER NOT NULL DEFAULT 0,
    accumulator TEXT NOT NULL DEFAULT '{}',
    summary TEXT,
    published_at TEXT
);

INSERT INTO publication(id) VALUES (1);