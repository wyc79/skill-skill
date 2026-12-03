BEGIN;
ALTER TABLE accounts ADD COLUMN archived_at timestamptz;
ALTER TABLE accounts DROP COLUMN legacy_flags;
COMMIT;
