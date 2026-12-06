# Construction Specification Assistant

A site coordinator needs to find which requirement applies today and open the exact specification page behind the answer. This project will build a revision-aware assistant for text-based construction PDFs.

## Milestone 1

This repository starts with a project brief, four fictional specification PDFs, and the expected results for five demo cases. The two sample projects share a document code so tests can verify that search stays inside the selected project.

- [Read the project brief](docs/project-brief.md)
- [View the sample document register](data/documents.csv)
- [View the expected answers](data/expected_answers.json)

## Planned implementation

1. Model projects, documents, revisions, and text passages in PostgreSQL.
2. Add PDF ingestion and document routes with Python and FastAPI.
3. Retrieve pages from approved revisions, answer with citations, and compare approved revisions.
4. Build the browser demo, measure answer and retrieval quality, and package the services with Docker Compose.
5. Publish the source repository on GitHub and deploy the demo with fictional data.
