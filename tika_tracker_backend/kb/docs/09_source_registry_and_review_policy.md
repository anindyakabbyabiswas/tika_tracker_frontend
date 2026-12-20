# Ask Tika Vaccine Knowledge Base: Source and Review Policy

**Document status:** DRAFT — NOT CLINICIAN REVIEWED

## 1. Source hierarchy

For Bangladesh-specific patient guidance, prioritize:
1. Bangladesh DGHS / EPI / Ministry of Health official guidelines and circulars.
2. Bangladesh national immunization technical guidance and official product/regulatory documents.
3. WHO Bangladesh and WHO position papers.
4. UNICEF immunization resources.
5. Official manufacturer product information for product-specific details.
6. CDC and other national public-health agencies as supplementary references, clearly labelled by jurisdiction.

A news article may identify a policy change but should not replace the primary government circular.

## 2. Required metadata

Every ingested document must have:
- stable id;
- exact file path;
- title;
- publisher;
- canonical URL;
- language;
- publication/version date;
- jurisdiction;
- reviewer name;
- reviewer role;
- BMDC registration number for a Bangladesh physician reviewer;
- review date;
- review status;
- next review date or review trigger.

## 3. Review status

Use:
- `draft`: collected but not clinically approved;
- `pending_review`: awaiting qualified review;
- `approved`: reviewed and signed off by the named qualified reviewer;
- `superseded`: replaced by a newer approved version;
- `withdrawn`: no longer suitable for use.

Do not ingest draft or pending-review material into the patient-answerable production index if the product policy requires reviewed sources only.

## 4. Reviewer integrity

Never fabricate a doctor name, qualification, BMDC registration number, signature or review date. The project team must supply genuine reviewer details and evidence of approval.

## 5. Versioning

When a guideline changes:
- add a new version;
- preserve the previous version for audit;
- mark the previous version superseded;
- re-review affected answers and schedules;
- re-run the RAG evaluation suite.

## 6. Privacy

The knowledge base must contain public or properly licensed clinical reference documents only. Never ingest patient records, identifiable case histories, chat transcripts or private clinic data into the shared medical knowledge corpus.
