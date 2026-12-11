
# =====================================================
# MOTOR CONDITION MONITORING SYSTEM
# ESP32 + DECISION TREE + MYSQL
# =====================================================

import json
import serial
import joblib
import pandas as pd
import mysql.connector

from mysql.connector import Error
from datetime import datetime

# 1. SERIAL CONFIGURATION

SERIAL_PORT = "COM5"
BAUD_RATE = 115200

# Project-specific vibration scaling
VIBRATION_DIVISOR = 40.3

# 2. LOAD TRAINED MACHINE LEARNING MODEL

try:
    package = joblib.load("motor_condition_model.joblib")

    model = package["model"]
    encoder = package["encoder"]

    # Always use the exact feature order from training
    features = list(model.feature_names_in_)

    expected_features = [
        "Temperature (°C)",
        "Humidity (%)",
        "Vibration (Scaled 0–10)",
        "Vibration (Raw Pulses)"
    ]

    if features != expected_features:
        raise ValueError(
            f"Model features do not match expected features.\n"
            f"Expected: {expected_features}\n"
            f"Actual: {features}"
        )

    print("[OK] ML model loaded successfully!")
    print("[OK] Expected features:", features)

except Exception as error:
    print("[MODEL ERROR]:", error)
    raise SystemExit

# 3. INITIALIZE CONNECTIONS

connection = None
cursor = None
esp32 = None

try:

    # 4. CONNECT TO MYSQL

    connection = mysql.connector.connect(
        host="localhost",
        port=3306,
        user="motor_app",
        password="",
        database="motor_monitoring"
    )

    cursor = connection.cursor()

    print("[OK] MySQL connected successfully!")

    # 5. CONNECT TO ESP32

    esp32 = serial.Serial(
        port=SERIAL_PORT,
        baudrate=BAUD_RATE,
        timeout=2
    )

    esp32.reset_input_buffer()

    print("[OK] ESP32 connected successfully!")

    print("\n======================================")
    print("   LIVE MOTOR MONITORING STARTED")
    print("======================================")

    print("Receiving ESP32 sensor data...")
    print("Press Ctrl+C to stop.\n")

    # 6. CONTINUOUS MONITORING

    while True:

        raw_data = esp32.readline().decode(
            "utf-8",
            errors="ignore"
        ).strip()

        if not raw_data:
            continue

        try:

            # 7. READ ESP32 SENSOR DATA

            if raw_data.startswith("{"):

                sensor_data = json.loads(raw_data)

                temperature = float(
                    sensor_data["temperature"]
                )

                humidity = float(
                    sensor_data["humidity"]
                )

                raw_pulses = float(
                    sensor_data["vibration"]
                )

            else:

                # CSV FORMAT:
                # temperature,humidity,raw_pulses

                values = raw_data.split(",")

                if len(values) != 3:
                    raise ValueError(
                        "Expected temperature,humidity,raw_pulses"
                    )

                temperature = float(values[0])
                humidity = float(values[1])
                raw_pulses = float(values[2])

            # 8. CALCULATE SCALED VIBRATION

            vibration_score = (
                raw_pulses / VIBRATION_DIVISOR
            )

            # 9. PREPARE EXACT FOUR MODEL FEATURES

            reading = {
                "Temperature (°C)": temperature,
                "Humidity (%)": humidity,
                "Vibration (Scaled 0–10)": vibration_score,
                "Vibration (Raw Pulses)": raw_pulses
            }

            X_new = pd.DataFrame(
                [[reading[column] for column in features]],
                columns=features
            )

            # 10. PREDICT MOTOR CONDITION

            prediction = model.predict(X_new)

            condition = str(
                encoder.inverse_transform(
                    prediction.astype(int)
                )[0]
            )

            # 11. DISPLAY RESULTS

            print("\n======================================")
            print("TIME:", datetime.now())

            print("Temperature:", temperature, "°C")
            print("Humidity:", humidity, "%")
            print("Raw Vibration Pulses:", raw_pulses)
            print("Scaled Vibration:", round(vibration_score, 2))

            print("--------------------------------------")
            print("MODEL INPUT:")
            print(X_new.to_string(index=False))

            print("--------------------------------------")
            print("PREDICTED MOTOR CONDITION:", condition)

            # 12. SAVE DATA INTO MYSQL

            sql = """
                INSERT INTO motor_readings
                (
                    temperature,
                    humidity,
                    vibration,
                    predicted_condition,
                    model_name
                )
                VALUES (%s, %s, %s, %s, %s)
            """

            values = (
                temperature,
                humidity,
                raw_pulses,
                condition,
                "Decision Tree"
            )

            cursor.execute(sql, values)
            connection.commit()

            print("[OK] Database record saved!")
            print("Record ID:", cursor.lastrowid)

        except json.JSONDecodeError:
            print("[SKIPPED] Invalid JSON:", raw_data)

        except (KeyError, TypeError, ValueError) as error:
            print("[DATA ERROR]:", error)

        except Exception as error:
            print("[PROCESSING ERROR]:", error)

except serial.SerialException as error:
    print("\nSERIAL CONNECTION ERROR:", error)
    print("Check COM5 and close other programs using it.")

except Error as error:
    print("\nMYSQL ERROR:", error)

except KeyboardInterrupt:
    print("\nMonitoring stopped by user.")

finally:

    if cursor is not None:
        cursor.close()

    if connection is not None and connection.is_connected():
        connection.close()

    if esp32 is not None and esp32.is_open:
        esp32.close()

    print("\n======================================")
    print("   MOTOR MONITORING STOPPED")
    print("======================================")
