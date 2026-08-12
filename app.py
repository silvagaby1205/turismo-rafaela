"""
app.py — Dashboard de Turismo ATT, Provincia de Santa Fe
----------------------------------------------------------
Correr con:  streamlit run app.py

Un mismo dashboard sirve para:
  - La presentación completa al Ministerio (seleccionar "Provincia completa")
  - La presentación de Santa Fe ciudad (seleccionar "Santa Fe")
  - La presentación de Rosario (seleccionar "Rosario")
  - Cualquier otra localidad con volumen suficiente de datos

Fuente: AirDNA — PPD/FDF V4 (Airbnb + VRBO + Booking.com).

Fórmula de ocupación: Reservation Days / Active Listing Nights (confirmado
contra el documento oficial de AirDNA "Log of Schema Changes to PPD and FDF v4").
"""

import pandas as pd
import plotly.express as px
import streamlit as st
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data" / "processed"

# ---------------------------------------------------------------- Paleta ----
NAVY = "#21295C"
DEEPBLUE = "#065A82"
TEAL = "#1C7293"
ACCENT = "#3FA7D6"
LIGHTGRAY = "#6B7A8F"

MESES_NOMBRE = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

st.set_page_config(
    page_title="Turismo ATT — Provincia de Santa Fe",
    page_icon="🏙️",
    layout="wide",
)

# ---------------------------------------------------------------- Datos -----
@st.cache_data
def load_data():
    prov_monthly = pd.read_csv(DATA_DIR / "province_monthly.csv", parse_dates=["Reporting Month"])
    city_monthly = pd.read_csv(DATA_DIR / "city_monthly.csv", parse_dates=["Reporting Month"])
    snapshot = pd.read_csv(DATA_DIR / "city_snapshot.csv")
    platform_mix = pd.read_csv(DATA_DIR / "platform_mix.csv")
    listing_type_mix = pd.read_csv(DATA_DIR / "listing_type_mix.csv")
    seasonality = pd.read_csv(DATA_DIR / "seasonality.csv")
    meta = pd.read_csv(DATA_DIR / "meta.csv")
    return prov_monthly, city_monthly, snapshot, platform_mix, listing_type_mix, seasonality, meta


try:
    prov_monthly, city_monthly, snapshot, platform_mix, listing_type_mix, seasonality, meta = load_data()
except FileNotFoundError:
    st.error(
        "No se encontraron los datos procesados. Corré primero:\n\n"
        "```\npython data_prep.py\n```\n\n"
        "con los archivos de AirDNA en data/raw/."
    )
    st.stop()

last_month = meta["last_month"].iloc[0]

# ---------------------------------------------------------------- Sidebar ---
st.sidebar.title("🏙️ Turismo ATT — Rafaela")
st.sidebar.caption(f"Datos AirDNA PPD/FDF V4 · Último mes: {last_month}")
st.sidebar.caption("Observatorio Turístico de la Provincia de Santa Fe")
st.sidebar.caption("Vista exclusiva de Rafaela — no incluye el resto de la provincia.")

selection = "Rafaela"  # versión de acceso restringido: fija, sin selector ni opción de ver otras localidades

st.sidebar.divider()
st.sidebar.markdown(
    "**Metodología rápida**\n\n"
    "- Se excluyen hoteles/hostels cargados como anuncios individuales y datos atípicos "
    "(bandera `Exclude` de AirDNA).\n"
    "- *Ocupación* = días reservados ÷ Active Listing Nights (fórmula oficial de AirDNA, "
    "confirmada contra su documento de esquema).\n"
    "- *ADR* = ingresos ÷ días reservados (precio real cobrado, no lista).\n"
    "- *Plazas* = suma de capacidad máxima (Max Guests) declarada por cada anfitrión.\n"
    "- Granularidad mensual (no se contrató el Daily File)."
)

is_province = selection == "Provincia (todas las localidades)"

# ---------------------------------------------------------------- Header ----
st.title("Turismo en Alojamientos Turísticos Temporales (ATT)" if is_province else f"Turismo ATT — {selection}")
st.caption("Fuente: AirDNA PPD/FDF V4 (Airbnb + VRBO + Booking.com) · Provincia de Santa Fe")

# ---------------------------------------------------------------- KPIs -------
row = snapshot[snapshot["city"] == selection].iloc[0].to_dict()


def fmt(value, template):
    """Evita romper el KPI cuando una localidad tiene 0 unidades activas (división por cero -> NaN)."""
    if pd.isna(value):
        return "N/D"
    return template.format(value)


sin_activas = row["active_listings"] == 0
if sin_activas:
    st.info(
        f"**{selection}** no tiene unidades activas en {last_month}. Existe en el universo de AirDNA "
        "(hubo o hay anuncios registrados), pero ninguno estaba publicado/disponible ese mes puntual."
    )
elif row["active_listings"] < 5:
    st.caption(
        f"⚠️ {selection} tiene solo {row['active_listings']:.0f} unidad(es) activa(s) — con tan pocos "
        "datos, los porcentajes pueden no ser representativos del comportamiento típico de la zona."
    )

r1c1, r1c2, r1c3 = st.columns(3)
r1c1.metric("Unidades totales", fmt(row['total_universe'], "{:,.0f}"),
            help="Universo completo registrado por AirDNA, incluidas unidades inactivas.")
r1c2.metric("Unidades activas", fmt(row['active_listings'], "{:,.0f}"),
            help="Unidades con disponibilidad real para reservar en el último mes.")
r1c3.metric("Ocupación", fmt(row['occupancy']*100 if not pd.isna(row['occupancy']) else float('nan'), "{:,.1f}%"),
            help="Ponderada: días reservados ÷ Active Listing Nights, sobre unidades activas.")

r2c1, r2c2, r2c3 = st.columns(3)
r2c1.metric("ADR (precio/noche)", fmt(row['adr'], "${:,.0f}"),
            help="Precio real promedio cobrado por noche reservada (no precio de lista).")
r2c2.metric("Plazas", fmt(row['capacity_active'], "{:,.0f}"),
            help="Suma de la capacidad máxima (Max Guests) de las unidades activas.")
r2c3.metric("Estadía promedio", fmt(row['avg_stay_nights'], "{:,.1f} noches"),
            help="Días reservados ÷ cantidad de reservas.")

st.divider()

# ---------------------------------------------------------------- Tabs ------
tab_oferta, tab_evol, tab_estacional, tab_plataformas, tab_tipo = st.tabs(
    ["📊 Oferta y precios", "📈 Evolución temporal", "🗓️ Estacionalidad", "🌐 Plataformas", "🏠 Tipo de alojamiento"]
)

# ---- TAB 1: Oferta y precios ----
with tab_oferta:
    if is_province:
        cities_only = snapshot[(snapshot["city"] != "Provincia (todas las localidades)") & (snapshot["active_listings"] >= 1)]
        top_n = st.slider("Mostrar top N localidades por unidades activas", 5, len(cities_only), 12)
        top_cities = cities_only.sort_values("active_listings", ascending=False).head(top_n)

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(
                top_cities, x="city", y=["total_universe", "active_listings"],
                barmode="group", title="Universo total vs. unidades activas",
                labels={"value": "Unidades", "city": "", "variable": ""},
                color_discrete_sequence=[DEEPBLUE, ACCENT],
            )
            fig.update_layout(plot_bgcolor="white", legend=dict(orientation="h", y=-0.3))
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig = px.bar(
                top_cities.sort_values("occupancy"), x="occupancy", y="city", orientation="h",
                title="Ocupación ponderada por localidad",
                labels={"occupancy": "Ocupación", "city": ""},
                color_discrete_sequence=[TEAL],
            )
            fig.update_layout(plot_bgcolor="white", xaxis_tickformat=".0%")
            st.plotly_chart(fig, use_container_width=True)

        fig = px.bar(
            top_cities.sort_values("adr"), x="adr", y="city", orientation="h",
            title="Precio promedio por noche (ADR) por localidad",
            labels={"adr": "ADR (ARS)", "city": ""},
            color_discrete_sequence=[NAVY],
        )
        fig.update_layout(plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            top_cities[["city", "total_universe", "active_listings", "occupancy", "adr", "capacity_active"]]
            .rename(columns={
                "city": "Localidad", "total_universe": "Universo total",
                "active_listings": "Activas", "occupancy": "Ocupación",
                "adr": "ADR", "capacity_active": "Plazas activas",
            })
            .style.format({"Ocupación": "{:.1%}", "ADR": "${:,.0f}"}),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info(
            f"Estás viendo solo **{selection}**. Para comparar contra otras localidades, "
            "elegí 'Provincia (todas las localidades)' en el panel de la izquierda."
        )
        r = snapshot[snapshot["city"] == selection].iloc[0]
        st.write(
            f"- **{r['total_universe']:,.0f}** unidades en el universo total (incluye inactivas)\n"
            f"- **{r['active_listings']:,.0f}** unidades activas en {last_month}\n"
            f"- **{fmt(r['capacity_active'], '{:,.0f}')}** plazas (capacidad activa)\n"
            f"- Ocupación ponderada: **{fmt(r['occupancy']*100 if not pd.isna(r['occupancy']) else float('nan'), '{:.1f}%')}**\n"
            f"- ADR: **{fmt(r['adr'], '${:,.0f}')}** por noche"
        )

# ---- TAB 2: Evolución temporal ----
with tab_evol:
    if is_province:
        ts = prov_monthly.copy()
    else:
        ts = city_monthly[city_monthly["city"] == selection].copy()
        if ts.empty:
            st.warning(f"No hay serie mensual propia para {selection} (volumen insuficiente). Mostrando provincia.")
            ts = prov_monthly.copy()

    months_back = st.slider("Meses a mostrar", 6, len(ts), min(24, len(ts)))
    ts = ts.sort_values("Reporting Month").tail(months_back)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        fig = px.line(ts, x="Reporting Month", y="active_listings", markers=True,
                       title="Unidades activas", labels={"Reporting Month": "", "active_listings": ""})
        fig.update_traces(line_color=DEEPBLUE, hovertemplate="%{x|%b %Y}<br>Unidades activas: %{y:,.0f}<extra></extra>")
        fig.update_layout(plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig = px.line(ts, x="Reporting Month", y="occupancy", markers=True,
                       title="Ocupación", labels={"Reporting Month": "", "occupancy": ""})
        fig.update_traces(line_color=TEAL, hovertemplate="%{x|%b %Y}<br>Ocupación: %{y:.1%}<extra></extra>")
        fig.update_layout(plot_bgcolor="white", yaxis_tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)
    with col3:
        fig = px.line(ts, x="Reporting Month", y="adr", markers=True,
                       title="ADR (ARS)", labels={"Reporting Month": "", "adr": ""})
        fig.update_traces(line_color=NAVY, hovertemplate="%{x|%b %Y}<br>ADR: $%{y:,.0f}<extra></extra>")
        fig.update_layout(plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)
    with col4:
        fig = px.line(ts, x="Reporting Month", y="avg_stay_nights", markers=True,
                       title="Estadía promedio (noches)", labels={"Reporting Month": "", "avg_stay_nights": ""})
        fig.update_traces(line_color=ACCENT, hovertemplate="%{x|%b %Y}<br>Estadía: %{y:.1f} noches<extra></extra>")
        fig.update_layout(plot_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Nota: son pesos corrientes (ARS) — la evolución del ADR refleja en parte inflación, "
        "no solo mayor valor real. Granularidad mensual, no diaria."
    )

# ---- TAB 3: Estacionalidad ----
with tab_estacional:
    seas = seasonality[seasonality["city"] == selection].copy()
    if seas.empty:
        st.warning(f"No hay suficiente historia para {selection}. Mostrando provincia.")
        seas = seasonality[seasonality["city"] == "Provincia (todas las localidades)"].copy()

    seas = seas[(seas["active_listing_nights"] > 0) & (seas["number_of_reservations"] > 0)]  # evita meses sin datos (división por cero)

    if seas.empty:
        st.info(
            f"No hay suficientes datos históricos de ocupación para **{selection}** para calcular "
            "un patrón estacional confiable. Probá con la vista de Provincia o elegí otra localidad."
        )
    else:
        n_years = seas["year"].nunique()

        st.markdown(f"**Patrón estacional — {selection if not is_province else 'Provincia'}**  ·  {n_years} años de historia (2016–2026)")

        col1, col2 = st.columns([1, 1.3])

        with col1:
            por_mes = seas.groupby("month").apply(
                lambda d: d["reservation_days"].sum() / d["active_listing_nights"].sum(), include_groups=False
            ).reset_index(name="occupancy")
            por_mes["mes_nombre"] = por_mes["month"].apply(lambda m: MESES_NOMBRE[m - 1])
            fig = px.bar(
                por_mes, x="mes_nombre", y="occupancy",
                title="Ocupación promedio por mes calendario (todos los años)",
                labels={"mes_nombre": "", "occupancy": "Ocupación"},
                color_discrete_sequence=[ACCENT],
            )
            fig.update_layout(plot_bgcolor="white", yaxis_tickformat=".0%")
            st.plotly_chart(fig, use_container_width=True)
            mes_pico = por_mes.loc[por_mes["occupancy"].idxmax(), "mes_nombre"]
            mes_valle = por_mes.loc[por_mes["occupancy"].idxmin(), "mes_nombre"]
            st.caption(f"Mes de mayor ocupación: **{mes_pico}**. Mes de menor ocupación: **{mes_valle}**.")

            estadia_por_mes = seas.groupby("month").apply(
                lambda d: d["reservation_days"].sum() / d["number_of_reservations"].sum(), include_groups=False
            ).reset_index(name="avg_stay_nights")
            estadia_por_mes["mes_nombre"] = estadia_por_mes["month"].apply(lambda m: MESES_NOMBRE[m - 1])
            fig2 = px.bar(
                estadia_por_mes, x="mes_nombre", y="avg_stay_nights",
                title="Estadía promedio por mes calendario (noches)",
                labels={"mes_nombre": "", "avg_stay_nights": "Noches"},
                color_discrete_sequence=[NAVY],
            )
            fig2.update_layout(plot_bgcolor="white")
            st.plotly_chart(fig2, use_container_width=True)

        with col2:
            pivot = seas.pivot_table(index="year", columns="month", values="occupancy", aggfunc="mean")
            pivot = pivot.reindex(columns=range(1, 13))
            pivot.columns = MESES_NOMBRE
            fig = px.imshow(
                pivot,
                title="Mapa de calor: ocupación por año y mes",
                labels=dict(x="", y="Año", color="Ocupación"),
                color_continuous_scale=["#F4F7F9", TEAL, NAVY],
                aspect="auto",
            )
            fig.update_traces(hovertemplate="%{y} - %{x}: %{z:.1%}<extra></extra>")
            fig.update_layout(coloraxis_colorbar_tickformat=".0%")
            st.plotly_chart(fig, use_container_width=True)

        st.caption(
            "Ambos gráficos usan la misma fórmula ponderada del resto del dashboard "
            "(días reservados ÷ Active Listing Nights). Los años con pocos meses de datos "
            "(ej. 2016 según cobertura de AirDNA en la zona) pueden verse más ruidosos."
        )
        st.warning(
            "⚠️ **Nota sobre 2020**: la ocupación alta de mediados de 2020 (jul-sep) no refleja "
            "un repunte turístico — coincide con la cuarentena estricta por COVID-19. La duración "
            "promedio de estadía subió de ~3,5 noches (típico) a 6-8 noches en ese período, lo que "
            "sugiere que muchos anfitriones pasaron a alquileres de cuarentena/estadía larga en vez "
            "de turismo tradicional, con menos unidades activas en total. Interpretar 2020 con cautela."
        )

# ---- TAB 4: Plataformas ----
with tab_plataformas:
    pm = platform_mix[platform_mix["city"] == selection] if not is_province else \
         platform_mix[platform_mix["city"] == "Provincia (todas las localidades)"]
    fig = px.pie(
        pm, names="platform_group", values="count",
        title=f"Presencia por plataforma — {selection if not is_province else 'Provincia'}",
        color_discrete_sequence=[DEEPBLUE, TEAL, ACCENT, "#AFC1DE", "#D9E2EC"],
        hole=0.35,
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        "'2+ plataformas' son unidades publicadas en más de un canal a la vez (ya deduplicadas por AirDNA, "
        "no se cuentan dos veces en ninguna otra métrica del dashboard)."
    )

# ---- TAB 5: Tipo de alojamiento ----
with tab_tipo:
    lt = listing_type_mix[listing_type_mix["city"] == selection] if not is_province else \
         listing_type_mix[listing_type_mix["city"] == "Provincia (todas las localidades)"]
    fig = px.bar(
        lt.sort_values("count"), x="count", y="listing_type", orientation="h",
        title=f"Tipo de alojamiento — {selection if not is_province else 'Provincia'}",
        labels={"count": "Unidades", "listing_type": ""},
        color_discrete_sequence=[ACCENT],
    )
    fig.update_layout(plot_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

st.divider()
st.caption(
    "Dashboard interno — Fuente: AirDNA PPD/FDF V4, adquirido por el Observatorio Turístico "
    "de la Provincia de Santa Fe. Se excluyen 'unbelievable properties' (hoteles/hostels con "
    "anuncios fragmentados y datos atípicos). Actualizar corriendo `python data_prep.py` con "
    "los archivos nuevos en data/raw/."
)
