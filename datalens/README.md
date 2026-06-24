# DataLens AI — Python Backend

Natural Language Analytics Platform with Multi-Agent LangChain Architecture.

## Architecture

```
User Query (NL)
      │
      ▼
┌─────────────────────────────────────────────────────┐
│              FastAPI Application (main.py)           │
│         POST /api/query/run                         │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│           Multi-Agent Pipeline (LangChain)           │
│                                                     │
│  Stage 1          Stage 2          Stage 3          │
│  Parser Agent  →  SQL Agent    →  Executor          │
│  (NL → intent)   (intent→SQL)    (SQL→DataFrame)    │
│                                      │              │
│                              Stage 4 ▼              │
│                           Viz Planner Agent         │
│                     (DataFrame → Chart + Stats)     │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
               JSON Response to Frontend
         (answer + sql + chart_data + stats + table)
```

## Stack

| Layer           | Technology                          |
|-----------------|-------------------------------------|
| Web Framework   | FastAPI + Uvicorn                   |
| LLM Agents      | LangChain + LangGraph               |
| Cloud LLM       | Anthropic Claude (claude-sonnet-4)  |
| Local LLM       | Ollama (llama3.1:8b)               |
| SQL Engine      | DuckDB (in-memory)                  |
| Data Processing | Pandas + NumPy + PyArrow            |
| Visualization   | Matplotlib + Plotly (server export) |
| Config          | Pydantic Settings + python-dotenv   |
| Export          | openpyxl, fpdf2, pyarrow            |

## Quick Start

```bash
# 1. Clone and enter project
cd datalens

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — add your ANTHROPIC_API_KEY

# 5. Run the server
python main.py
# → http://localhost:8000
# → http://localhost:8000/docs  (Swagger UI)
```

## API Endpoints

| Method | Endpoint                        | Description                    |
|--------|---------------------------------|--------------------------------|
| POST   | /api/query/run                  | Run NL query through pipeline  |
| POST   | /api/dataset/upload             | Upload CSV/Excel/JSON/Parquet  |
| GET    | /api/dataset/schema/{id}        | Get dataset schema + stats     |
| GET    | /api/dataset/list               | List loaded datasets           |
| GET    | /api/history/list               | Query history                  |
| DELETE | /api/history/clear              | Clear history                  |
| POST   | /api/export/download            | Export results (CSV/Excel/JSON)|
| GET    | /api/health                     | System health check            |

## Query Example

```bash
curl -X POST http://localhost:8000/api/query/run \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show top 5 products by revenue",
    "dataset_id": "sales_q1_2024"
  }'
```

## Local Inference (Offline Mode)

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull llama3.1:8b

# Set in .env:
LLM_MODE=local
OLLAMA_MODEL=llama3.1:8b
```

## Project Structure

```
datalens/
├── main.py              # FastAPI app + lifespan
├── config.py            # Pydantic settings (env vars)
├── schemas.py           # Request/Response models
├── requirements.txt
├── .env.example
├── agents/
│   ├── pipeline.py      # Multi-agent orchestrator
│   ├── parser_agent.py  # Stage 1: NL → intent
│   ├── sql_agent.py     # Stage 2: intent → SQL
│   ├── executor.py      # Stage 3: SQL → DataFrame
│   └── viz_agent.py     # Stage 4: DataFrame → viz plan
├── api/
│   └── routes/
│       ├── query.py     # /api/query/*
│       ├── dataset.py   # /api/dataset/*
│       ├── history.py   # /api/history/*
│       ├── export.py    # /api/export/*
│       └── health.py    # /api/health
├── utils/
│   ├── dataset_store.py # DuckDB dataset registry
│   ├── history_store.py # In-memory query log
│   ├── cache.py         # Query result cache
│   ├── pii.py           # PII masking
│   └── logger.py        # Structured logging
└── data/
    └── uploads/         # Uploaded dataset files
```
