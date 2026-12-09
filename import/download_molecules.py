import pandas as pd
import requests

# ChEMBL indications have no drug NAME, only the ChEMBL ID.
# This script asks the ChEMBL API for the name and type of every drug.

df = pd.read_csv("chembl_indications.tsv", sep="\t", dtype=str)
ids = sorted(set(df["parent_molecule_chembl_id"].dropna()))
print(len(ids), "different drugs")

rows = []
for start in range(0, len(ids), 50):            # 50 IDs per request
    part = ids[start:start + 50]
    url = "https://www.ebi.ac.uk/chembl/api/data/molecule.json"
    params = {"molecule_chembl_id__in": ",".join(part), "limit": 50}
    data = requests.get(url, params=params, timeout=60).json()
    for m in data["molecules"]:
        rows.append([m["molecule_chembl_id"], m["pref_name"], m["molecule_type"]])
    print(start + len(part), "of", len(ids))

out = pd.DataFrame(rows, columns=["chembl_id", "name", "molecule_type"])
out.to_csv("chembl_molecules.tsv", sep="\t", index=False)
print("Done:", len(out), "drugs saved")
