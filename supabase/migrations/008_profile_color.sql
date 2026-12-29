-- Local rehearsal. Existing named accents remain valid, with no row rewrite.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
SET LOCAL ROLE of_guard;
ALTER TABLE crm.profile
    DROP CONSTRAINT profile_accent_check,
    ADD CONSTRAINT profile_accent_format CHECK (
        accent IN ('ocean','grove','iris','slate') OR accent COLLATE "C" ~ '^#[0-9A-Fa-f]{6}$'
    );
COMMIT;
