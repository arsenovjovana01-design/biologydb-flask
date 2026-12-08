import pandas as pd
import pymysql
import yaml

# 1) Connect to the database
db = yaml.safe_load(open("db.yaml"))
conn = pymysql.connect(host=db["mysql_host"], user=db["mysql_user"],
                       password=db["mysql_password"], database="biologydb_real")
cursor = conn.cursor()

# 2) Get all gene_IDs from our database
cursor.execute("SELECT gene_ID FROM genes")
gene_ids = set()
for row in cursor.fetchall():
    gene_ids.add(row[0])
print(len(gene_ids), "genes in the database")

# 3) Read the UniProt file (everything as text)
df = pd.read_csv("uniprot.tsv", sep="\t", dtype=str)
df = df.fillna("")
print(df.columns)

# 4) Insert row by row
count = 0
for index, row in df.iterrows():
    # GeneID looks like "7157;" -> take the first number
    gene_text = row["GeneID"].split(";")[0]
    if gene_text == "":
        continue
    gene_id = int(gene_text)
    if gene_id not in gene_ids:         # gene not in our database
        continue

    name = row["Protein names"][:500]   # max 500 characters (VARCHAR(500))
    function = row["Function [CC]"].replace("FUNCTION: ", "")

    cursor.execute("INSERT INTO protein (protein_ID, protein_name, `function`, gene_ID) "
                   "VALUES (%s, %s, %s, %s)",
                   (row["Entry"], name, function, gene_id))
    count = count + 1

conn.commit()
conn.close()
print("Done:", count, "proteins")
