import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import time

st.set_page_config(
    page_title="Spectrum Monitoring System",
    page_icon="📡",
    layout="wide"
)

st.title("📡 Spectrum Monitoring System")
st.caption("Mbeya University of Science and Technology - Spectrum monitoring dashboard")

# AUTO REFRESH
REFRESH_SECONDS = 30

if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = time.time()

if time.time() - st.session_state.last_refresh > REFRESH_SECONDS:
    st.session_state.last_refresh = time.time()
    st.rerun()

st.info(f"🔄 Auto-refresh every {REFRESH_SECONDS} seconds")

# ======================
# SETTINGS
# ======================
LAST_N_SCANS = 100

# ======================
# LOAD DATA
# ======================
@st.cache_data(ttl=30)
def load_data():
    conn = sqlite3.connect("spectrum_data.db")
    df = pd.read_sql_query("SELECT * FROM channel_status", conn)
    conn.close()

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["is_busy"] = (df["status"] == "BUSY").astype(int)

    return df

df = load_data()

if df.empty:
    st.warning("No data available.")
    st.stop()

# ======================
# FREQUENCY STATS FUNCTION
# ======================
def get_frequency_stats(data, freq):
    dff = data[data["frequency_mhz"] == freq] \
        .sort_values("timestamp", ascending=False) \
        .head(LAST_N_SCANS)

    busy = dff["is_busy"].sum()
    total = len(dff)

    occupancy = (busy / total) * 100 if total > 0 else 0

    return dff, {
        "occupancy": occupancy,
        "avg_power": dff["power_db"].mean(),
        "max_power": dff["power_db"].max(),
        "min_power": dff["power_db"].min(),
        "count": total,
        "busy": busy,
        "idle": total - busy
    }

# ======================
# SUMMARY TABLE
# ======================
freqs = sorted(df["frequency_mhz"].unique())

summary = []

for f in freqs:
    _, stats = get_frequency_stats(df, f)

    summary.append({
        "frequency_mhz": f,
        "occupancy": stats["occupancy"],
        "avg_power": stats["avg_power"]
    })

summary_df = pd.DataFrame(summary)

# ======================
# CLASSIFICATION
# ======================
def classify(x):
    if x < 20:
        return "IDLE"
    elif x <= 60:
        return "MODERATE"
    else:
        return "BUSY"

summary_df["category"] = summary_df["occupancy"].apply(classify)
summary_df["share_score"] = 100 - summary_df["occupancy"]

# ======================
# SIDEBAR MENU (UPDATED)
# ======================
menu = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Idle Channels",
        "Moderate Channels",
        "Busy Channels",
        "Frequency Pool",
        "Frequency Analytics",
        "Shareable Channels"
    ]
)

# ======================
# OVERVIEW
# ======================
if menu == "Overview":

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Frequencies", len(freqs))
    col2.metric("Idle Channels", len(summary_df[summary_df["category"] == "IDLE"]))
    col3.metric("Busy Channels", len(summary_df[summary_df["category"] == "BUSY"]))
    col4.metric("Records", len(df))

    st.subheader("📊 Spectrum Occupancy Overview")

    fig = px.bar(
        summary_df,
        x="frequency_mhz",
        y="occupancy",
        color="occupancy",
        color_continuous_scale="RdYlGn_r",
        title="Frequency vs Occupancy (Last 100 scans)"
    )
    st.plotly_chart(fig, use_container_width=True)

# ======================
# IDLE
# ======================
elif menu == "Idle Channels":
    idle = summary_df[summary_df["category"] == "IDLE"]

    st.subheader("Idle Channels")
    st.dataframe(idle.sort_values("occupancy"))
    st.bar_chart(idle.set_index("frequency_mhz")["occupancy"])

# ======================
# MODERATE
# ======================
elif menu == "Moderate Channels":
    mod = summary_df[summary_df["category"] == "MODERATE"]

    st.subheader("Moderate Channels")
    st.dataframe(mod.sort_values("occupancy"))
    st.bar_chart(mod.set_index("frequency_mhz")["occupancy"])

# ======================
# BUSY
# ======================
elif menu == "Busy Channels":
    busy = summary_df[summary_df["category"] == "BUSY"]

    st.subheader("Busy Channels")
    st.dataframe(busy.sort_values("occupancy", ascending=False))
    st.bar_chart(busy.set_index("frequency_mhz")["occupancy"])

# ======================
# FREQUENCY POOL (NEW INTELLIGENCE PAGE)
# ======================
elif menu == "Frequency Pool":

    st.subheader("Frequency Intelligence Pool (Full RF Analysis)")

    selected = st.selectbox("Select Frequency", freqs)

    freq_df, stats = get_frequency_stats(df, selected)

    # ======================
    # METRICS
    # ======================
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Scans", stats["count"])
    col2.metric("BUSY", stats["busy"])
    col3.metric("IDLE", stats["idle"])
    col4.metric("Occupancy", f"{stats['occupancy']:.2f}%")

    st.markdown("---")

    location = freq_df["location"].iloc[0] if "location" in freq_df.columns else "Unknown (Local Device)"
    st.markdown(f"📍 **Location:** {location}")

    st.markdown(f"🕒 First Seen: {freq_df['timestamp'].min()}")
    st.markdown(f"🕒 Last Seen: {freq_df['timestamp'].max()}")

    # ======================
    # POWER TIMELINE
    # ======================
    st.subheader("📊 Power Over Time")

    st.plotly_chart(
        px.line(freq_df, x="timestamp", y="power_db", title="Signal Power Timeline"),
        use_container_width=True
    )

    # ======================
    # STATE TIMELINE
    # ======================
    st.subheader("📡 State Timeline (BUSY / IDLE)")

    freq_df = freq_df.sort_values("timestamp")
    freq_df["state"] = freq_df["is_busy"]

    st.plotly_chart(
        px.line(freq_df, x="timestamp", y="state", title="Channel State (1=BUSY, 0=IDLE)"),
        use_container_width=True
    )

    # ======================
    # DAILY ACTIVITY
    # ======================
    st.subheader("📅 Daily Activity")

    freq_df["date"] = freq_df["timestamp"].dt.date
    daily = freq_df.groupby("date")["is_busy"].mean() * 100
    daily = daily.reset_index()

    st.plotly_chart(
        px.bar(daily, x="date", y="is_busy", title="Daily Occupancy %"),
        use_container_width=True
    )

    # ======================
    # HOURLY PATTERN
    # ======================
    st.subheader("⏱️ Hourly Pattern")

    freq_df["hour"] = freq_df["timestamp"].dt.hour
    hourly = freq_df.groupby("hour")["is_busy"].mean() * 100
    hourly = hourly.reset_index()

    st.plotly_chart(
        px.bar(hourly, x="hour", y="is_busy", title="Hourly Occupancy Pattern"),
        use_container_width=True
    )

    # ======================
    # TRANSITIONS
    # ======================
    st.subheader("🔁 State Transitions")

    freq_df["transition"] = freq_df["status"].shift(1) + " → " + freq_df["status"]
    transitions = freq_df["transition"].value_counts().reset_index()
    transitions.columns = ["Transition", "Count"]

    st.dataframe(transitions)

# ======================
# ANALYTICS
# ======================
elif menu == "Frequency Analytics":

    selected = st.selectbox("Select Frequency (MHz)", freqs)

    freq_df, stats = get_frequency_stats(df, selected)

    st.metric("Occupancy", f"{stats['occupancy']:.2f}%")

    st.plotly_chart(
        px.line(freq_df, x="timestamp", y="power_db", title="Power Over Time"),
        use_container_width=True
    )

# ======================
# SHAREABLE
# ======================
elif menu == "Shareable Channels":

    share = summary_df.sort_values("share_score", ascending=False)

    st.subheader("Shareable Frequencies (DSA Ranking)")
    st.dataframe(share)

    st.plotly_chart(
        px.bar(share, x="frequency_mhz", y="share_score",
               color="share_score", color_continuous_scale="Greens"),
        use_container_width=True
    )

# ======================
# FOOTER
# ======================
st.caption("📡 MUST Spectrum Intelligence System | LAST 100 SCANS MODEL")