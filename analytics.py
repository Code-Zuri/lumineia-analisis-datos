import pandas as pd
import numpy as np
import json
import plotly
import plotly.express as px


def clean_columns(df):
    df = df.copy()

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "_", regex=False)
        .str.replace("á", "a", regex=False)
        .str.replace("é", "e", regex=False)
        .str.replace("í", "i", regex=False)
        .str.replace("ó", "o", regex=False)
        .str.replace("ú", "u", regex=False)
        .str.replace("ñ", "n", regex=False)
    )

    return df


def get_duplicate_subset_columns(df):
    ignored_keywords = [
        "id",
        "created_at",
        "updated_at",
        "deleted_at",
        "fecha",
        "date",
        "timestamp"
    ]

    subset_columns = []

    for column in df.columns:
        col_lower = column.lower()

        should_ignore = any(keyword in col_lower for keyword in ignored_keywords)

        if not should_ignore:
            subset_columns.append(column)

    return subset_columns


def clean_data(df):
    df = clean_columns(df)

    subset_columns = get_duplicate_subset_columns(df)

    if subset_columns:
        df = df.drop_duplicates(subset=subset_columns)
    else:
        df = df.drop_duplicates()

    for column in df.select_dtypes(include=["object"]).columns:
        df[column] = df[column].astype(str).str.strip()
        df[column] = df[column].replace(
            ["", "nan", "NaN", "None", "null", "NULL"],
            np.nan
        )
        df[column] = df[column].fillna("No especificado")

    for column in df.select_dtypes(include=["number"]).columns:
        if df[column].isna().sum() > 0:
            df[column] = df[column].fillna(df[column].median())

    for column in df.select_dtypes(include=["datetime64[ns]"]).columns:
        df[column] = df[column].astype(str)

    return df


def quality_report(df):
    report = []

    for column in df.columns:
        report.append({
            "columna": column,
            "tipo": str(df[column].dtype),
            "nulos": int(df[column].isna().sum()),
            "unicos": int(df[column].nunique()),
            "porcentaje_nulos": round(float(df[column].isna().mean() * 100), 2)
        })

    return report


def to_json(fig):
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)


def database_tables_chart(summary):
    df = pd.DataFrame(summary)

    if df.empty:
        return None

    fig = px.bar(
        df,
        x="table",
        y="rows",
        title="Registros por tabla en lumineia_db",
        text="rows"
    )

    fig.update_layout(
        template="plotly_white",
        xaxis_title="Tabla",
        yaxis_title="Registros"
    )

    return to_json(fig)


def quality_chart(report):
    df = pd.DataFrame(report)

    fig = px.bar(
        df,
        x="columna",
        y="porcentaje_nulos",
        title="Porcentaje de valores nulos por columna",
        text="porcentaje_nulos"
    )

    fig.update_layout(
        template="plotly_white",
        xaxis_title="Columna",
        yaxis_title="% de nulos"
    )

    return to_json(fig)


def categorical_chart(df):
    categorical = df.select_dtypes(include=["object"]).columns.tolist()

    if not categorical:
        return None, None

    column = categorical[0]
    data = df[column].value_counts().head(10).reset_index()
    data.columns = [column, "cantidad"]

    fig = px.pie(
        data,
        names=column,
        values="cantidad",
        title=f"Distribución de {column}"
    )

    fig.update_layout(template="plotly_white")

    return to_json(fig), column


def numeric_chart(df):
    numeric = df.select_dtypes(include=["number"]).columns.tolist()

    if len(numeric) < 2:
        return None

    fig = px.scatter(
        df,
        x=numeric[0],
        y=numeric[1],
        title=f"Relación entre {numeric[0]} y {numeric[1]}"
    )

    fig.update_layout(template="plotly_white")

    return to_json(fig)


def date_activity_chart(df):
    possible_date_columns = [
        "created_at",
        "createdat",
        "created",
        "fecha",
        "date",
        "updated_at"
    ]

    date_column = None

    for column in df.columns:
        if column.lower() in possible_date_columns:
            date_column = column
            break

    if not date_column:
        return None, None

    temp = df.copy()
    temp[date_column] = pd.to_datetime(temp[date_column], errors="coerce")
    temp = temp.dropna(subset=[date_column])

    if temp.empty:
        return None, None

    temp["fecha"] = temp[date_column].dt.date
    activity = temp.groupby("fecha").size().reset_index(name="cantidad")

    fig = px.line(
        activity,
        x="fecha",
        y="cantidad",
        markers=True,
        title=f"Actividad por fecha usando {date_column}"
    )

    fig.update_layout(
        template="plotly_white",
        xaxis_title="Fecha",
        yaxis_title="Registros"
    )

    return to_json(fig), date_column


def lumineia_specific_metrics(table_name, df):
    table = table_name.lower()
    metrics = []

    if "user" in table:
        metrics.append({
            "title": "Usuarios registrados",
            "value": len(df)
        })

    if "conversation" in table:
        metrics.append({
            "title": "Conversaciones registradas",
            "value": len(df)
        })

    if "message" in table:
        metrics.append({
            "title": "Mensajes analizados",
            "value": len(df)
        })

        text_columns = [
            col for col in df.columns
            if col.lower() in ["content", "message", "text", "prompt", "response"]
        ]

        if text_columns:
            col = text_columns[0]
            avg_length = round(df[col].astype(str).str.len().mean(), 2)
            max_length = int(df[col].astype(str).str.len().max()) if not df.empty else 0
            percent_of_max = round((avg_length / max_length) * 100, 2) if max_length > 0 else 0

            metrics.append({
                "title": "Longitud promedio del mensaje",
                "value": avg_length,
                "trend": f"{percent_of_max}%"
            })

    if "agent" in table:
        metrics.append({
            "title": "Agentes registrados",
            "value": len(df)
        })

    return metrics