CREATE TABLE operator_events (
    event_id INTEGER PRIMARY KEY,
    occurred_at TEXT NOT NULL,
    action TEXT NOT NULL CHECK(action IN (
        'pause',
        'resume',
        'prune_answers'
    )),
    affected INTEGER NOT NULL,
    cutoff_date TEXT
);

