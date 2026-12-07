-- Demo data comes from the Step 1 document register.
BEGIN;

CREATE TABLE IF NOT EXISTS projects (
    project_key text PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    document_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_key text NOT NULL REFERENCES projects (project_key),
    document_code text NOT NULL,
    title text NOT NULL,
    UNIQUE (project_key, document_code)
);

CREATE TABLE IF NOT EXISTS document_revisions (
    document_id integer NOT NULL REFERENCES documents (document_id),
    revision_no integer NOT NULL CHECK (revision_no > 0),
    status text NOT NULL CHECK (status IN ('approved', 'draft')),
    issue_date date NOT NULL,
    file_path text NOT NULL,
    PRIMARY KEY (document_id, revision_no)
);

INSERT INTO projects (project_key, name)
VALUES
    ('office-renovation', 'Office Renovation'),
    ('training-center', 'Training Center')
ON CONFLICT (project_key) DO NOTHING;

INSERT INTO documents (project_key, document_code, title)
VALUES
    ('office-renovation', 'FIN-001', 'Interior Finishes'),
    ('training-center', 'FIN-001', 'Interior Finishes')
ON CONFLICT (project_key, document_code) DO NOTHING;

-- Look up each document ID using its project and code.
-- File paths are relative to the project folder.
INSERT INTO document_revisions (
    document_id, revision_no, status, issue_date, file_path
)
SELECT
    d.document_id,
    sample.revision_no,
    sample.status,
    sample.issue_date,
    sample.file_path
FROM (
    VALUES
        ('office-renovation', 'FIN-001', 1, 'approved', DATE '2026-09-01',
         'data/specifications/office-renovation_fin-001_rev01.pdf'),
        ('office-renovation', 'FIN-001', 2, 'approved', DATE '2026-09-15',
         'data/specifications/office-renovation_fin-001_rev02.pdf'),
        ('office-renovation', 'FIN-001', 3, 'draft', DATE '2026-09-22',
         'data/specifications/office-renovation_fin-001_rev03.pdf'),
        ('training-center', 'FIN-001', 1, 'approved', DATE '2026-09-07',
         'data/specifications/training-center_fin-001_rev01.pdf')
) AS sample (project_key, document_code, revision_no, status, issue_date, file_path)
JOIN documents AS d
    ON d.project_key = sample.project_key
    AND d.document_code = sample.document_code
ON CONFLICT (document_id, revision_no) DO NOTHING;

COMMIT;
