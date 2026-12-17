# ShopAssist AI

ShopAssist is a Streamlit customer-support app backed by SQLite and the Groq API.

## Run locally

Use Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set `GROQ_API_KEY` in a `.env` file next to `agent.py` (never commit that file), then start the app:

```powershell
streamlit run app.py
```

The app creates the SQLite schema on startup. A new database is intentionally empty; to add the included
sample records for local testing, run:

```powershell
python generate_data.py
```

The sample-data command is additive and safe to run more than once; it does not delete existing database records.
Set `SHOPEASE_DB` to use a different SQLite file, and `SHOPASSIST_MODEL` to override the default Groq model.

Run the local tests with:

```powershell
python -m unittest discover -s tests
```

## Streamlit Community Cloud

Deploy `app.py` with `requirements.txt` as the dependency file. In the app's **Settings > Secrets**, add:

```toml
GROQ_API_KEY = "your-groq-api-key"
```

Cloud SQLite storage is local to the app instance and is not a durable shared database. The deployed app creates
an empty schema automatically; add application data through your own approved data workflow.