from flask import Flask, render_template, request, abort, jsonify
from flaskext.mysql import MySQL
import yaml

app = Flask(__name__)
db = yaml.load(open("db.yaml"), Loader=yaml.FullLoader)
app.config['MYSQL_DATABASE_HOST'] = db['mysql_host']
app.config['MYSQL_DATABASE_USER'] = db['mysql_user']
app.config['MYSQL_DATABASE_PASSWORD'] = db['mysql_password']
app.config['MYSQL_DATABASE_DB'] = db['mysql_db']
mysql = MySQL()
mysql.init_app(app)

@app.route("/")
def home():
    cursor = mysql.connect().cursor()

    cursor.execute("SELECT COUNT(*) FROM genes")
    anzahl = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM diseases")
    n_diseases = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM mutations")
    n_mutations = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM dgidb_interactions")
    n_dgidb = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM treatments")
    n_treatments = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM protein")
    n_proteins = cursor.fetchone()[0]

    return render_template("home.html", anzahl=anzahl, n_diseases=n_diseases, n_mutations=n_mutations, n_dgidb=n_dgidb, n_treatments=n_treatments, n_proteins=n_proteins)

@app.route("/genes")
def genes():
    q = request.args.get("q", "")
    page = request.args.get("page", 1, type=int)
    offset = (page - 1) * 100
    cursor = mysql.connect().cursor()

    cursor.execute("SELECT COUNT(*) FROM genes WHERE gene_symbol LIKE %s", ("%" + q + "%",))
    n_genes = cursor.fetchone()[0]
    pages = (n_genes + 99) // 100

    cursor.execute("SELECT * FROM genes WHERE gene_symbol LIKE %s ORDER BY gene_symbol LIMIT 100 OFFSET %s",
                   ("%" + q + "%", offset))
    rows = cursor.fetchall()
    return render_template("genes.html", q=q, rows=rows, page=page, pages=pages, n_genes=n_genes)

@app.route("/gene/<int:gene_id>")
def gene_detail(gene_id):
    cursor = mysql.connect().cursor()

    page = request.args.get("page", 1, type=int)
    offset = (page - 1) * 20

    drug_page = request.args.get("drug_page", 1, type=int)
    drug_offset = (drug_page - 1) * 20

    cursor.execute("SELECT * FROM genes WHERE gene_ID = %s", (gene_id,))
    gene = cursor.fetchone()

    cursor.execute("SELECT protein_ID, protein_name, `function` FROM protein WHERE gene_ID = %s", (gene_id,))
    proteins = cursor.fetchall()

    cursor.execute("""
        SELECT DISTINCT d.disease_ID, d.disease_name
        FROM mutations m
        JOIN mutation_diseases md ON m.mutation_ID = md.mutation_ID
        JOIN diseases d ON md.disease_ID = d.disease_ID
        WHERE m.gene_ID = %s
        ORDER BY d.disease_name
    """, (gene_id,))
    diseases = cursor.fetchall()

    cursor.execute("""
        SELECT COUNT(DISTINCT md.disease_ID)
        FROM mutations m
        JOIN mutation_diseases md ON m.mutation_ID = md.mutation_ID
        WHERE m.gene_ID = %s
    """, (gene_id,))
    n_diseases = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM mutations WHERE gene_ID = %s", (gene_id,))
    n_mutations = cursor.fetchone()[0]
    pages = (n_mutations + 19) // 20

    cursor.execute("""
        SELECT mutation_name, effect, mutation_ID
        FROM mutations
        WHERE gene_ID = %s
        ORDER BY mutation_ID
        LIMIT 20 OFFSET %s
    """, (gene_id, offset))
    clinvar = cursor.fetchall()

    cursor.execute("""
        SELECT drug_name, interaction_type, interaction_score, approved
        FROM dgidb_interactions WHERE gene_ID = %s
        ORDER BY interaction_score DESC
        LIMIT 20 OFFSET %s
    """, (gene_id, offset))
    drugs = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM dgidb_interactions WHERE gene_ID = %s", (gene_id,))
    n_drugs = cursor.fetchone()[0]
    drug_pages = (n_drugs + 19) // 20

    cursor.execute("""
        SELECT effect, COUNT(*)
        FROM mutations
        WHERE gene_ID = %s
        AND effect IN ('Pathogenic', 'Likely pathogenic',
              'Uncertain significance', 'Likely benign', 'Benign',
              'Conflicting classifications of pathogenicity')
        GROUP BY effect
        ORDER BY COUNT(*) DESC
    """, (gene_id,))
    gene_clinvar_stats = cursor.fetchall()

    return render_template("gene_detail.html", gene=gene, proteins=proteins,
                           diseases=diseases, clinvar=clinvar, drugs=drugs,
                           gene_clinvar_stats=gene_clinvar_stats,
                           page=page, pages=pages, n_mutations=n_mutations,
                           n_diseases=n_diseases, n_drugs=n_drugs, drug_page=drug_page, drug_pages=drug_pages)

@app.route("/diseases")
def diseases():
    q = request.args.get("q", "")
    page = request.args.get("page", 1, type=int)
    offset = (page - 1) * 100
    cursor = mysql.connect().cursor()

    cursor.execute("SELECT COUNT(*) FROM diseases WHERE disease_name LIKE %s", ("%" + q + "%",))
    n_diseases = cursor.fetchone()[0]
    pages = (n_diseases + 99) // 100

    cursor.execute("""
        SELECT * FROM diseases
        WHERE disease_name LIKE %s
        ORDER BY disease_name
        LIMIT 100 OFFSET %s
    """, ("%" + q + "%", offset))
    rows = cursor.fetchall()

    return render_template("diseases.html", q=q, rows=rows, page=page, pages=pages, n_diseases=n_diseases)

@app.route("/disease/<int:disease_id>")
def disease_detail(disease_id):

    cursor = mysql.connect().cursor()

    page = request.args.get("page", 1, type=int)
    offset = (page - 1) * 20

    drug_page = request.args.get("drug_page", 1, type=int)
    drug_offset = (drug_page - 1) * 20

    cursor.execute("SELECT * FROM diseases WHERE disease_ID = %s", (disease_id,))
    disease = cursor.fetchone()

    cursor.execute("""
        SELECT g.gene_symbol, m.mutation_type, m.position, m.effect, g.gene_ID
        FROM mutation_diseases md
        JOIN mutations m ON md.mutation_ID = m.mutation_ID
        JOIN genes g ON m.gene_ID = g.gene_ID
        WHERE md.disease_ID = %s
        LIMIT 20 OFFSET %s
        """, (disease_id, offset))
    mutations = cursor.fetchall()

    cursor.execute("""
        SELECT t.treatment_name, t.treatment_type, t.chembl_ID
        FROM disease_treatments dt
        JOIN treatments t ON dt.treatment_ID = t.treatment_ID
        WHERE dt.disease_ID = %s
        ORDER BY t.treatment_name
        """, (disease_id,))
    treatments = cursor.fetchall()

    cursor.execute("""
        SELECT COUNT(DISTINCT dg.drug_name, g.gene_symbol)
        FROM mutation_diseases md
        JOIN mutations m ON md.mutation_ID = m.mutation_ID
        JOIN genes g ON m.gene_ID = g.gene_ID
        JOIN dgidb_interactions dg ON g.gene_ID = dg.gene_ID
        WHERE md.disease_ID = %s
        """, (disease_id,))
    n_drugs = cursor.fetchone()[0]
    drug_pages = (n_drugs + 19) // 20

    cursor.execute("""
        SELECT DISTINCT dg.drug_name, g.gene_symbol, dg.approved
        FROM mutation_diseases md
        JOIN mutations m ON md.mutation_ID = m.mutation_ID
        JOIN genes g ON m.gene_ID = g.gene_ID
        JOIN dgidb_interactions dg ON g.gene_ID = dg.gene_ID
        WHERE md.disease_ID = %s
        ORDER BY dg.approved DESC, dg.drug_name
        LIMIT 20 OFFSET %s
        """, (disease_id, drug_offset))
    drugs = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) FROM mutation_diseases WHERE disease_ID = %s", (disease_id,))   
    n_mutations = cursor.fetchone()[0]
    pages = (n_mutations + 19) // 20

    return render_template("disease_detail.html", disease=disease, mutations=mutations, treatments=treatments, page=page, pages=pages, n_mutations = n_mutations, drugs=drugs, drug_page = drug_page, drug_pages=drug_pages, n_drugs=n_drugs)

stats_cache = None

@app.route("/statistics")
def statistics():
    global stats_cache

    if stats_cache is None:
        cursor = mysql.connect().cursor()
        cursor.execute("""
            SELECT effect, COUNT(*)
            FROM mutations
            WHERE effect IN ('Pathogenic', 'Likely pathogenic',
                  'Uncertain significance', 'Likely benign', 'Benign',
                  'Conflicting classifications of pathogenicity')
            GROUP BY effect
            ORDER BY COUNT(*) DESC
            """)
        clinvar_stats = cursor.fetchall()

        cursor.execute("""
            SELECT g.gene_symbol, t.n
            FROM (SELECT gene_ID, COUNT(*) AS n
                  FROM mutations
                  GROUP BY gene_ID
                  ORDER BY n DESC
                  LIMIT 10) AS t
            JOIN genes g ON t.gene_ID = g.gene_ID
            ORDER BY t.n DESC
            """)
        gene_stats = cursor.fetchall()

        cursor.execute("""
            SELECT IF(approved = 1, 'Approved', 'Not approved'), COUNT(*)
            FROM dgidb_interactions
            GROUP BY approved
            """)
        dgidb_stats = cursor.fetchall()

        stats_cache = (clinvar_stats, gene_stats, dgidb_stats)

    clinvar_stats, gene_stats, dgidb_stats = stats_cache
    return render_template("statistics.html", clinvar_stats=clinvar_stats, gene_stats=gene_stats, dgidb_stats=dgidb_stats)

@app.route("/gene/<gene_symbol>")
def gene_by_symbol(gene_symbol):
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT gene_ID FROM genes WHERE gene_symbol = %s", (gene_symbol,))
    result = cursor.fetchone()
    if result is None:
        abort(404)
    return gene_detail(result[0])

@app.route("/diseases/<disease_name>")
def disease_by_name(disease_name):
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT disease_ID FROM diseases WHERE disease_name = %s", (disease_name,))
    result = cursor.fetchone()
    if result is None:
        abort(404)
    return disease_detail(result[0])

@app.route("/api/gene/<gene_symbol>")
def api_gene(gene_symbol):
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT gene_ID, gene_symbol FROM genes WHERE gene_symbol = %s", (gene_symbol,))
    gene = cursor.fetchone()
    if gene is None:
        return jsonify({"error": "Gene not found"}), 404

    cursor.execute("SELECT COUNT(*) FROM mutations WHERE gene_ID = %s", (gene[0],))
    n_mutations = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM dgidb_interactions WHERE gene_ID = %s", (gene[0],))
    n_drugs = cursor.fetchone()[0]

    cursor.execute("SELECT protein_ID, protein_name FROM protein WHERE gene_ID = %s", (gene[0],))
    proteins = []
    for p in cursor.fetchall():
        proteins.append({"uniprot_id": p[0], "name": p[1]})

    return jsonify({
        "gene_id": gene[0],
        "gene_symbol": gene[1],
        "proteins": proteins,
        "clinvar_variants": n_mutations,
        "drug_interactions": n_drugs
    })

@app.route("/help")
def help_page():
    return render_template("help.html")

@app.route("/about")
def about_page():
    return render_template("about.html")

if __name__=="__main__":
    app.run(debug=True)