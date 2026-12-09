import pandas as pd
import pymysql
import yaml

# Re-imports ONLY diseases + mutation_diseases (genes and mutations stay as they are).
# Fix: ClinVar separates diseases with "|" AND with ";"

# 1) Connect to the database
db = yaml.safe_load(open("db.yaml"))
conn = pymysql.connect(host=db["mysql_host"], user=db["mysql_user"],
                       password=db["mysql_password"], database="biologydb_real")
cursor = conn.cursor()

# 2) The columns we need from the ClinVar file
columns = ["VariationID", "GeneID", "PhenotypeList", "Assembly"]

# 3) Remember what is already done
mutations_done = set()
diseases_done = {}          # disease name -> disease_ID
next_disease_id = 1

# 4) Read the file in pieces of 100,000 rows
for df in pd.read_csv("variant_summary.txt", sep="\t", usecols=columns,
                      chunksize=100000, nrows=None):

    # 5) Same filter as in import_clinvar.py
    df = df[df["Assembly"] == "GRCh38"]
    df = df[df["GeneID"] != -1]
    df = df.fillna("")

    for row in df.itertuples():
        if row.VariationID in mutations_done:
            continue
        mutations_done.add(row.VariationID)

        # NEW: turn ";" into "|", then split on "|"
        names = row.PhenotypeList.replace(";", "|").split("|")

        for name in set(names):
            name = name.strip()
            if name == "" or name == "not provided" or name == "not specified":
                continue
            if name not in diseases_done:
                cursor.execute("INSERT INTO diseases (disease_ID, disease_name) VALUES (%s, %s)",
                               (next_disease_id, name))
                diseases_done[name] = next_disease_id
                next_disease_id = next_disease_id + 1
            cursor.execute("INSERT INTO mutation_diseases (mutation_ID, disease_ID) VALUES (%s, %s)",
                           (row.VariationID, diseases_done[name]))

    # 6) Save this piece
    conn.commit()
    print(len(mutations_done), "mutations so far")

conn.close()
print("Done:", len(diseases_done), "diseases")
