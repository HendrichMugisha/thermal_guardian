#include "DHT.h"

// --- Configuration ---
#define DHTPIN 2        // Digital pin connected to the DHT sensor
#define DHTTYPE DHT11   // Defining the sensor type as DHT11
#define GREEN_LED 8     // Safe status LED pin
#define RED_LED 9       // Critical status LED pin

// Initialize DHT sensor
DHT dht(DHTPIN, DHTTYPE);

void setup() {
  // Start serial communication at 9600 baud rate (Must match Python script)
  Serial.begin(9600);

  // Initialize the sensor
  dht.begin();

  // Configure LED pins as outputs
  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);

  // System boots up in a "Normal" state
  digitalWrite(GREEN_LED, HIGH);
  digitalWrite(RED_LED, LOW);
}

void loop() {
  // Wait 2 seconds between measurements (DHT11 hardware limitation)
  delay(2000);

  // Read temperature as Celsius
  float t = dht.readTemperature();

  // Check if the read failed
  if (isnan(t)) {
    // We fail silently so we don't send garbage text to Python
    return;
  }

  // --- THE FIX ---
  // Send exactly what the Python script expects: a raw float.
  Serial.println(t);

  // --- ACTUATOR LOGIC ---
  // Listen for the AI prediction trigger from the Python script
  if (Serial.available() > 0) {
    char command = Serial.read();

    if (command == 'G') {
      // Safe (Probability < 80%)
      digitalWrite(GREEN_LED, HIGH);
      digitalWrite(RED_LED, LOW);
    } 
    else if (command == 'R') {
      // Critical (Probability >= 80%) - Trigger Failsafe
      digitalWrite(RED_LED, HIGH);
      digitalWrite(GREEN_LED, LOW);
    }
  }
}