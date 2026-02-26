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
COM_PORT = 'COM3' 
BAUD_RATE = 9600

# PoC Hardcoded Variables
AMBIENT_TEMP_C = 25.0  # Kept constant as you requested
TRIGGER_THRESHOLD = 0.80 # 80% Probability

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
while True:
    try:
        # Read the line from Arduino and decode it from bytes to string
        if arduino.in_waiting > 0:
            raw_data = arduino.readline().decode('utf-8').strip()
            
            # Skip empty lines or malformed data
            if not raw_data:
                continue
                
            current_temp = float(raw_data)
            current_time = time.time()
            
            # Add to history
            history.append((current_time, current_temp))
            
            # We need at least 2 readings to calculate a rate of rise
            if len(history) < 2:
                print(f"Temp: {current_temp}°C | Initializing history...")
                continue
                
            # --- Feature Engineering (Live) ---
            rates = []
            # Calculate the rate of rise for the recent history window
            for i in range(1, len(history)):
                t_diff = history[i][0] - history[i-1][0]
                temp_diff = history[i][1] - history[i-1][1]
                rate = temp_diff / t_diff if t_diff > 0 else 0
                rates.append(rate)
            
            # 1. Rolling Rise Rate (Average of the recent rates)
            rolling_rise_rate = sum(rates) / len(rates)
            
            # 2. MaxTemp Squared
            temp_squared = current_temp ** 2
            
            # 3. Interaction Term
            temp_x_rate = current_temp * rolling_rise_rate
            
            # --- Prepare Data for Model ---
            # Must exactly match the order saved in the joblib dictionary!
            live_data = pd.DataFrame([{
                'MaxTemp_C': current_temp,
                'AmbientTemp_C': AMBIENT_TEMP_C,
                'Rolling_Rise_Rate': rolling_rise_rate,
                'MaxTemp_Squared': temp_squared,
                'Temp_x_Rate': temp_x_rate
            }], columns=features_order)
            
            # Scale and Predict
            live_data_scaled = scaler.transform(live_data)
            prediction = model.predict(live_data_scaled)[0]
            
            # Clip probability between 0 and 1
            probability = np.clip(prediction, 0.0, 1.0)
            
            # --- Decision Engine ---
            status = "NORMAL"
            if probability >= TRIGGER_THRESHOLD:
                status = "CRITICAL - RTH TRIGGERED!"
                arduino.write(b'R') # Send Red Trigger
            else:
                arduino.write(b'G') # Send Green Trigger
                
            # --- PC Console Output (The "Wow" Factor) ---
            print(f"Temp: {current_temp:.1f}°C | "
                  f"Rise Rate: {rolling_rise_rate:.3f}°C/s | "
                  f"TR Risk: {probability*100:.1f}% | "
                  f"[{status}]")
                  
    except ValueError:
        # Happens if Arduino sends garbage data while plugging in
        pass
    except KeyboardInterrupt:
        print("\nShutting down Thermal Guardian...")
        arduino.close()
        break