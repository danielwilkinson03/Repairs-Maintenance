-- The online copy of the app's saved rows. body is the row exactly as the app's JSON format writes it.
CREATE TABLE records (
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  body TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  deleted INTEGER NOT NULL,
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

CREATE TRIGGER keep_history AFTER UPDATE ON records BEGIN
  INSERT INTO history (kind, key, body, updated_at, deleted)
  VALUES (OLD.kind, OLD.key, OLD.body, OLD.updated_at, OLD.deleted);
END;

-- One row: the names, schedules and due dates the phone worked out at its last sync.
CREATE TABLE snapshot (id INTEGER PRIMARY KEY CHECK (id = 1), body TEXT NOT NULL);
