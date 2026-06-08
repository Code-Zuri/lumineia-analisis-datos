import os
import pandas as pd

from flask import Flask, render_template, request, send_file
from werkzeug.utils import secure_filename

from database import get_tables, read_table, get_database_summary
from analytics import (
    clean_data,
    quality_report,
    database_tables_chart,
    quality_chart,
    categorical_chart,
    numeric_chart,
    date_activity_chart,
    lumineia_specific_metrics
)


app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
PROCESSED_FOLDER = "processed"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"csv", "xlsx"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def load_file(path):
    if path.endswith(".csv"):
        return pd.read_csv(path)

    if path.endswith(".xlsx"):
        return pd.read_excel(path)

    raise ValueError("Formato no soportado")


def safe_get_tables():
    try:
        return get_tables()
    except Exception:
        return []


def safe_database_summary():
    try:
        return get_database_summary()
    except Exception:
        return []


def calculate_total_nulls(report):
    return sum(item["nulos"] for item in report)


def calculate_quality_score(report):
    if not report:
        return 0

    total_columns = len(report)
    optimal_columns = sum(1 for item in report if item["porcentaje_nulos"] == 0)

    return round((optimal_columns / total_columns) * 100, 2)


@app.route("/", methods=["GET", "POST"])
def index():
    tables = safe_get_tables()
    db_summary = safe_database_summary()

    context = {
        "uploaded": False,
        "error": None,
        "tables": tables,
        "db_summary": db_summary,
        "db_chart": database_tables_chart(db_summary)
    }

    if request.method == "POST":
        source = request.form.get("source", "database")
        table_name = request.form.get("table_name")

        try:
            if source == "database":
                if not table_name:
                    context["error"] = "Selecciona una tabla de la base de datos."
                    return render_template("index.html", **context)

                raw_df = read_table(table_name)
                filename = f"Tabla MySQL: {table_name}"

            else:
                file = request.files.get("file")

                if not file or file.filename == "":
                    context["error"] = "Selecciona un archivo CSV o Excel."
                    return render_template("index.html", **context)

                if not allowed_file(file.filename):
                    context["error"] = "Formato no permitido. Usa CSV o Excel."
                    return render_template("index.html", **context)

                filename = secure_filename(file.filename)
                path = os.path.join(UPLOAD_FOLDER, filename)
                file.save(path)
                raw_df = load_file(path)

            if raw_df.empty:
                context["error"] = "La fuente seleccionada no contiene registros."
                return render_template("index.html", **context)

            original_report = quality_report(raw_df)
            original_total_nulls = calculate_total_nulls(original_report)
            original_quality_score = calculate_quality_score(original_report)

            clean_df = clean_data(raw_df)
            clean_report = quality_report(clean_df)
            clean_total_nulls = calculate_total_nulls(clean_report)
            clean_quality_score = calculate_quality_score(clean_report)

            output_path = os.path.join(PROCESSED_FOLDER, "lumineia_datos_limpios.csv")
            clean_df.to_csv(output_path, index=False, encoding="utf-8")

            category_chart, category_column = categorical_chart(clean_df)
            activity_chart, date_column = date_activity_chart(clean_df)

            context.update({
                "uploaded": True,
                "filename": filename,
                "selected_source": source,
                "selected_table": table_name,

                "rows_raw": len(raw_df),
                "rows_clean": len(clean_df),
                "columns": len(clean_df.columns),
                "duplicates_removed": int(len(raw_df) - len(clean_df)),

                "numeric_columns": len(clean_df.select_dtypes(include=["number"]).columns),
                "categorical_columns": len(clean_df.select_dtypes(include=["object"]).columns),

                "original_quality_report": original_report,
                "original_quality_chart": quality_chart(original_report),
                "original_total_nulls": original_total_nulls,
                "original_quality_score": original_quality_score,

                "clean_quality_report": clean_report,
                "clean_quality_chart": quality_chart(clean_report),
                "clean_total_nulls": clean_total_nulls,
                "clean_quality_score": clean_quality_score,

                "quality_report": clean_report,
                "quality_chart": quality_chart(clean_report),

                "preview": clean_df.head(15).to_html(classes="data-table", index=False),

                "category_chart": category_chart,
                "category_column": category_column,
                "numeric_chart": numeric_chart(clean_df),
                "activity_chart": activity_chart,
                "date_column": date_column,

                "lumineia_metrics": lumineia_specific_metrics(table_name or filename, clean_df)
            })

        except Exception as error:
            context["error"] = f"Error al procesar la información: {error}"

    return render_template("index.html", **context)


@app.route("/download")
def download():
    path = os.path.join(PROCESSED_FOLDER, "lumineia_datos_limpios.csv")

    if not os.path.exists(path):
        return "No hay datos procesados para descargar.", 404

    return send_file(path, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)