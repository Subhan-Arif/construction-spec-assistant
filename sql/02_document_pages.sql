-- Run this after 01_schema_and_seed.sql in the construction_specs database.
CREATE TABLE IF NOT EXISTS document_pages (
    document_id integer NOT NULL,
    revision_no integer NOT NULL,
    page_number integer NOT NULL CHECK (page_number > 0),
    page_text text NOT NULL,
    PRIMARY KEY (document_id, revision_no, page_number),
    FOREIGN KEY (document_id, revision_no)
        REFERENCES document_revisions (document_id, revision_no)
        ON DELETE CASCADE
);
