-- Allow null severity on findings so a remediation document uploaded before its
-- audit report can insert a finding with no severity; the audit report fills it in.
-- Hibernate ddl-auto=update does not remove NOT NULL constraints, so this migration
-- handles the schema change explicitly.
ALTER TABLE findings
    MODIFY COLUMN severity ENUM('CRITICAL','HIGH','LOW','MEDIUM') NULL;
