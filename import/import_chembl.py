import pandas as pd
import pymysql
import yaml

# 1) Connect to the database
db = yaml.safe_load(open("db.yaml"))
conn = pymysql.connect(host=db["mysql_host"], user=db["mysql_user"],
                       password=db["mysql_password"], database="biologydb_real")
cursor = conn.cursor()

# 2) All diseases from our database: name in lowercase -> disease_ID
cursor.execute("SELECT disease_ID, disease_name FROM diseases")
diseases = {}
for row in cursor.fetchall():
    diseases[row[1].lower()] = row[0]
print(len(diseases), "diseases in the database")

# 3) Drug names: chembl_id -> (name, type)
mol = pd.read_csv("chembl_molecules.tsv", sep="\t", dtype=str).fillna("")
drugs = {}
for row in mol.itertuples():
    drugs[row.chembl_id] = (row.name, row.molecule_type)

# 4) The indications (drug -> disease)
df = pd.read_csv("chembl_indications.tsv", sep="\t", dtype=str).fillna("")

treatments_done = {}        # chembl_id -> treatment_ID
links_done = set()          # (disease_ID, treatment_ID)
next_treatment_id = 1

for row in df.itertuples():
    # find the disease: first by EFO term, then by MeSH heading
    if row.efo_term.lower() in diseases:
        disease_id = diseases[row.efo_term.lower()]
    elif row.mesh_heading.lower() in diseases:
        disease_id = diseases[row.mesh_heading.lower()]
    else:
        continue                                # disease not in our database

    chembl_id = row.parent_molecule_chembl_id
    if chembl_id not in drugs or drugs[chembl_id][0] == "":
        continue                                # drug without a name

    # treatment (only once per drug)
    if chembl_id not in treatments_done:
        name, molecule_type = drugs[chembl_id]
        cursor.execute("INSERT INTO treatments (treatment_ID, treatment_name, treatment_type, chembl_ID) "
                       "VALUES (%s, %s, %s, %s)",
                       (next_treatment_id, name, molecule_type, chembl_id))
        treatments_done[chembl_id] = next_treatment_id
        next_treatment_id = next_treatment_id + 1

    # link disease <-> treatment (only once)
    link = (disease_id, treatments_done[chembl_id])
    if link not in links_done:
        cursor.execute("INSERT INTO disease_treatments (disease_ID, treatment_ID) VALUES (%s, %s)", link)
        links_done.add(link)

conn.commit()
conn.close()
print("Done:", len(treatments_done), "treatments,", len(links_done), "disease-treatment links")
