# DataLens AI

DataLens AI is a local, multi-agent analytics copilot that turns natural-language questions into SQL results, charts, KPIs, insights, and recommendations. It combines a React dashboard with a FastAPI backend, DuckDB, and a local LLM served by Ollama.

## Features

- Upload CSV, Excel, JSON, and Parquet datasets.
- Ask questions about trends, comparisons, rankings, filters, and grouped metrics.
- Explore generated SQL, result tables, visualizations, and analytical summaries.
- Generate KPIs, anomaly findings, possible contributing factors, forecasts, and recommendations.
- Export query results and generate PDF reports.
- Run a source-grounded evaluation suite to measure answer accuracy and response time.

## Architecture

The coordinator selects the agents needed for each question. The parser interprets the request using the dataset schema, the SQL agent builds a query, and DuckDB executes it. Analytical agents use the resulting data to produce dashboard outputs.

```mermaid
flowchart TD
    UI[React dashboard] --> API[FastAPI]
    API --> C[Coordinator]
    C --> S[Schema and intent parsing]
    S --> Q[SQL generation and validation]
    Q --> D[DuckDB execution]
    D --> A[Charts, KPIs, insights and reports]
    A --> UI
```

## Benchmark results

An evaluation of 100 questions across HR, retail, and healthcare datasets produced the following results in the local environment.

| Metric | Result |
| --- | --- |
| Verified result accuracy | 92/100 (92%) |
| SQL execution success | 98/100 (98%) |
| Average API response time | 34.9 s |
| 95th percentile API response time | 42.3 s |
| Chart generation | 3/3 requested cases |

Expected results were calculated from source data. The benchmark includes 34 HR, 33 retail, and 33 healthcare questions. Chart coverage is limited to three cases. Results apply to this custom benchmark and local setup. See the [evaluation guide](datalens/evaluation/README.md) for scoring details.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Uvicorn |
| Data processing | Pandas, NumPy, PyArrow |
| SQL engine | DuckDB |
| Local LLM | Ollama, Qwen2.5-Coder 7B |
| Reporting | PDF and tabular exports |

## Getting started

### Prerequisites

- Python 3.10 or newer
- Node.js and npm
- Ollama with the configured model available locally

### 1. Start Ollama

```powershell
ollama pull qwen2.5-coder:7b
ollama serve
```

If Ollama is already running, leave it running and skip `ollama serve`.

### 2. Start the backend

From the repository root, run the following in PowerShell.

```powershell
cd datalens
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env before starting the server. Set LLM_MODE=local and
# OLLAMA_MODEL=qwen2.5-coder:7b, and remove unused cloud settings.
python -m uvicorn main:app --reload --port 8000
```

The backend reads settings from `datalens/.env`. Set `LLM_MODE=local`, `OLLAMA_MODEL=qwen2.5-coder:7b`, and `OLLAMA_BASE_URL=http://localhost:11434` there as needed. The current backend uses local Ollama inference.

### 3. Start the frontend

Open a second terminal at the repository root.

```powershell
cd datalens/frontend
npm install
npm run dev
```

Open the URL printed by Vite, usually [http://localhost:5173](http://localhost:5173). API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### 4. Explore a dataset

Upload a dataset in the dashboard, select it, and ask a question such as:

- Show monthly sales trend
- Show total sales by region
- Count employees by department
- Show average monthly income by gender

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/dataset/upload` | Upload a dataset |
| GET | `/api/dataset/list` | List datasets |
| GET | `/api/dataset/schema/{dataset_id}` | Inspect the schema |
| POST | `/api/query/run` | Run a natural-language question |
| GET | `/api/history/list` | View query history |
| POST | `/api/export/download` | Export query results |
| GET | `/api/reports/{filename}` | Download a generated PDF |
| GET | `/api/health` | Check service health |

Example query body for `POST /api/query/run`, using an ID returned by the upload endpoint.

```json
{
  "question": "Show total sales by region",
  "dataset_id": "your_dataset_id"
}
```

## Project structure

```text
.
└── datalens/
    ├── main.py              # FastAPI application
    ├── config.py            # Environment settings
    ├── schemas.py           # API models
    ├── agents/              # Parsing, SQL, analytics, and orchestration
    ├── api/routes/          # API endpoints
    ├── utils/               # Dataset storage, LLM client, cache, and helpers
    ├── evaluation/          # Benchmark cases and evaluation runner
    ├── frontend/            # React dashboard
    └── requirements.txt     # Python dependencies
```

## Run the benchmark

Start the backend and upload the source datasets. Update the `dataset_id` values in a copy of `datalens/evaluation/cases.expanded100.json` to match the IDs returned by your backend. From the `datalens` directory, run:

```powershell
python evaluation/run_evaluation.py evaluation/cases.expanded100.json --base-url http://localhost:8000 --output evaluation/results.expanded100.json
```

Use the path to your edited copy in the command if you saved it under a different name. The runner saves per-question results and a scorecard.

The benchmark builder expects these source files in `datalens/data/uploads/`.

| Dataset | Expected filename |
| --- | --- |
| IBM HR Analytics Employee Attrition and Performance | `IBM-HR-Analytics-Employee-Attrition-and-Performance-Revised.csv` |
| Sample Superstore | `Sample - Superstore_UTF8.csv` |
| Synthetic hospital data | `HospitalSynthetic1_cleaned.csv` |

These files are excluded from Git. Use the same source versions for comparable results and check their redistribution terms. The healthcare file must use the column names and category encoding expected by the builder.

## Configuration

The frontend defaults to `http://127.0.0.1:8000`. Set `VITE_API_BASE_URL` in `datalens/frontend/.env` to change it. Set `DATALENS_CORS_ORIGINS` on the backend to a comma-separated list of frontend origins when using a different address.

## Privacy and local files

Keep credentials in `.env` files and uploaded datasets on your local machine. The Git ignore rules exclude environment files, uploads, and newly generated reports. Review files before sharing them, including any reports already tracked in Git.

## Dashboard screenshots

The dashboard supports dataset selection, natural-language queries, charts, SQL inspection, and result exports. Screenshots can be added here after capturing the dashboard with a sample dataset.

## License

Copyright © 2026 Himesh Jadhav. All rights reserved. Use, copying, modification, or distribution requires prior written permission, subject to applicable law and GitHub's Terms of Service. See [LICENSE](LICENSE). Dataset licenses are separate.
