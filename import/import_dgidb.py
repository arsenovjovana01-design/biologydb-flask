import pandas as pd
import pymysql
import yaml

# 1) Connect to the database
db = yaml.safe_load(open("db.yaml"))
conn = pymysql.connect(host=db["mysql_host"], user=db["mysql_user"],
                       password=db["mysql_password"], database="biologydb_real")
cursor = conn.cursor()

# 2) Get all genes from our database: gene symbol -> gene_ID
cursor.execute("SELECT gene_ID, gene_symbol FROM genes")
genes = {}
for row in cursor.fetchall():
    genes[row[1]] = row[0]
print(len(genes), "genes in the database")

# 3) Find the header line: the first lines are only a description
skip = 0
f = open("interactions.tsv", encoding="utf-8")
for line in f:
    if line.count("\t") > 5:       # the header has many columns
        break
    skip = skip + 1
f.close()
print("Skipping", skip, "description lines")

# 4) Read the DGIdb file (everything as text)
df = pd.read_csv("interactions.tsv", sep="\t", dtype=str, skiprows=skip)
df = df.fillna("")
df.columns = [c.strip().lower() for c in df.columns]   # e.g. "Gene_Name " -> "gene_name"
print(list(df.columns))

needed = ["gene_name", "drug_name", "interaction_types", "interaction_score", "drug_is_approved"]
for c in needed:
    if c not in df.columns:
        print("Missing column:", c, "- send this output to Claude")
        exit()

# 5) Insert row by row
done = set()                # (gene, drug) pairs already inserted
for row in df.itertuples():
    if row.gene_name not in genes:      # gene not in our database
        continue
    if row.drug_name == "":             # no drug name
        continue
    if (row.gene_name, row.drug_name) in done:   # same pair from another source
        continue
    done.add((row.gene_name, row.drug_name))

    if row.interaction_score == "":
        score = None
    else:
        score = float(row.interaction_score)
    approved = row.drug_is_approved.lower() in ["true", "t", "1"]
    types = row.interaction_types[:100]   # max 100 characters (VARCHAR(100))

    cursor.execute("INSERT INTO dgidb_interactions (gene_ID, drug_name, interaction_type, "
                   "interaction_score, approved) VALUES (%s, %s, %s, %s, %s)",
                   (genes[row.gene_name], row.drug_name[:255], types, score, approved))

conn.commit()
conn.close()
print("Done:", len(done), "gene-drug interactions")
