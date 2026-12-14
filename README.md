# Resilient Cloud Asset Data Engineering Pipeline

A Python-based data engineering pipeline that extracts cloud asset records from a paginated REST API, handles temporary API failures, validates and cleans incoming data, protects sensitive information, and stores the processed records in a relational SQLite database.

This project was developed as part of the **Sennovate Data Engineer Practical Assessment**.

The guide below is written for someone cloning the repository for the first time. It covers environment setup, dependency installation, starting the mock API, executing the pipeline, inspecting the database, validating data security, running automated tests, and troubleshooting common issues.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features](#2-key-features)
3. [Technology Stack](#3-technology-stack)
4. [Project Structure](#4-project-structure)
5. [Prerequisites](#5-prerequisites)
6. [Clone the Repository](#6-clone-the-repository)
7. [Create and Activate a Virtual Environment](#7-create-and-activate-a-virtual-environment)
8. [Install Dependencies](#8-install-dependencies)
9. [Understand the Mock API](#9-understand-the-mock-api)
10. [Run the Complete Pipeline](#10-run-the-complete-pipeline)
11. [Understand the Pipeline Execution](#11-understand-the-pipeline-execution)
12. [Verify the SQLite Database](#12-verify-the-sqlite-database)
13. [Verify Data Cleaning and Security](#13-verify-data-cleaning-and-security)
14. [Run Automated Tests](#14-run-automated-tests)
15. [Expected Results](#15-expected-results)
16. [Database Design](#16-database-design)
17. [GitHub Actions and Continuous Integration](#17-github-actions-and-continuous-integration)
18. [Troubleshooting](#18-troubleshooting)
19. [Design Decisions and Limitations](#19-design-decisions-and-limitations)
20. [Future Improvements](#20-future-improvements)

---

## 1. Project Overview

Cloud environments generate asset records containing information such as:

- Asset identifiers and names
- Tenant information
- Asset owners
- Cloud providers
- Risk scores
- Region information
- Additional metadata

In a real-world environment, these records may arrive through APIs that return multiple pages of data. The API may also experience rate limits, temporary server failures, inconsistent data formats, missing values, and duplicate records.

The objective of this project is to build a reliable data ingestion pipeline that addresses these challenges.

### High-level workflow

```text
                 MOCK REST API
                      |
                      v
              API Data Extraction
                      |
                      v
             Pagination Management
                      |
                      v
             Retry and Error Handling
                      |
                      v
              Data Validation
                      |
                      v
             Data Cleaning and
              Normalization
                      |
                      v
             PII and Secret
                Sanitization
                      |
                      v
              SQLite Database
                      |
                      v
             Tenant Risk Summary
```

The pipeline can be executed repeatedly without creating duplicate asset records.

---

## 2. Key Features

### API Integration
- Retrieves records from a REST API.
- Supports dynamic pagination.
- Uses configurable request timeouts.
- Handles HTTP 429 rate limiting.
- Respects the `Retry-After` response header.
- Retries temporary server failures using backoff.
- Handles connection errors and invalid API responses.

### Data Cleaning and Validation
- Normalizes tenant identifiers to lowercase.
- Converts valid string risk scores into numeric values.
- Handles missing and invalid risk scores.
- Handles null, dictionary, and JSON-string metadata.
- Validates required asset fields.
- Handles malformed or unexpected input safely.

### Data Security
- Removes sensitive fields such as API keys and secret tokens.
- Redacts email addresses.
- Redacts recognized secret patterns.
- Recursively sanitizes nested metadata.
- Sanitizes JSON content stored as strings.
- Prevents sensitive fixture values from being written to the database.

### Database Management
- Uses SQLite for persistent storage.
- Creates the required tables automatically.
- Uses `asset_id` as the primary key.
- Uses parameterized SQL statements.
- Implements `INSERT ... ON CONFLICT DO UPDATE`.
- Prevents duplicate records during repeated execution.
- Provides tenant-level risk summaries.

### Testing
- Includes automated tests using pytest.
- Tests data cleaning and validation.
- Tests PII and secret sanitization.
- Tests database initialization and idempotency.
- Tests API pagination and retry behavior.
- Tests tenant risk summary queries.

---

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.10+ | Main programming language |
| Requests | REST API communication |
| SQLite | Relational database |
| Pytest | Automated testing |
| JSON | API response and metadata handling |
| Git and GitHub | Version control and repository hosting |
| GitHub Actions | Continuous integration |

The project uses Python's built-in `sqlite3`, `json`, `logging`, and other standard-library modules wherever possible.

---

## 4. Project Structure

```text
sennovate-data-engineer-assessment/
│
├── pipeline.py
│
├── mock_api.py
│
├── requirements.txt
│
├── README.md
│
├── .gitignore
│
├── tests/
│   └── test_pipeline.py
│
├── .github/
│   └── workflows/
│       └── grade.yml
│
└── assets.db                 # Generated after pipeline execution
```

### File descriptions

| File | Responsibility |
|---|---|
| `pipeline.py` | Main pipeline implementation, extraction, cleaning, sanitization, database operations, and reporting |
| `mock_api.py` | Local mock REST API that supplies sample cloud asset records |
| `requirements.txt` | Python package dependencies |
| `tests/test_pipeline.py` | Automated test cases |
| `.github/workflows/grade.yml` | GitHub Actions workflow |
| `.gitignore` | Excludes generated databases, virtual environments, cache files, and local secrets |
| `README.md` | Project documentation |
| `assets.db` | SQLite database generated locally when the pipeline runs |

**Important:** `assets.db` is generated automatically. It is not required to be present in the repository before execution.

---

## 5. Prerequisites

Install the following before starting:

1. Python 3.10 or later.
2. Git.
3. A terminal such as PowerShell, Command Prompt, or Bash.
4. Internet connectivity for cloning the repository and installing dependencies.

Verify the installations:

```bash
python --version
git --version
```

Example:

```text
Python 3.x.x
git version x.x.x
```

If the `python` command is not recognized on Windows, try:

```powershell
py --version
```

---

## 6. Clone the Repository

Open a terminal and navigate to the directory where you want to keep the project.

For example, on Windows:

```powershell
cd "$HOME\Desktop"
```

Clone the repository:

```bash
git clone https://github.com/santheesh15/sennovate-data-engineer-assessment.git
```

Navigate into the project:

```bash
cd sennovate-data-engineer-assessment
```

Verify that the repository was cloned successfully:

```bash
git status
```

Expected output should indicate that the working tree is clean and the current branch is up to date.

You can inspect the project files using:

```bash
dir
```

On macOS or Linux, use:

```bash
ls
```

---

## 7. Create and Activate a Virtual Environment

A virtual environment keeps the project's dependencies separate from other Python projects on your machine.

### Windows PowerShell

Create the environment:

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks script activation, use the following command for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate again:

```powershell
.\venv\Scripts\Activate.ps1
```

### Windows Command Prompt

```cmd
python -m venv venv
venv\Scripts\activate.bat
```

### macOS or Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

After activation, the terminal should display the environment name:

```text
(venv)
```

For example:

```text
(venv) PS C:\Users\YourName\Desktop\sennovate-data-engineer-assessment>
```

---

## 8. Install Dependencies

First, upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install all project dependencies:

```bash
pip install -r requirements.txt
```

The requirements file contains:

```text
requests>=2.31.0
pytest>=8.0.0
```

Verify the installed packages:

```bash
pip list
```

You should see Requests, Pytest, and their dependencies installed.

**Note:** The project does not require a separately installed database server. SQLite is included with Python.

---

## 9. Understand the Mock API

The project includes a local mock API in `mock_api.py`.

It simulates an external cloud asset service and provides sample records across multiple pages.

The API endpoint is:

```text
http://127.0.0.1:8000/api/v1/assets
```

The mock API intentionally simulates common real-world API conditions.

### Sample API behavior

| Page | Behavior |
|---|---|
| Page 1 | Returns two asset records |
| Page 2 | Initially returns HTTP 429, then returns records |
| Page 3 | Initially returns HTTP 500, then returns a record |

The response contains five records in total, including one duplicate asset.

### Data quality issues included in the API

The sample data contains:

- Tenant identifiers with inconsistent casing.
- Risk scores represented as both numbers and strings.
- Missing risk scores.
- Null metadata.
- Nested JSON metadata.
- Duplicate asset identifiers.
- Email addresses.
- API keys and secret tokens.

These conditions allow the pipeline to demonstrate extraction, validation, cleaning, security, and database handling.

**Why use a mock API?**

It makes the project reproducible. Anyone cloning the repository can run the same demonstration without depending on a third-party cloud service or external API credentials.

---

## 10. Run the Complete Pipeline

The pipeline requires two terminals because the mock API server must remain running while the pipeline sends requests to it.

### Step 1: Open Terminal 1 — Start the Mock API

Open the project directory:

```powershell
cd "$HOME\Desktop\sennovate-data-engineer-assessment"
```

Activate the virtual environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Start the mock API:

```bash
python mock_api.py
```

Keep this terminal open.

The mock API runs locally and listens on:

```text
http://127.0.0.1:8000
```

Do not close this terminal while executing the pipeline.

### Step 2: Open Terminal 2 — Run the Pipeline

Open a second terminal window.

Navigate to the same project directory:

```powershell
cd "$HOME\Desktop\sennovate-data-engineer-assessment"
```

Activate the virtual environment in this terminal too:

```powershell
.\venv\Scripts\Activate.ps1
```

Execute the pipeline:

```bash
python pipeline.py
```

The pipeline will:

1. Connect to the mock API.
2. Retrieve the available pages.
3. Handle rate limits and temporary server failures.
4. Collect all asset records.
5. Clean and validate the records.
6. Remove or redact sensitive information.
7. Initialize the SQLite database.
8. Insert or update asset records.
9. Generate a tenant risk summary.

### Step 3: Run the Pipeline Again

Execute the same command a second time:

```bash
python pipeline.py
```

The second execution should update existing records rather than create duplicate rows.

This verifies the idempotency of the database loading process.

### Step 4: Stop the Mock API

After the pipeline execution and database verification are complete, return to Terminal 1 and press:

```text
Ctrl + C
```

This stops the local mock API server.

---

## 11. Understand the Pipeline Execution

The implementation is organized around a set of focused functions.

### 11.1 API Extraction — `fetch_all_assets()`

Responsible for retrieving all asset records from the API.

Main responsibilities:

- Sends HTTP GET requests.
- Handles paginated responses.
- Discovers subsequent pages dynamically.
- Applies request timeouts.
- Retries rate-limited requests.
- Respects the `Retry-After` header.
- Retries temporary server errors.
- Prevents unbounded pagination.

### 11.2 Data Cleaning — `clean_record()`

Responsible for transforming an incoming API record into a validated, normalized record.

Examples:

| Input | Processed result |
|---|---|
| `Tenant_A` | `tenant_a` |
| `tenant_a` | `tenant_a` |
| `"42"` | `42` |
| `null` risk score | `NULL` |
| Missing metadata | Empty metadata representation |
| Email address | Redacted |
| Sensitive secret field | Removed |

Invalid required records are not treated as valid database entries.

### 11.3 Security Sanitization — `sanitize_value()`

Responsible for recursively sanitizing incoming data.

The function handles:

- Sensitive dictionary keys.
- Nested dictionaries.
- Lists.
- JSON strings.
- Email addresses.
- Recognized API key and token patterns.

Sanitization occurs before metadata is persisted.

### 11.4 Database Initialization — `init_db()`

Responsible for:

- Creating the SQLite database when it does not exist.
- Creating the required tables.
- Ensuring the `asset_id` primary-key constraint.
- Handling the supported migration from the original asset table structure.

### 11.5 Database Loading — `save_assets()`

Responsible for inserting and updating cleaned records.

The implementation uses:

```sql
INSERT INTO cloud_assets (...)
VALUES (...)
ON CONFLICT(asset_id)
DO UPDATE SET
    ...
```

This ensures that an existing asset is updated when the API sends another record with the same `asset_id`.

Database operations use parameterized SQL statements.

### 11.6 Tenant Risk Summary — `get_tenant_risk_summary()`

Generates a report by joining asset records with their owners.

The summary groups records by tenant and department and calculates:

- Number of assets.
- Average risk score.

Records without a valid risk score are handled without treating the missing score as a numeric value.

---

## 12. Verify the SQLite Database

After running `pipeline.py`, the database file should be created in the project directory:

```text
assets.db
```

The database contains two tables:

```text
asset_owners
cloud_assets
```

### Option A: Inspect the Database Using Python

Open a third terminal or use Terminal 2 after the pipeline finishes.

Activate the virtual environment if necessary and run:

```powershell
@'
import sqlite3

conn = sqlite3.connect("assets.db")
cursor = conn.cursor()

print("\n--- DATABASE TABLES ---")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
print([row[0] for row in cursor.fetchall()])

print("\n--- CLOUD ASSETS SCHEMA ---")
cursor.execute("PRAGMA table_info(cloud_assets)")
print([row[1] for row in cursor.fetchall()])

print("\n--- CLOUD ASSET RECORDS ---")
cursor.execute("""
    SELECT
        asset_id,
        name,
        tenant_id,
        owner_id,
        provider,
        risk_score,
        region,
        raw_metadata
    FROM cloud_assets
    ORDER BY asset_id
""")

for row in cursor.fetchall():
    print(row)

print("\n--- TOTAL RECORD COUNT ---")
cursor.execute("SELECT COUNT(*) FROM cloud_assets")
print(cursor.fetchone()[0])

conn.close()
'@ | python
```

### Option B: Inspect the Database Using SQLite

If you have the SQLite command-line utility installed:

```bash
sqlite3 assets.db
```

List the tables:

```sql
.tables
```

Inspect the schema:

```sql
.schema cloud_assets
```

View all asset records:

```sql
SELECT * FROM cloud_assets;
```

Check the number of unique records:

```sql
SELECT COUNT(*) FROM cloud_assets;
```

Exit SQLite:

```sql
.quit
```

The SQLite command-line utility is optional. The Python verification method works without installing it separately.

---

## 13. Verify Data Cleaning and Security

The pipeline should not store the original sensitive values supplied by the mock API.

The sample data includes sensitive values such as:

- `alice.admin@acme.com`
- `bob.ops@beta.io`
- API key values beginning with `sk-live-`
- Secret token values beginning with `tok_secret_`

The expected behavior is:

- Sensitive keys are removed.
- Email addresses are replaced with redacted values.
- Recognized secret patterns are redacted.
- Nested metadata is sanitized before storage.

### Run a security verification

Execute:

```powershell
@'
import sqlite3

conn = sqlite3.connect("assets.db")
cursor = conn.cursor()

cursor.execute("SELECT raw_metadata FROM cloud_assets")
metadata_rows = cursor.fetchall()

forbidden_values = [
    "sk-live-",
    "alice.admin@acme.com",
    "bob.ops@beta.io",
    "tok_secret_xyz123"
]

found_values = []

for row in metadata_rows:
    metadata = row[0] or ""

    for value in forbidden_values:
        if value in metadata:
            found_values.append(value)

print("Sensitive values found:", found_values)

if found_values:
    print("Security check: FAILED")
else:
    print("Security check: PASSED")

conn.close()
'@ | python
```

Expected output:

```text
Sensitive values found: []
Security check: PASSED
```

This check verifies that the listed fixture values are not present in the stored `raw_metadata` column.

---

## 14. Run Automated Tests

Automated tests validate the individual components of the pipeline.

The tests are located in:

```text
tests/test_pipeline.py
```

Run the complete test suite:

```bash
python -m pytest -v
```

The `-v` option displays individual test names and their results.

### What is covered?

The test suite covers:

| Area | Validation |
|---|---|
| Database initialization | Required tables are created |
| Database schema | Primary key and table structure |
| Data cleaning | Required fields and normalized values |
| Tenant normalization | Tenant identifiers are lowercase |
| Risk score handling | Numeric, string, missing, and invalid values |
| Metadata handling | Null, dictionary, and JSON-string metadata |
| PII sanitization | Email addresses are redacted |
| Secret sanitization | Sensitive keys and values are sanitized |
| Nested metadata | Nested structures are sanitized |
| Duplicate handling | Existing records are updated |
| Idempotency | Repeated saves do not create duplicate assets |
| SQL reporting | Tenant risk summary JOIN works correctly |
| API pagination | Multiple pages are retrieved |
| HTTP 429 | Rate-limit retry behavior is validated |
| HTTP 500 | Temporary server-error retry behavior is validated |

### Expected test result

The current implementation has 19 automated test cases.

A successful execution should display a result similar to:

```text
============================= test session starts =============================

collected 19 items

tests/test_pipeline.py ... 

============================= 19 passed =============================
```

The exact duration and individual test names may vary by environment.

**Important:** The automated tests do not require you to start `mock_api.py` separately. The test suite validates API behavior using its own test setup and mocked responses.

The full pipeline execution, however, requires the mock API server to be running.

---

## 15. Expected Results

The mock API supplies five records across three pages. One asset appears more than once.

After cleaning and loading, the expected database state is:

| Asset ID | Tenant ID | Risk Score |
|---|---|---:|
| ast-101 | tenant_a | 92 |
| ast-102 | tenant_a | 42 |
| ast-103 | tenant_b | NULL |
| ast-104 | tenant_b | 60 |

### Why are there four rows instead of five?

The API returns five records, but `ast-101` appears twice.

The second occurrence contains updated information, including a newer risk score.

The database uses `asset_id` as its primary key and updates the existing record when a duplicate arrives.

Therefore:

| Metric | Expected result |
|---|---:|
| Records fetched per run | 5 |
| Unique asset IDs | 4 |
| Final database rows | 4 |
| Updated duplicate records | 1 |
| Sensitive fixture values stored | 0 |

### Example pipeline output

The logs should show behavior similar to:

```text
WARNING Rate limited on page 2. Retrying in 1.0 seconds.
WARNING Server error on page 3. Retrying in 1 seconds.
INFO Fetched 5 raw records
INFO Saved or updated 5 records
INFO Fetched records: 5
INFO Cleaned records: 5
INFO Unique assets in database: 4
INFO Tenant risk summary:
('tenant_a', 'Data Platform', 1, 42.0)
('tenant_a', 'Security', 1, 92.0)
('tenant_b', 'AI Engineering', 1, None)
('tenant_b', 'Data Platform', 1, 60.0)
INFO Pipeline completed successfully.
```

The timestamps and log formatting may differ.

---

## 16. Database Design

The pipeline uses two SQLite tables.

### 16.1 `asset_owners`

Stores information about asset owners.

It contains owner-related information used by the reporting query, including the owner identifier and department.

### 16.2 `cloud_assets`

Stores the cleaned cloud asset records.

| Column | Description |
|---|---|
| `asset_id` | Unique asset identifier and primary key |
| `name` | Asset name |
| `tenant_id` | Normalized tenant identifier |
| `owner_id` | Associated owner identifier |
| `provider` | Cloud provider |
| `risk_score` | Numeric risk score or NULL |
| `region` | Cloud region |
| `raw_metadata` | Sanitized metadata stored as JSON text |

### Relationship

The asset table is associated with the owner table using `owner_id`.

Conceptually:

```text
asset_owners
------------
owner_id (key)
department
      |
      | owner_id
      |
      v
cloud_assets
------------
asset_id (primary key)
name
tenant_id
owner_id
provider
risk_score
region
raw_metadata
```

The reporting query uses the owner relationship to group asset risk information by tenant and department.

---

## 17. GitHub Actions and Continuous Integration

The repository includes a GitHub Actions workflow:

```text
.github/workflows/grade.yml
```

The workflow automates validation in the GitHub environment.

It checks the project by:

1. Setting up Python.
2. Installing dependencies.
3. Running automated tests.
4. Starting the mock API.
5. Running the pipeline.
6. Running the pipeline again.
7. Verifying that the expected number of unique records remains in the database.
8. Checking that specified sensitive fixture values are not stored.

The test stage runs before the mock API is started. This is intentional: automated tests should not depend on a separately running local API server.

### How to check the workflow

1. Open the GitHub repository.
2. Select the **Actions** tab.
3. Open the latest workflow run.
4. Check each job and step.
5. Confirm that the workflow completed successfully.

A successful run is indicated by a green check mark.

---

## 18. Troubleshooting

### Issue 1: `python` is not recognized

**Cause:** Python may not be installed or may not be available in PATH.

**Solution:**

Try:

```powershell
py --version
```

If that works, use `py` instead of `python` in the setup commands.

### Issue 2: Virtual environment activation is blocked

**Cause:** PowerShell execution policy prevents running activation scripts.

**Solution:**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then:

```powershell
.\venv\Scripts\Activate.ps1
```

### Issue 3: `ModuleNotFoundError: No module named 'requests'`

**Cause:** Dependencies may not have been installed in the active environment.

**Solution:**

Activate the virtual environment and execute:

```bash
pip install -r requirements.txt
```

### Issue 4: Connection refused or unable to connect to the API

**Cause:** The mock API server may not be running.

**Solution:**

Open Terminal 1 and start:

```bash
python mock_api.py
```

Keep it running and retry the pipeline from Terminal 2.

### Issue 5: Address already in use

**Cause:** Another process may already be using port `8000`.

**Solution:**

On Windows, identify the process:

```powershell
netstat -ano | findstr :8000
```

Check the PID and determine whether it is an earlier instance of the mock API. Stop only the process you have identified as the one you intend to close, then restart the mock API.

### Issue 6: Database already exists

**Cause:** The pipeline has been executed previously.

**Solution:**

This is expected. The database is designed to support repeated execution.

Run:

```bash
python pipeline.py
```

The existing records should be updated rather than duplicated.

If you intentionally want to test a completely fresh database, first stop the mock API, then remove the generated database from the project directory.

Windows PowerShell:

```powershell
Remove-Item .\assets.db -ErrorAction SilentlyContinue
```

macOS or Linux:

```bash
rm -f assets.db
```

Restart the mock API and execute the pipeline again.

**Warning:** This permanently removes the local generated database and its stored records. Do not run this command if you need to preserve local database data.

### Issue 7: `no such table: assets`

**Cause:** The project does not use a table named `assets`.

**Solution:**

The correct table names are:

```text
asset_owners
cloud_assets
```

Use:

```sql
SELECT * FROM cloud_assets;
```

### Issue 8: Tests fail because dependencies are missing

**Solution:**

Confirm that the virtual environment is active, then run:

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

---

## 19. Design Decisions and Limitations

### Design decisions

**SQLite instead of a separate database server**

SQLite keeps the assessment easy to run and reproduce without requiring external database installation or credentials.

**Parameterized SQL**

Parameterized queries help prevent SQL injection and ensure that values are handled separately from SQL statements.

**Primary key and upsert**

Using `asset_id` as the primary key and `ON CONFLICT DO UPDATE` ensures duplicate asset records update existing data.

**Recursive sanitization**

Sanitizing nested structures and JSON strings helps prevent sensitive values from being stored inside metadata.

**Bounded retries**

Retries are limited to avoid continuously sending requests to an unavailable API.

### Current limitations

- The project uses a local mock API rather than a production cloud asset service.
- SQLite is suitable for this assessment but may not be ideal for high-concurrency production workloads.
- Sanitization patterns are designed for the known sensitive fields and formats; they cannot guarantee detection of every possible secret format.
- Retry behavior is designed for temporary failures, not permanent API outages.
- The implementation does not include a distributed scheduler or message queue.
- The pipeline is designed as a local batch execution rather than a continuously running ingestion service.

These are reasonable boundaries for the current assessment implementation.

---

## 20. Future Improvements

Potential extensions include:

1. **Production API Integration:** Connect to authenticated cloud asset APIs.
2. **Configuration Management:** Move API URLs, retry settings, and database paths into environment-based configuration.
3. **Structured Logging:** Add JSON logs, correlation IDs, and more detailed operational metrics.
4. **Data Quality Reporting:** Generate a report of rejected, invalid, and transformed records.
5. **Database Scaling:** Move to PostgreSQL for larger datasets and concurrent workloads.
6. **Incremental Ingestion:** Retrieve only newly created or modified records.
7. **Monitoring and Alerting:** Track API failures, retry counts, processing time, and data quality metrics.
8. **Containerization:** Package the pipeline and mock API using Docker.
9. **Scheduling:** Run ingestion periodically through a scheduler or workflow orchestration platform.
10. **Expanded Testing:** Add property-based testing, more malformed-response scenarios, and integration tests.

---

## Quick Start Reference

For someone who has already cloned the repository, the essential commands are below.

**1. Create and activate the environment (Windows PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**2. Install dependencies:**

```powershell
pip install -r requirements.txt
```

**3. Terminal 1 — Start the mock API:**

```powershell
python mock_api.py
```

**4. Terminal 2 — Execute the pipeline:**

```powershell
python pipeline.py
```

**5. Execute it a second time to validate idempotency:**

```powershell
python pipeline.py
```

**6. Inspect the database and security results:**

Use the Python database verification and security verification scripts in Sections 12 and 13.

**7. Run the automated tests:**

```powershell
python -m pytest -v
```

---

## Conclusion

This project demonstrates an end-to-end data ingestion workflow with API integration, pagination, retry handling, data validation, normalization, sensitive-data sanitization, relational database operations, idempotent loading, and automated testing.

A new developer can clone the repository, set up a Python environment, run the mock API, execute the pipeline, inspect the SQLite database, validate the security behavior, and run the test suite without requiring any external cloud account or database server.

The implementation is intentionally reproducible and self-contained, making it suitable for assessment review, local experimentation, and further development.
