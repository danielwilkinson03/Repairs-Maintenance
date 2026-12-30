-- The online copy of the app's saved rows. body is the row exactly as the app's JSON format writes it.
CREATE TABLE records (
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  body TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  deleted INTEGER NOT NULL,
  -- 1 while a change made by Claude has not been taken into account by the phone.
  pending INTEGER NOT NULL,
  PRIMARY KEY (kind, key)
) WITHOUT ROWID;

-- Every replaced version, so a wrong update can be undone.
CREATE TABLE history (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  body TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  deleted INTEGER NOT NULL
);

CREATE TRIGGER keep_history AFTER UPDATE ON records WHEN OLD.body <> NEW.body BEGIN
  INSERT INTO history (kind, key, body, updated_at, deleted)
  VALUES (OLD.kind, OLD.key, OLD.body, OLD.updated_at, OLD.deleted);
END;

-- One row: the names, schedules and due dates the phone worked out at its last sync.
CREATE TABLE snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), body TEXT NOT NULL);

-- Counts sign-in attempts per day, so strangers can't use up the storage that sign-ins need.
CREATE TABLE attempts (day TEXT PRIMARY KEY, count INTEGER NOT NULL);
