# API Reference - Document Understanding System v1

The Document Understanding System provides a RESTful API for seamless integration with external CA firm software and automated workflows.

## Base URL
`http://localhost:5000/api/v1`

## Endpoints

### 1. Upload Documents
`POST /api/upload`
Uploads one or more files to the input directory.
- **Payload**: `multipart/form-data` with field `files`.
- **Response**:
```json
{
  "count": 2,
  "message": "Uploaded 2 files"
}
```

### 2. Start Processing
`POST /api/v1/process`
Starts the batch processing pipeline for all documents in the input folder.
- **Response**:
```json
{
  "message": "Processing started"
}
```

### 3. Check Status
`GET /api/v1/status`
Returns the current system status and file counts.
- **Response**:
```json
{
  "input_files": 12,
  "output_files": 5,
  "status": "Processing"
}
```

### 4. Fetch Results
`GET /api/v1/results`
Returns the structured results from the most recent processing run.
- **Response**:
```json
{
  "total_processed": 12,
  "successful": 10,
  "failed": 2,
  "documents_by_type": {
    "Invoice": 5,
    "PAN Card": 2,
    "Unknown": 1
  },
  "documents": [...]
}
```

### 5. Download Reports
`GET /api/v1/download/<report_type>`
- `report_type`: `summary` (CSV) or `excel` (XLSX).

## Rate Limits & Security
- **Max File Size**: 50MB per file.
- **Allowed Formats**: JPG, PNG, PDF, TIFF, BMP.
