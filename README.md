# E-commerce data pipeline (Mercado Libre + Kommo → SQL Server)

A Python pipeline I built and ran in production in 2023 at a 30-person e-commerce company in Buenos Aires, where I was the go-to person for systems.

## What it does

Every 2 minutes, a Windows Task Scheduler job runs `main.database.py`, which:

1. **Pulls new data from two APIs** since the last successful run:
   - **Mercado Libre** (`MeLi_orders.py`): orders, billing info, shipments and item visits.
   - **Kommo CRM** (`Kommo.py`): leads, contacts, pipeline status and catalog items.
2. **Loads it into SQL Server** (`database.py`): upserts into tables such as `Orders`, `orderitems`, `MELIBillingInfo`, `meli_shipping_data`, `meli_visitas`, `lead_information`, `kommo_contacts`, `kommo_lead_items` and `CatalogElements`, using `pyodbc` with parameterized queries.
3. **Builds derived tables** for reporting (for example, order notes and normalized daily metrics), which fed the sales team's dashboards in Looker Studio and Power BI.
4. **Logs each run** and uses the last run's timestamp to fetch only new records. A run took 10–50 seconds depending on volume.

## How it's organized

| File | Role |
|---|---|
| `main.database.py` | Entry point: orchestrates extraction, loading and logging |
| `MeLi_orders.py` | Mercado Libre API client, including OAuth token refresh |
| `Kommo.py` | Kommo CRM API client, with retries and OAuth token refresh |
| `database.py` | SQL Server connection and all insert/update/select logic |
| `Sheets.py` | Writes run status and lead summaries to Google Sheets |
| `tipos_logistica.py`, `json_longest.py` | Small helpers used while exploring the API responses |

## Lessons learned

- **Token expiry is the main failure mode.** One day orders stopped arriving: the logs showed 401 errors because the Mercado Libre access token had expired and the automatic refresh was failing. I renewed it, added retries and an alert, and reloaded the missing period so no orders were lost.
- **Credentials belong in environment variables**, not in files that travel with the code. Everything is read from `.env` (see `.env.example`).

## Running it

```bash
pip install pyodbc requests python-dotenv google-api-python-client google-auth
cp .env.example .env   # fill in your own credentials
python main.database.py
```

It needs the Microsoft ODBC Driver 18 for SQL Server and API credentials for Mercado Libre and Kommo.

---

This is a cleaned copy of the original code: credentials, account IDs and company data were removed. Code comments are partly in Spanish.
