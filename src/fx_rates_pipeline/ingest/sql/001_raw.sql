CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.fx_rates (
    rate_date  date          NOT NULL,
    base       char(3)       NOT NULL,
    currency   char(3)       NOT NULL,
    rate       numeric(18,6) NOT NULL CHECK (rate > 0),
    loaded_at  timestamptz   NOT NULL DEFAULT now(),
    PRIMARY KEY (rate_date, base, currency)
);
