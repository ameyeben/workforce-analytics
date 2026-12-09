
# INC-001: Data USA API Failure

> **Status:** Unresolved  
> **Severity:** High  
> **Report Date:** 2026-12-08  
> **Component:** Data Extraction  
> **Project:** Healthcare and Education Workforce Analytics Database

---

## 1. Summary

The Data USA API returns HTTP 500 errors during data
retrieval. The remote ClickHouse database reports that
its filesystem has no available storage space.

This incident prevents the extraction of workforce
statistics required for the project.

## 2. Technical Details

| Attribute | Value |
| :--- | :--- |
| HTTP Status | 500 Internal Server Error |
| Database Engine | ClickHouse |
| Database Error Code | 75 |
| Operating System Error | 28 |
| Exception | `CANNOT_WRITE_TO_FILE_DESCRIPTOR` |
| Error Type | `UpstreamInternalError` |
| Total Storage | 872.07 GiB |
| Available Storage | 0.00 B |
| Filesystem | `/dev/root` |
| Mount Point | `/` |
| Affected Directory | `/var/lib/clickhouse/tmp/` |

### 2.1 Error Message

```text
Code: 75. DB::ErrnoException:
Cannot write to file.
errno: 28
strerror: No space left on device.

(CANNOT_WRITE_TO_FILE_DESCRIPTOR)

Total space: 872.07 GiB
Available space: 0.00 B
Mount point: /
Filesystem: /dev/root
```

### 2.2 Cause Analysis

The remote ClickHouse database cannot create temporary
files because its filesystem has no available storage.

The API receives the request, but the database fails
during session initialization.

The underlying cause of the storage exhaustion is
unknown.

The error occurs on external infrastructure. Changes
to the local Python application or PostgreSQL database
cannot correct this condition.

## 3. Diagnostic Tests

| ID | Test | Result |
| :--- | :--- | :--- |
| DT-01 | API connectivity | PASS |
| DT-02 | Metadata retrieval | PASS |
| DT-03 | Original workforce query | FAIL |
| DT-04 | Simplified workforce query | FAIL |
| DT-05 | Alternative API hostname | FAIL |
| DT-06 | Independent dataset query | FAIL |
| DT-07 | Subsequent API retry | FAIL |

All failed data retrieval tests returned HTTP 500
with the same storage error.

### 3.1 Tested API Hosts

- `https://api.datausa.io/tesseract`
- `https://honolulu-api.datausa.io/tesseract`

### 3.2 Tested Data Cubes

- `pums_1`
- `acs_yg_total_population_5`

### 3.3 Independent Diagnostic Request

**Endpoint:** `data.jsonrecords`

| Parameter | Value |
| :--- | :--- |
| `cube` | `acs_yg_total_population_5` |
| `drilldowns` | `State,Year` |
| `measures` | `Population` |
| `include` | `Year:2023` |
| `limit` | `100,0` |

The independent query returned the same storage error.
This confirms that the failure is not limited to the
selected workforce dataset.

## 4. Project Impact

### 4.1 Operational Components

- PostgreSQL database
- Docker environment
- Relational schema
- Primary and foreign key constraints
- Database integrity tests
- Python HTTP request implementation

All seven database tables exist. All 10 planned
database integrity tests passed.

### 4.2 Blocked Components

- Source data extraction
- Data transformation
- Database loading
- Workforce analysis
- Comparative reports

## 5. Proposed Mitigation

Obtain data directly from the original government
data providers.

| Data Source | Purpose |
| :--- | :--- |
| Census Bureau ACS PUMS | Annual workforce estimates |
| Census Bureau ACS PUMS | Occupation distributions |
| Census Bureau ACS PUMS | Wage estimates |
| Census Bureau ACS PUMS | Geographic comparisons |
| BLS CES | Monthly payroll employment, if required |

### 5.1 Alternative Data Pipeline

```mermaid
flowchart TD
    A[Census Bureau ACS PUMS] --> B[Python Extraction]
    B --> C[Filter Workforce Records]
    C --> D[Apply Survey Weights]
    D --> E[Aggregate Statistics]
    E --> F[PostgreSQL Database]
    F --> G[SQL Analysis]
    G --> H[Comparative Reports]
```

The existing Data USA extraction implementation will
remain in the repository.

## 6. Risks and Limitations

- The alternative data source requires instructor
  approval.
- Calculated statistics may differ from Data USA
  statistics.
- Survey periods and population definitions must
  remain consistent.
- Annual workforce estimates and monthly payroll
  employment counts measure different populations.
- Successful execution of the original Data USA
  queries remains unverified.

## 7. Resolution Checklist

### Primary Resolution

- [ ] Data USA restores API functionality.
- [ ] Verify successful HTTP 200 responses.
- [ ] Validate workforce query results.
- [ ] Complete the extraction pipeline.

### Alternative Resolution

- [ ] Obtain instructor approval.
- [ ] Obtain Census Bureau source data.
- [ ] Validate source attributes.
- [ ] Implement filtering and aggregation.
- [ ] Validate calculated statistics.
- [ ] Load data into PostgreSQL.

## 8. Supporting Evidence

- [API Error Log](../reports/incidents/INC-001_datausa_api_error.log)
- [API Diagnostic Script](../scripts/explore_api.py)
- [Database Schema](../sql/schema.sql)
- [Database Integrity Tests](../tests/schema_tests.sql)
- [Integrity Test Results](../reports/schema_test_results.txt)

## 9. References

- [Assigned Data USA Dataset](https://datausa.io/profile/naics/educational-services-health-care-social-assistance)
- [Data USA API Documentation](https://datausa.io/about/api)
- [Data USA Dataset Methodology](https://datausa.io/about/datasets/)
- [Census Bureau ACS PUMS](https://www.census.gov/programs-surveys/acs/microdata/access/2023.html)
- [BLS Current Employment Statistics](https://www.bls.gov/ces/)

---

## Revision History

| Version | Date | Description |
| :--- | :--- | :--- |
| 1.0 | 2026-12-08 | Initial incident report |
