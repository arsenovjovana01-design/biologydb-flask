from flask import Flask, render_template, request, abort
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

    cursor.execute("SELECT COUNT(*) FROM diseases ")
    n_diseases = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM mutations")
    n_mutations = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM clinvar_variants")
    n_clinvar = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM dgidb_interactions")
    n_dgidb = cursor.fetchone()[0]

    return render_template("home.html", anzahl=anzahl, n_diseases=n_diseases, n_mutations=n_mutations, n_clinvar=n_clinvar, n_dgidb=n_dgidb)

@app.route("/genes")
def genes():
    q = request.args.get("q", "")
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT * FROM genes WHERE gene_name LIKE %s", ("%" + q + "%",))
    rows = cursor.fetchall()
    return render_template("genes.html", q=q, rows=rows)

@app.route("/gene/<int:gene_id>")
def gene_detail(gene_id):
    cursor = mysql.connect().cursor()

    cursor.execute("SELECT * FROM genes WHERE gene_ID = %s", (gene_id,))
    gene = cursor.fetchone()

    cursor.execute("SELECT protein_name, `function` FROM protein WHERE gene_ID = %s", (gene_id,))
    proteins = cursor.fetchall()

    cursor.execute("""
        SELECT s.species_name, s.scientific_name
        FROM species_genes sg
        JOIN species s ON sg.species_ID = s.species_ID
        WHERE sg.gene_ID = %s
    """, (gene_id,))
    species = cursor.fetchall()

    cursor.execute("""
        SELECT DISTINCT d.disease_ID, d.disease_name
        FROM mutations m
        JOIN mutation_diseases md ON m.mutation_ID = md.mutation_ID
        JOIN diseases d ON md.disease_ID = d.disease_ID
        WHERE m.gene_ID = %s
    """, (gene_id,))
    diseases = cursor.fetchall()

    cursor.execute("SELECT Variant_Name, Clinical_Significance, Variation_ID FROM clinvar_variants WHERE Gene_ID = %s LIMIT 20", (gene_id,))
    clinvar = cursor.fetchall()

    cursor.execute("""
        SELECT Drug_Name, Interaction_Type, Interaction_Score, Approved, Drug_Concept_ID
        FROM dgidb_interactions WHERE Gene_ID = %s
        ORDER BY Interaction_Score DESC
    """, (gene_id,))
    drugs = cursor.fetchall()

    cursor.execute("""
        SELECT Clinical_Significance, COUNT(*)
        FROM clinvar_variants
        WHERE Gene_ID = %s
          AND Clinical_Significance IN ('Pathogenic', 'Likely pathogenic',
              'Uncertain significance', 'Likely benign', 'Benign',
              'Conflicting classifications of pathogenicity')
        GROUP BY Clinical_Significance
        ORDER BY COUNT(*) DESC
    """, (gene_id,))
    gene_clinvar_stats = cursor.fetchall()

    return render_template("gene_detail.html", gene=gene, proteins=proteins,
                           species=species, diseases=diseases, clinvar=clinvar, drugs=drugs, gene_clinvar_stats = gene_clinvar_stats)

@app.route("/diseases")
def diseases():
    q = request.args.get("q", "")
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT * FROM diseases WHERE disease_name LIKE %s", ("%" + q + "%",))
    rows = cursor.fetchall()
    return render_template("diseases.html", q=q, rows=rows)   

@app.route("/disease/<int:disease_id>")  
def disease_detail(disease_id):
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT * FROM diseases WHERE disease_ID = %s", (disease_id,))
    disease = cursor.fetchone()
    cursor.execute("""
        SELECT g.gene_name, m.mutation_type, m.position, m.effect, g.gene_ID
        FROM mutation_diseases md
        JOIN mutations m ON md.mutation_ID = m.mutation_ID
        JOIN genes g ON m.gene_ID = g.gene_ID
        WHERE md.disease_ID = %s
        """, (disease_id,))
    mutations = cursor.fetchall()

    cursor.execute("""
        SELECT t.treatment_name, t.treatment_type
        FROM disease_treatments dt
        JOIN treatments t ON dt.treatment_ID = t.treatment_ID
        WHERE dt.disease_ID = %s 
        """, (disease_id,))
    treatments = cursor.fetchall()
    return render_template("disease_detail.html", disease=disease, mutations=mutations, treatments=treatments)

@app.route("/statistics")
def statistics():
    cursor = mysql.connect().cursor()
    cursor.execute("""
        SELECT Clinical_Significance, COUNT(*)
        FROM clinvar_variants
        WHERE Clinical_Significance IN ('Pathogenic', 'Likely pathogenic',
              'Uncertain significance', 'Likely benign', 'Benign',
              'Conflicting classifications of pathogenicity')
        GROUP BY Clinical_Significance
        ORDER BY COUNT(*) DESC
        """)
    clinvar_stats = cursor.fetchall()

    cursor.execute("""
        SELECT g.gene_name, COUNT(*)
        FROM clinvar_variants c
        JOIN genes g ON c.Gene_ID = g.gene_ID
        GROUP BY g.gene_name
        ORDER BY COUNT(*) DESC
        """)
    gene_stats = cursor.fetchall()

    cursor.execute("""
        SELECT IF(Approved = 1, 'Approved', 'Not approved'), COUNT(*)
        FROM dgidb_interactions
        GROUP BY Approved;""")
    dgidb_stats = cursor.fetchall()
    return render_template("statistics.html", clinvar_stats=clinvar_stats, gene_stats=gene_stats, dgidb_stats=dgidb_stats)

@app.route("/gene/<gene_name>")
def gene_by_name(gene_name):
    cursor = mysql.connect().cursor()
    cursor.execute("SELECT gene_ID FROM genes WHERE gene_name = %s", (gene_name,))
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

@app.route("/help")
def help_page():
    return render_template("help.html")

@app.route("/about")
def about_page():
    return render_template("about.html")

if __name__=="__main__":
    app.run(debug=True)