
import streamlit as st
import pandas as pd
import mysql.connector
from streamlit_autorefresh import st_autorefresh

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Motor Monitoring Dashboard",
    page_icon="⚙️",
    layout="wide"
)

st.title("⚙️ SMART MOTOR CONDITION MONITORING")
st.caption("ESP32 | Decision Tree | MariaDB | Predictive Maintenance")

# Refresh dashboard every 3 seconds
st_autorefresh(
    interval=3000,
    key="motor_dashboard_refresh"
)

# ==========================================
# 2. DATABASE CONFIGURATION
# ==========================================

DB_CONFIG = {
    "host": "localhost",
    "user": "motor_app",
    "password": "",
    "database": "motor_monitoring"
}

# Project-specific vibration scaling factor
VIBRATION_FACTOR = 40.3

# ==========================================
# 3. DATABASE CONNECTION
# ==========================================

def get_motor_data(limit):

    connection = None

    try:
        connection = mysql.connector.connect(**DB_CONFIG)

        cursor = connection.cursor(dictionary=True)

        query = f"""
            SELECT
                id,
                temperature,
                humidity,
                vibration,
                predicted_condition,
                model_name,
                reading_time
            FROM motor_readings
            ORDER BY id DESC
            LIMIT {int(limit)}
        """

        cursor.execute(query)

        records = cursor.fetchall()

        cursor.close()

        df = pd.DataFrame(records)

        return df

    finally:
        if connection and connection.is_connected():
            connection.close()


# ==========================================
# 4. SIDEBAR SETTINGS
# ==========================================

st.sidebar.header("Dashboard Settings")

history_limit = st.sidebar.selectbox(
    "Historical records to display",
    [100, 500, 1000, 5000],
    index=1
)

st.sidebar.info(
    "Automatic refresh: Every 3 seconds"
)

st.sidebar.caption(
    "Data source: MariaDB / motor_readings"
)

# ==========================================
# 5. LOAD DATABASE DATA
# ==========================================

try:

    df = get_motor_data(history_limit)

    if df.empty:
        st.warning("No motor readings found in the database.")
        st.stop()

    df["reading_time"] = pd.to_datetime(
        df["reading_time"]
    )

    # Convert raw pulses into the project's
    # scaled vibration score
    df["vibration_score"] = (
        df["vibration"] / VIBRATION_FACTOR
    )

    latest = df.iloc[0]

    # ======================================
    # 6. LIVE MOTOR STATUS
    # ======================================

    st.subheader("🔴 LIVE MOTOR STATUS")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Temperature",
        f"{latest['temperature']:.1f} °C"
    )

    col2.metric(
        "Humidity",
        f"{latest['humidity']:.1f} %"
    )

    col3.metric(
        "Vibration Score",
        f"{latest['vibration_score']:.2f}"
    )

    col4.metric(
        "Raw Vibration Pulses",
        f"{latest['vibration']:.0f}"
    )

    # ======================================
    # 7. MOTOR CONDITION
    # ======================================

    condition = str(
        latest["predicted_condition"]
    ).upper()

    st.subheader("MOTOR CONDITION")

    if condition == "NORMAL":

        st.success("🟢 MOTOR CONDITION: NORMAL")

    elif condition == "WARNING":

        st.warning("🟠 MOTOR CONDITION: WARNING")

    elif condition == "FAULT":

        st.error("🔴 MOTOR CONDITION: FAULT")

    else:

        st.info(f"MOTOR CONDITION: {condition}")

    st.write(
        f"**Model:** {latest['model_name']}"
    )

    st.write(
        f"**Last Reading:** {latest['reading_time']}"
    )

    st.write(
        f"**Database Record ID:** {latest['id']}"
    )

    st.divider()

    # ======================================
    # 8. CONDITION STATISTICS
    # ======================================

    st.subheader("📊 MOTOR CONDITION STATISTICS")

    total_records = len(df)

    normal_count = (
        df["predicted_condition"] == "NORMAL"
    ).sum()

    warning_count = (
        df["predicted_condition"] == "WARNING"
    ).sum()

    fault_count = (
        df["predicted_condition"] == "FAULT"
    ).sum()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Records Loaded", total_records)

    c2.metric("NORMAL", int(normal_count))

    c3.metric("WARNING", int(warning_count))

    c4.metric("FAULT", int(fault_count))

    # ======================================
    # 9. HISTORICAL SENSOR CHARTS
    # ======================================

    st.divider()

    st.subheader("📈 HISTORICAL SENSOR MONITORING")

    chart_df = df.sort_values(
        "reading_time"
    ).set_index("reading_time")

    st.markdown("**Temperature History (°C)**")

    st.line_chart(
        chart_df[["temperature"]],
        height=250
    )

    st.markdown("**Humidity History (%)**")

    st.line_chart(
        chart_df[["humidity"]],
        height=250
    )

    st.markdown("**Vibration Score History**")

    st.line_chart(
        chart_df[["vibration_score"]],
        height=250
    )

    # ======================================
    # 10. HISTORICAL DATABASE RECORDS
    # ======================================

    st.divider()

    st.subheader("📋 HISTORICAL MOTOR READINGS")

    display_df = df.copy()

    display_df["vibration_score"] = (
        display_df["vibration_score"].round(2)
    )

    display_df = display_df.rename(
        columns={
            "id": "Record ID",
            "temperature": "Temperature (°C)",
            "humidity": "Humidity (%)",
            "vibration": "Raw Pulses",
            "vibration_score": "Vibration Score",
            "predicted_condition": "Motor Condition",
            "model_name": "ML Model",
            "reading_time": "Reading Time"
        }
    )

    columns_to_show = [
        "Record ID",
        "Temperature (°C)",
        "Humidity (%)",
        "Vibration Score",
        "Raw Pulses",
        "Motor Condition",
        "ML Model",
        "Reading Time"
    ]

    st.dataframe(
        display_df[columns_to_show],
        use_container_width=True,
        hide_index=True
    )

    # ======================================
    # 11. DOWNLOAD HISTORICAL DATA
    # ======================================

    csv_data = display_df[
        columns_to_show
    ].to_csv(index=False).encode("utf-8")

    st.download_button(
        label="⬇️ Download Historical Data CSV",
        data=csv_data,
        file_name="motor_historical_readings.csv",
        mime="text/csv"
    )

    st.caption(
        "Dashboard refreshes automatically every 3 seconds."
    )

except mysql.connector.Error as error:

    st.error(f"Database connection error: {error}")

except Exception as error:

    st.error(f"Dashboard error: {error}")
