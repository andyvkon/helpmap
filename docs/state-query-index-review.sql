-- Proposal only: NOT an automatic application migration.
-- Do not execute on Production. Staging execution requires separate migration review,
-- verified current DB backup and restore rehearsal, authorized maintenance window.
CREATE INDEX IF NOT EXISTS idx_grants_status_state_lat ON grants(status, upper(trim(state)), lat);
