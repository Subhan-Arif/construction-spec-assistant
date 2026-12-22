EVALUATION_PAGES_SQL = """
    SELECT
        p.revision_no,
        p.page_number,
        r.file_path,
        p.page_text
    FROM documents AS d
    JOIN document_revisions AS r
        ON r.document_id = d.document_id
    JOIN document_pages AS p
        ON p.document_id = r.document_id
        AND p.revision_no = r.revision_no
    WHERE d.project_key = %s
      AND d.document_code = %s
      AND r.revision_no = %s
      AND r.status = 'approved'
      AND btrim(p.page_text) <> ''
    ORDER BY p.page_number;
"""

