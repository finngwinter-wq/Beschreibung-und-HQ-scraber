"""
Webseite zum Anreichern von Firmenlisten.

Ablauf:
  1. Nutzer laedt eine Excel mit den Spalten "Name" und "Webseite" hoch.
  2. Die App ermittelt pro Firma HQ-Land, Kurzbeschreibung und Mitarbeiterzahl
     (kostenloses Web-Scraping, siehe enrichment.py).
  3. Der Nutzer laedt das Ergebnis als Excel herunter.

Start lokal:
    pip install -r requirements.txt
    python app.py
    -> Browser: http://127.0.0.1:5000
"""

import io
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
)

from enrichment import enrich_company

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # max. 10 MB Upload

# In-Memory-Speicher fuer laufende/fertige Jobs.
JOBS = {}
JOBS_LOCK = threading.Lock()

# Spaltennamen flexibel erkennen (deutsch/englisch, Gross-/Kleinschreibung).
NAME_ALIASES = {"name", "unternehmen", "firma", "company", "company name", "firmenname"}
SITE_ALIASES = {"webseite", "website", "url", "homepage", "web", "internet", "domain"}


def _find_column(columns, aliases):
    for col in columns:
        if str(col).strip().lower() in aliases:
            return col
    return None


def _process_job(job_id, companies):
    """Reichert alle Firmen parallel an und aktualisiert den Job-Fortschritt."""
    results = [None] * len(companies)

    def work(idx, name, website):
        data = enrich_company(name, website)
        return idx, name, website, data

    # Moderate Parallelitaet – hoeflich gegenueber Suchmaschine/Webseiten.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(work, i, c["name"], c["website"])
            for i, c in enumerate(companies)
        ]
        done = 0
        for fut in as_completed(futures):
            idx, name, website, data = fut.result()
            results[idx] = {
                "Name": name,
                "Webseite": website,
                "HQ-Land": data["HQ-Land"],
                "Beschreibung": data["Beschreibung"],
                "Mitarbeiteranzahl": data["Mitarbeiteranzahl"],
                "Hinweis": data["Hinweis"],
            }
            done += 1
            with JOBS_LOCK:
                JOBS[job_id]["done"] = done

    # Ergebnis-Excel in den Speicher schreiben.
    df = pd.DataFrame(
        results,
        columns=["Name", "Webseite", "HQ-Land", "Beschreibung",
                 "Mitarbeiteranzahl", "Hinweis"],
    )
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Ergebnis")
        ws = writer.sheets["Ergebnis"]
        widths = {"A": 28, "B": 32, "C": 18, "D": 60, "E": 18, "F": 32}
        for col, width in widths.items():
            ws.column_dimensions[col].width = width
    buffer.seek(0)

    with JOBS_LOCK:
        JOBS[job_id]["status"] = "done"
        JOBS[job_id]["file"] = buffer.getvalue()
        JOBS[job_id]["rows"] = results


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "Keine Datei ausgewählt."}), 400
    if not file.filename.lower().endswith((".xlsx", ".xls")):
        return jsonify({"error": "Bitte eine Excel-Datei (.xlsx/.xls) hochladen."}), 400

    try:
        df = pd.read_excel(file)
    except Exception:
        return jsonify({"error": "Excel konnte nicht gelesen werden."}), 400

    name_col = _find_column(df.columns, NAME_ALIASES)
    site_col = _find_column(df.columns, SITE_ALIASES)
    if name_col is None and site_col is None:
        return jsonify({
            "error": "Es wurde keine Spalte 'Name' oder 'Webseite' gefunden. "
                     "Bitte benennen Sie die Spalten entsprechend."
        }), 400

    companies = []
    for _, row in df.iterrows():
        name = str(row[name_col]).strip() if name_col is not None and pd.notna(row[name_col]) else ""
        website = str(row[site_col]).strip() if site_col is not None and pd.notna(row[site_col]) else ""
        if name or website:
            companies.append({"name": name, "website": website})

    if not companies:
        return jsonify({"error": "Die Datei enthält keine Firmen."}), 400

    job_id = uuid.uuid4().hex
    with JOBS_LOCK:
        JOBS[job_id] = {"status": "running", "done": 0, "total": len(companies), "file": None}

    threading.Thread(target=_process_job, args=(job_id, companies), daemon=True).start()
    return jsonify({"job_id": job_id, "total": len(companies)})


@app.route("/progress/<job_id>")
def progress(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Unbekannter Job."}), 404
        return jsonify({
            "status": job["status"],
            "done": job["done"],
            "total": job["total"],
        })


@app.route("/download/<job_id>")
def download(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or job["status"] != "done" or not job["file"]:
            return "Ergebnis noch nicht bereit.", 404
        data = job["file"]
    return send_file(
        io.BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="firmen_angereichert.xlsx",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
