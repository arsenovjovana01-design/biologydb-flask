import pandas as pd
import pymysql
import yaml

# 1) Connect to the database
db = yaml.safe_load(open("db.yaml"))
conn = pymysql.connect(host=db["mysql_host"], user=db["mysql_user"],
                       password=db["mysql_password"], database="biologydb_real")
cursor = conn.cursor()

# 2) The columns we need from the ClinVar file
columns = ["VariationID", "Name", "Type", "GeneID", "GeneSymbol",
           "ClinicalSignificance", "PhenotypeList", "Assembly", "Chromosome", "Start"]

# 3) Remember what is already in the database
genes_done = set()
mutations_done = set()
diseases_done = {}          # disease name -> disease_ID
next_disease_id = 1

# 4) Read the file in pieces of 100,000 rows
for df in pd.read_csv("variant_summary.txt", sep="\t", usecols=columns,
                      dtype={"Chromosome": str}, chunksize=100000, nrows=None):

    # 5) Filter
    df = df[df["Assembly"] == "GRCh38"]
    df = df[df["GeneID"] != -1]
    df = df.fillna("")

    # 6) Insert row by row
    for row in df.itertuples():

        # gene
        if row.GeneID not in genes_done:
            cursor.execute("INSERT INTO genes (gene_ID, gene_symbol) VALUES (%s, %s)",
                           (row.GeneID, row.GeneSymbol))
            genes_done.add(row.GeneID)

        # mutation
        if row.VariationID in mutations_done:
            continue
        cursor.execute("INSERT INTO mutations (mutation_ID, mutation_name, mutation_type, "
                       "chromosome, position, effect, gene_ID) "
                       "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                       (row.VariationID, row.Name, row.Type, row.Chromosome,
                        row.Start, row.ClinicalSignificance, row.GeneID))
        mutations_done.add(row.VariationID)

        # diseases
        for name in set(row.PhenotypeList.split("|")):
            if name == "" or name == "not provided" or name == "not specified":
                continue
            if name not in diseases_done:
                cursor.execute("INSERT INTO diseases (disease_ID, disease_name) VALUES (%s, %s)",
                               (next_disease_id, name))
                diseases_done[name] = next_disease_id
                next_disease_id = next_disease_id + 1
            cursor.execute("INSERT INTO mutation_diseases (mutation_ID, disease_ID) VALUES (%s, %s)",
                           (row.VariationID, diseases_done[name]))

    # 7) Save this piece
    conn.commit()
    print(len(mutations_done), "mutations so far")

conn.close()
print("Done:", len(genes_done), "genes,", len(mutations_done), "mutations,",
      len(diseases_done), "diseases")
