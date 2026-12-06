# Project brief

## User and problem

A site coordinator has approved specifications and later drafts for several projects. Searching for a phrase can return multiple instructions that appear equally relevant. The coordinator needs the requirement from the latest approved revision for the selected project, with a page reference they can open and check.

## First release

- A coordinator selects a project and asks a question about its specifications.
- An administrator uploads a text-based PDF and supplies its document code, revision number, and approval status.
- Standard answers use the highest approved revision number for each document in the selected project.
- A coordinator can explicitly compare two approved revisions of one document.
- A supported answer includes its source document, revision, and PDF page. An unanswered question returns insufficient_evidence.
- A comparison cites both revisions for changes it reports.

A document code identifies a document within its project. A revision number identifies a version within its document. Approved older versions remain available for historical comparison.

## Demo checks

1. Open Office Renovation FIN-001 Revision 2, page 2, and verify the three finish coats.
2. Check that the standard answer uses approved Revision 2 when the newer Revision 3 is a draft.
3. Compare the approved Office Renovation Revisions 1 and 2 using page 2 of each file.
4. Ask for the approved paint brand and verify that the answer signals insufficient evidence.
5. Ask the finish-coat question under Training Center and verify the project's own one-coat result.

The fixture PDFs describe fictional projects and are intended for software testing. Sample answers describe the expected meaning and evidence. Exact phrasing can vary.

## Delivery goal

A GitHub repository with the code, setup instructions, fixtures, and evaluation results, plus a live web demo that can use the fixture documents.
