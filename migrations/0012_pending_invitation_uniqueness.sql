-- At most one pending invitation per organization and email address.
-- Older duplicate pending rows are revoked first so the index can be created on existing data.
UPDATE organization_invitations
SET revoked_at = created_at
WHERE accepted_at IS NULL
  AND declined_at IS NULL
  AND revoked_at IS NULL
  AND EXISTS (
    SELECT 1 FROM organization_invitations AS newer
    WHERE newer.organization_id = organization_invitations.organization_id
      AND lower(newer.email) = lower(organization_invitations.email)
      AND newer.accepted_at IS NULL
      AND newer.declined_at IS NULL
      AND newer.revoked_at IS NULL
      AND (
        newer.created_at > organization_invitations.created_at
        OR (newer.created_at = organization_invitations.created_at AND newer.id > organization_invitations.id)
      )
  );
CREATE UNIQUE INDEX uq_org_invitations_pending_email
  ON organization_invitations(organization_id, lower(email))
  WHERE accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL;