# Workforce Analytics

This PostgreSQL database uses 2023 Census ACS PUMS data to show employment and wages in Michigan's education and health care sectors. The demo runs two SQL queries.

## Restore the database

Use Docker with the Compose plugin. Run these commands from the project folder in a terminal.

1. Put the supplied `workforce_analytics.dump` in the project folder.
2. Copy the example configuration if you do not have a local `.env` file.

   ```sh
   cp .env.example .env
   ```

3. Set `POSTGRES_PASSWORD` in `.env` to a local password. Keep `.env` private.
4. Start PostgreSQL.

   ```sh
   docker compose up -d --wait
   ```

5. Restore the backup once into an empty database. If the seven project tables already contain data, go to [Run the demo](#run-the-demo).

   ```sh
   docker compose exec -T postgres sh -c 'pg_restore --single-transaction --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < workforce_analytics.dump
   ```

The backup contains the table definitions and the Michigan 2023 data.

## Run the demo

Run the file from the project folder.

```sh
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/demo.sql
```

The first query shows 671,573 estimated workers in health care and social assistance and 408,156 in educational services. The second query shows the five occupation groups with the most estimated workers in health care and social assistance. It includes the weighted average annual wage for each group in 2023 dollars.

## Rebuild from Census files

Use this option if you have the original Michigan 2023 Census CSV and the matching code-list workbook. Use a separate empty database for this procedure.

1. Create the tables.

   ```sh
   docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/schema.sql
   ```

2. Set up a Python virtual environment and install the packages in `requirements.txt`.
3. Follow the [ETL guide](docs/etl.md) to export the Census data and load the result into PostgreSQL.
4. Run the demo. The rebuilt database should give the same results as the restored backup.
