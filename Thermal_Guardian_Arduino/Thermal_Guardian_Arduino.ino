#include "DHT.h"

// Define Pins
#define DHTPIN 2     
#define DHTTYPE DHT11   
#define GREEN_LED 8
#define RED_LED 9

// Initialize DHT sensor
DHT dht(DHTPIN, DHTTYPE);

// Variables for incoming Python commands
char command;

void setup() {
  // Start Serial Communication at 9600 baud rate
  Serial.begin(9600);
  
  // Initialize Sensor and LEDs
  dht.begin();
  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  
  // Start with Green LED on (System Normal)
  digitalWrite(GREEN_LED, HIGH);
  digitalWrite(RED_LED, LOW);
}

void loop() {
  // Wait a few seconds between measurements (DHT11 is a slow sensor)
  delay(2000);

  // Read temperature as Celsius
  float t = dht.readTemperature();

  // Check if any reads failed and exit early (to try again).
  if (isnan(t)) {
    Serial.println("Error reading DHT sensor");
    return;
  }

  // Send the temperature to the Python script over USB
  Serial.println(t);

  // Check if Python has sent a command back
  if (Serial.available() > 0) {
    command = Serial.read();
    
    // Execute LED logic based on ML prediction
    if (command == 'G') {
      digitalWrite(GREEN_LED, HIGH);
      digitalWrite(RED_LED, LOW);
    } 
    else if (command == 'R') {
      digitalWrite(RED_LED, HIGH);
      digitalWrite(GREEN_LED, LOW);
    }
  }
}