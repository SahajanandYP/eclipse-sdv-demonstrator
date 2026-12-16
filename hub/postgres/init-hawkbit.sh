#!/bin/sh
# Runs once, when the PostgreSQL data volume is first created: separate database and user for hawkBit.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE USER hawkbit WITH PASSWORD '${HAWKBIT_DB_PASSWORD}';
CREATE DATABASE hawkbit OWNER hawkbit;
EOSQL
