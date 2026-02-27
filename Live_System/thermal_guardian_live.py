import serial
import time
import joblib
import pandas as pd
import numpy as np
from collections import deque

# ==========================================
# 1. CONFIGURATION
# ==========================================
# CHANGE THIS to your Arduino's actual port (e.g., 'COM3' on Windows, '/dev/ttyUSB0' on Mac/Linux)
COM_PORT = 'COM6' 
BAUD_RATE = 9600

# PoC Hardcoded Variables
AMBIENT_TEMP_C = 30.0  # Kept constant as decided
TRIGGER_THRESHOLD = 0.80 # 80% Probability

# --- SIMULATION SETTINGS ---
SIMULATION_MODE = True       # Set to False to use real room temperature
virtual_heat_modifier = 0.0  # Starts at 0
HEAT_SPIKE_RATE = 2.5        # Degrees to add per loop (simulates aggressive thermal event)

# ==========================================
# 2. LOAD THE ML BRAIN
# ==========================================
print("Loading Thermal Guardian ML Package...")
package = joblib.load('thermal_guardian_pack.joblib')
model = package['model']
scaler = package['scaler']
features_order = package['features']
print("Model loaded successfully. Waiting for Arduino data...\n")

# ==========================================
# 3. INITIALIZE TRACKING VARIABLES
# ==========================================
# We need history to calculate the "Rolling Rise Rate"
# Deque keeps the last 3 temperature/time readings automatically
history = deque(maxlen=4) 

# Connect to the Arduino
try:
    arduino = serial.Serial(COM_PORT, BAUD_RATE, timeout=1)
    time.sleep(2) # Give Arduino 2 seconds to reset after connection
except Exception as e:
    print(f"Failed to connect to Arduino on {COM_PORT}: {e}")
    exit()

# ==========================================
# 4. THE LIVE MAIN LOOP
# ==========================================
print("Starting live loop. Waiting for data...")

while True:
    try:
        if arduino.in_waiting > 0:
            # 1. Read the raw bytes directly to see exactly what arrives
            raw_bytes = arduino.readline()
            # print(f"\n[DEBUG 1] Raw bytes received: {raw_bytes}")
            
            # 2. Decode and clean the string
            raw_data = raw_bytes.decode('utf-8', errors='ignore').strip()
            # print(f"[DEBUG 2] Decoded string: '{raw_data}'")
            
            # Skip empty lines
            if not raw_data:
                # print("[DEBUG 3] String was empty, skipping.")
                continue
                
            # 3. Attempt to convert straight to a float
            try:
                current_temp = float(raw_data)
                # print(f"[DEBUG 4] Success! Float converted: {current_temp}")
            except ValueError:
                # print(f"[DEBUG ERROR] Could not convert '{raw_data}' to a number! Skipping.")
                
                continue
            
            # ==========================================
            # --- FAULT INJECTION (VIRTUAL HEAT) ---
            # ==========================================
            if SIMULATION_MODE:
                virtual_heat_modifier += HEAT_SPIKE_RATE
                current_temp += virtual_heat_modifier
                print(f"[SIMULATION] Artificial Heat Added: +{virtual_heat_modifier:.1f}°C")
            
            # --- If we make it here, we have a valid temperature! ---
            current_time = time.time()
            history.append((current_time, current_temp))
            
            if len(history) < 2:
                print(f"Temp: {current_temp}°C | Initializing history...")
                continue
                
            # --- Feature Engineering ---
            rates = []
            for i in range(1, len(history)):
                t_diff = history[i][0] - history[i-1][0]
                temp_diff = history[i][1] - history[i-1][1]
                rate = temp_diff / t_diff if t_diff > 0 else 0
                rates.append(rate)
            
            rolling_rise_rate = sum(rates) / len(rates)
            temp_squared = current_temp ** 2
            temp_x_rate = current_temp * rolling_rise_rate
            
            # --- Predict ---
            live_data = pd.DataFrame([{
                'MaxTemp_C': current_temp,
                'AmbientTemp_C': AMBIENT_TEMP_C,
                'Rolling_Rise_Rate': rolling_rise_rate,
                'MaxTemp_Squared': temp_squared,
                'Temp_x_Rate': temp_x_rate
            }], columns=features_order)
            
            live_data_scaled = scaler.transform(live_data)
            prediction = model.predict(live_data_scaled)[0]
            probability = np.clip(prediction, 0.0, 1.0)
            
            # --- Decision Engine ---
            status = "NORMAL"
            if probability >= TRIGGER_THRESHOLD:
                status = "CRITICAL - RTH TRIGGERED!"
                arduino.write(b'R') 
            else:
                arduino.write(b'G') 
                
            # --- Final Output ---
            print(f"*** SYSTEM: Temp: {current_temp:.1f}°C | "
                  f"Rise Rate: {rolling_rise_rate:.3f}°C/s | "
                  f"TR Risk: {probability*100:.1f}% | "
                  f"[{status}] ***")
                  
    except KeyboardInterrupt:
        print("\nShutting down Thermal Guardian...")
        arduino.close()
        break
    except Exception as e:
        # Catch any other weird errors so it doesn't fail silently
        print(f"[FATAL DEBUG ERROR] Something broke: {e}")