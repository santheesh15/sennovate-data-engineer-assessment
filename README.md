
# Data Engineering Pipeline – Sennovate Assessment

A resilient Python data engineering pipeline that collects paginated cloud asset records from a REST API, handles transient API failures, cleans and protects sensitive information, and stores normalized records in SQLite.

## Technology Stack

- Python 3.10+
- Requests – REST API integration
- SQLite – Persistent relational storage
- Pytest – Automated testing

## Project Structure

```text
.
├── pipeline.py
├── mock_api.py
├── requirements.txt
├── assets.db                 # Generated locally; excluded from Git
├── tests/
│   └── test_pipeline.py
├── .github/
│   └── workflows/
│       └── grade.yml
├── .gitignore
└── README.md
```

## Setup and Execution

### 1. Clone the repository

```bash
git clone https://github.com/santheesh15/sennovate-data-engineer-assessment.git
cd sennovate-data-engineer-assessment
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the mock API

Open a terminal and execute:

```bash
python mock_api.py
```

Keep the API server running.

### 4. Execute the pipeline

Open another terminal and execute:

```bash
python pipeline.py
```

Run it a second time to verify database idempotency.

### 5. Run automated tests

```bash
python -m pytest -v
```

## Pipeline Architecture

The pipeline follows these processing stages:

1. **API Extraction**
   - Retrieves asset records from a paginated REST API.
   - Dynamically discovers subsequent pages.
   - Uses request timeouts.
   - Handles HTTP 429 rate limits using the `Retry-After` header.
   - Retries transient server errors with backoff.

2. **Data Cleaning and Validation**
   - Normalizes tenant identifiers to lowercase.
   - Converts valid string risk scores into integers.
   - Handles missing, invalid, and out-of-range risk scores.
   - Handles null, dictionary, and JSON-string metadata.
   - Validates required asset fields.

3. **Data Security**
   - Removes sensitive keys such as API keys and secret tokens.
   - Redacts email addresses and recognized secret patterns.
   - Recursively sanitizes nested metadata and JSON strings.
   - Prevents sensitive fixture values from being stored in SQLite.

4. **Database Loading**
   - Creates and initializes SQLite tables.
   - Uses `asset_id` as the primary key.
   - Uses parameterized SQL queries.
   - Implements `INSERT ... ON CONFLICT DO UPDATE`.
   - Updates existing records instead of creating duplicates.

5. **Tenant Risk Reporting**
   - Joins assets with their corresponding owners.
   - Groups records by tenant and department.
   - Calculates asset counts and average risk scores.

## Database Validation

The mock API supplies five records across three pages, including a duplicate asset.

Expected final database state:

| Asset ID | Tenant | Risk Score |
|---|---|---:|
| ast-101 | tenant_a | 92 |
| ast-102 | tenant_a | 42 |
| ast-103 | tenant_b | NULL |
| ast-104 | tenant_b | 60 |

Expected result after running the pipeline twice:

- Raw records fetched per run: 5
- Unique database records: 4
- Duplicate asset records: updated using upsert.
- Sensitive fixture values: not present in stored metadata.

## Automated Testing

The test suite covers:

- Database and table initialization.
- Primary key constraints.
- PII and secret sanitization.
- Nested JSON sanitization.
- Tenant normalization.
- Missing metadata handling.
- Risk score conversion and validation.
- Duplicate asset updates.
- Database idempotency.
- Tenant risk summary JOIN.
- API pagination.
- HTTP 429 rate-limit retries.
- HTTP 500 server-error retries.

Run all tests:

```bash
python -m pytest -v
```

## Reliability and Security Considerations

- API calls use configurable timeouts and bounded retries.
- Rate limits are respected using `Retry-After`.
- Invalid records and risk scores are handled defensively.
- SQL statements use parameterized inputs.
- Sensitive metadata is sanitized before database persistence.
- Database upserts make repeated pipeline executions safe.

## Current Test Results

The local test suite currently passes all 19 test cases.

The actual mock API integration was also verified locally, including two consecutive pipeline executions, with exactly four unique database records.

