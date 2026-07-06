from flask import Flask, render_template, request
import pandas as pd
import sqlite3
import os

app = Flask(__name__)

DATABASE = "portal.db"
UPLOAD_FOLDER = "uploads"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def table_exists():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type='table'
        AND name='uploaded_data'
    """)

    exists = cursor.fetchone() is not None

    conn.close()

    return exists


@app.route("/")
def home():

    return render_template(
        "index.html",
        message="",
        data=[],
        columns=[]
    )


@app.route("/upload", methods=["POST"])
def upload():

    file = request.files.get("excel_file")

    if not file or file.filename == "":

        return render_template(
            "index.html",
            message="Please choose an Excel file.",
            data=[],
            columns=[]
        )

    filepath = os.path.join(
        app.config["UPLOAD_FOLDER"],
        file.filename
    )

    file.save(filepath)

    try:

        df = pd.read_excel(filepath)

    except Exception as e:

        return render_template(
            "index.html",
            message=f"Unable to read Excel file : {e}",
            data=[],
            columns=[]
        )

    df = df.fillna("")

    conn = get_connection()

    cursor = conn.cursor()

    cursor.execute("DROP TABLE IF EXISTS uploaded_data")

    columns = list(df.columns)

    create_columns = []

    for col in columns:

        create_columns.append(f'"{col}" TEXT')

    create_query = f"""
        CREATE TABLE uploaded_data
        (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            {",".join(create_columns)}
        )
    """

    cursor.execute(create_query)

    placeholders = ",".join(["?"] * len(columns))

    insert_query = f"""
        INSERT INTO uploaded_data
        ({",".join([f'"{c}"' for c in columns])})
        VALUES
        ({placeholders})
    """

    for _, row in df.iterrows():

        cursor.execute(
            insert_query,
            tuple(str(value) for value in row)
        )

    conn.commit()

    conn.close()

    return render_template(
        "index.html",
        message=f"{len(df)} records uploaded successfully.",
        data=[],
        columns=[]
    )
@app.route("/search", methods=["POST"])
def search():

    keyword = request.form.get("keyword", "").strip()

    if keyword == "":
        return render_template(
            "index.html",
            message="Please enter a search value.",
            data=[],
            columns=[]
        )

    if not table_exists():

        return render_template(
            "index.html",
            message="Please upload an Excel file first.",
            data=[],
            columns=[]
        )

    conn = get_connection()
    cursor = conn.cursor()

    # Get column names
    cursor.execute("PRAGMA table_info(uploaded_data)")
    table_info = cursor.fetchall()

    columns = []

    for col in table_info:

        columns.append(col["name"])

    # Remove ID column
    search_columns = columns[1:]

    # Build dynamic WHERE clause
    where_clause = " OR ".join(
        [f'"{col}" LIKE ?' for col in search_columns]
    )

    values = [f"%{keyword}%"] * len(search_columns)

    query = f"""
        SELECT *
        FROM uploaded_data
        WHERE {where_clause}
    """

    cursor.execute(query, values)

    data = cursor.fetchall()

    conn.close()

    if len(data) == 0:

        return render_template(
            "index.html",
            message="No matching records found.",
            data=[],
            columns=[]
        )

    return render_template(
        "index.html",
        message=f"{len(data)} record(s) found.",
        data=data,
        columns=columns
    )


if __name__ == "__main__":
    app.run(debug=True)