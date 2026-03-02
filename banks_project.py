import pandas as pd
import numpy as np
import sqlite3
from datetime import datetime

def log_progress(message):
    timestamp_format = "%Y-%m-%d %H:%M:%S"  
    now = datetime.now()
    timestamp = now.strftime(timestamp_format)
    with open("code_log.txt", "a") as f:
        f.write(timestamp + " : " + message + "\n")


def extract(url):
    tables = pd.read_html(url)

    target_df = None
    for t in tables:
        cols = [str(c) for c in t.columns]
        if "Market cap (US$ billion)" in cols:
            target_df = t
            break

    if target_df is None:
        raise ValueError("Could not find the 'By market capitalization' table.")

    df = target_df.head(10).copy()

    df["Market cap (US$ billion)"] = df["Market cap (US$ billion)"].astype(str).str.strip()
    df["Market cap (US$ billion)"] = df["Market cap (US$ billion)"].astype(float)

    df.rename(columns={"Market cap (US$ billion)": "MC_USD_Billion"}, inplace=True)

    if "Bank name" in df.columns:
        df.rename(columns={"Bank name": "Name"}, inplace=True)
    elif "Name" not in df.columns:
        df.rename(columns={df.columns[1]: "Name"}, inplace=True)

    cols_out = [c for c in ["Rank", "Name", "MC_USD_Billion"] if c in df.columns]
    df = df[cols_out]

    return df

def transform(df, exchange_rate_file):

    exchange_rate_df = pd.read_csv(exchange_rate_file)

    exchange_rate_df.columns = [c.strip().lower() for c in exchange_rate_df.columns]

    currency_col = [c for c in exchange_rate_df.columns if "currency" in c][0]
    rate_col = [c for c in exchange_rate_df.columns if "rate" in c][0]

    exchange_rate = dict(zip(exchange_rate_df[currency_col], exchange_rate_df[rate_col]))

    gbp_rate = float(exchange_rate['GBP'])
    eur_rate = float(exchange_rate['EUR'])
    inr_rate = float(exchange_rate['INR'])

    df['MC_GBP_Billion'] = [np.round(x * gbp_rate, 2) for x in df['MC_USD_Billion']]
    df['MC_EUR_Billion'] = [np.round(x * eur_rate, 2) for x in df['MC_USD_Billion']]
    df['MC_INR_Billion'] = [np.round(x * inr_rate, 2) for x in df['MC_USD_Billion']]

    return df

def load_to_csv(df, output_file):
    df.to_csv(output_file, index=False)

def load_to_db(df, sql_connection, table_name):
    df.to_sql(table_name, sql_connection, if_exists='replace', index=False)

def run_queries(query, sql_connection):
    print("\nQuery:", query)
    output = pd.read_sql(query, sql_connection)
    print(output)

url = "https://web.archive.org/web/20230908091635/https://en.wikipedia.org/wiki/List_of_largest_banks"
exchange_rate_file = "exchange_rate.csv"
output_file = "Largest_banks_data.csv"

# ---- Start ETL ----
log_progress("Preliminaries complete. Initiating ETL process")

# Extract
df_extracted = extract(url)
log_progress("Data extraction complete. Initiating Transformation process")

# Transform
df_transformed = transform(df_extracted, exchange_rate_file)
log_progress("Data transformation complete. Initiating Loading process")

print(df_transformed)
print("MC_EUR_Billion (5th bank):", df_transformed['MC_EUR_Billion'][4])

# Load to CSV
load_to_csv(df_transformed, output_file)
log_progress("Data saved to CSV file")

# Load to Database
conn = sqlite3.connect("Banks.db")
log_progress("SQL Connection initiated")

load_to_db(df_transformed, conn, "Largest_banks")
log_progress("Data loaded to Database as a table, Executing queries")

# Run Queries 
run_queries("SELECT * FROM Largest_banks", conn)
run_queries("SELECT AVG(MC_GBP_Billion) AS AVG_MC_GBP_Billion FROM Largest_banks", conn)
run_queries("SELECT Name FROM Largest_banks LIMIT 5", conn)

log_progress("Executed SQL queries")

conn.close()