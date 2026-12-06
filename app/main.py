import os
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv(override=True)

st.set_page_config(
    page_title="SECOP Antioquia Intelligence",
    page_icon="📊",
    layout="wide",
)


@st.cache_resource
def get_engine():
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5433")
    db = os.getenv("POSTGRES_DB")
    db_url = f"postgresql+pg8000://{user}:{password}@{host}:{port}/{db}"
    return create_engine(db_url, pool_pre_ping=True)


@st.cache_data(ttl=600)
def load_table(query: str) -> pd.DataFrame:
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(text(query), conn)


# --- ENCABEZADO ---
st.title("📊 SECOP Antioquia Intelligence — Radar B2B de Licitaciones")
st.markdown(
    "Plataforma de inteligencia comercial para identificar **oportunidades abiertas**, "
    "**descuentos ganadores históricos** y **competidores clave** en contratación pública de Antioquia."
)

# --- MÉTRICAS GLOBALES (KPIs) ---
df_oportunidades = load_table("SELECT * FROM analytics.oportunidades_abiertas")
df_entidades = load_table("SELECT * FROM analytics.inteligencia_entidades")
df_competidores = load_table("SELECT * FROM analytics.top_competidores")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Oportunidades Abiertas", f"{len(df_oportunidades):,}")
col2.metric(
    "Bolsa Disponible (COP)",
    f"${df_oportunidades['precio_base'].sum() / 1e9:,.1f} Mil M"
    if not df_oportunidades.empty
    else "$0",
)
col3.metric(
    "Descuento Promedio Antioquia",
    f"{df_entidades['descuento_promedio_pct'].mean():.1f} %"
    if not df_entidades.empty
    else "N/A",
)
col4.metric("Entidades Analizadas", f"{df_entidades['entidad'].nunique():,}")

st.divider()

# --- PESTAÑAS DEL PRODUCTO ---
tab1, tab2, tab3 = st.tabs([
    "🎯 1. Radar de Oportunidades",
    "💰 2. Predictor de Descuentos por Entidad",
    "🏆 3. Inteligencia de Competidores",
])

# === TAB 1: RADAR DE OPORTUNIDADES ===
with tab1:
    st.subheader("Procesos Competitivos Abiertos en Antioquia")
    c_filt1, c_filt2, c_filt3 = st.columns([2, 1, 1])

    keyword = c_filt1.text_input(
        "Buscar por palabra clave en el objeto del contrato:",
        placeholder="Ej. mantenimiento, computadores, papelería, transporte, obra...",
    )
    ciudades = ["Todas"] + sorted(df_oportunidades["ciudad"].dropna().unique().tolist())
    ciudad_sel = c_filt2.selectbox("Municipio:", ciudades)
    min_presupuesto = c_filt3.number_input(
        "Presupuesto mínimo (Millones COP):", min_value=0, value=0, step=10
    )

    df_filt = df_oportunidades.copy()
    if keyword:
        df_filt = df_filt[
            df_filt["objeto_contrato"].str.contains(keyword, case=False, na=False)
        ]
    if ciudad_sel != "Todas":
        df_filt = df_filt[df_filt["ciudad"] == ciudad_sel]
    if min_presupuesto > 0:
        df_filt = df_filt[df_filt["precio_base"] >= min_presupuesto * 1_000_000]

    st.caption(f"Mostrando **{len(df_filt)}** procesos activos que coinciden con tu búsqueda.")
    st.dataframe(
        df_filt[[
            "fecha_publicacion", "fecha_cierre", "entidad", "ciudad",
            "modalidad", "precio_base", "objeto_contrato", "url_secop"
        ]],
        use_container_width=True,
        column_config={
            "precio_base": st.column_config.NumberColumn("Presupuesto Base", format="$%,.0f"),
            "url_secop": st.column_config.LinkColumn("Enlace SECOP II"),
        },
        hide_index=True,
    )

# === TAB 2: INTELIGENCIA DE DESCUENTOS ===
with tab2:
    st.subheader("¿Cuánto debes bajarte del presupuesto oficial para ganar?")
    if df_entidades.empty:
        st.info("Aún no hay suficientes procesos adjudicados en la muestra para calcular descuentos.")
    else:
        entidades_list = ["Todas las entidades"] + sorted(
            df_entidades["entidad"].unique().tolist()
        )
        entidad_sel = st.selectbox("Selecciona una Entidad Compradora:", entidades_list)

        df_ent_view = (
            df_entidades
            if entidad_sel == "Todas las entidades"
            else df_entidades[df_entidades["entidad"] == entidad_sel]
        )

        top_desc = df_ent_view.sort_values(
            "total_procesos_adjudicados", ascending=False
        ).head(15)

        fig = px.bar(
            top_desc,
            x="descuento_promedio_pct",
            y="entidad",
            orientation="h",
            color="promedio_oferentes",
            labels={
                "descuento_promedio_pct": "Descuento Promedio Ganador (%)",
                "entidad": "Entidad",
                "promedio_oferentes": "Promedio Oferentes",
            },
            title="Top Entidades por Volumen de Adjudicación y % de Descuento Ganador",
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            df_ent_view.sort_values("total_procesos_adjudicados", ascending=False),
            use_container_width=True,
            hide_index=True,
        )

# === TAB 3: COMPETIDORES ===
with tab3:
    st.subheader("Top Contratistas Ganadores por Entidad")
    entidades_comp = ["Todas"] + sorted(df_competidores["entidad"].unique().tolist())
    ent_comp_sel = st.selectbox(
        "Filtra por Entidad para ver quién se gana los contratos allí:",
        entidades_comp,
        key="comp_entidad",
    )

    df_comp_view = (
        df_competidores
        if ent_comp_sel == "Todas"
        else df_competidores[df_competidores["entidad"] == ent_comp_sel]
    )

    st.dataframe(
        df_comp_view.sort_values("monto_total_ganado", ascending=False).head(50),
        use_container_width=True,
        column_config={
            "monto_total_ganado": st.column_config.NumberColumn("Monto Total Ganado", format="$%,.0f"),
            "ticket_promedio": st.column_config.NumberColumn("Ticket Promedio", format="$%,.0f"),
        },
        hide_index=True,
    )
