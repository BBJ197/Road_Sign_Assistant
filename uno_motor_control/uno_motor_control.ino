/*
 * Arduino Uno - motor control receiver
 *
 * This replaces the Bluetooth (HC-05) input side of your existing car
 * project. The command source is now the ESP32-CAM instead of a phone's
 * Bluetooth connection - but the command protocol (single characters:
 * F/B/L/R/S) and your existing motor-driving logic can stay the same.
 *
 * If you already have working motor code from your Bluetooth project,
 * KEEP your motor functions (moveForward(), moveBackward(), etc. or your
 * digitalWrite/analogWrite logic) and just replace how commands are read -
 * swap your old SoftwareSerial(HC-05 RX/TX pins) for this one, wired to
 * the ESP32 instead of the Bluetooth module.
 *
 * Wiring:
 *   Uno pin 10 (RX) <- ESP32 GPIO15 (TX)      [direct wire is fine, 3.3V into Uno reads as HIGH]
 *   Uno pin 11 (TX) -> voltage divider -> ESP32 GPIO14 (RX)
 *     (e.g. Uno TX -> 1k resistor -> ESP32 RX -> 2k resistor -> GND)
 *     This drops the Uno's 5V signal down to a safe ~3.3V for the ESP32.
 */

#include <SoftwareSerial.h>

#define ESP_RX_PIN 10  // Uno RX <- ESP32 TX
#define ESP_TX_PIN 11  // Uno TX -> (through divider) -> ESP32 RX
SoftwareSerial espSerial(ESP_RX_PIN, ESP_TX_PIN);

// ---------------------------------------------------------------------------
// Motor driver pins - adjust these to match your existing wiring
// (example assumes a generic L298N-style driver)
// ---------------------------------------------------------------------------
#define ENA 5   // left motor speed (PWM)
#define IN1 6
#define IN2 7
#define ENB 9   // right motor speed (PWM)
#define IN3 8
#define IN4 4

const int MOTOR_SPEED = 200;  // 0-255

void stopMotors() {
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, 0);
    analogWrite(ENB, 0);
}

void moveForward() {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, MOTOR_SPEED);
    analogWrite(ENB, MOTOR_SPEED);
}

void moveBackward() {
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, HIGH);
    analogWrite(ENA, MOTOR_SPEED);
    analogWrite(ENB, MOTOR_SPEED);
}

void turnLeft() {
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, MOTOR_SPEED);
    analogWrite(ENB, MOTOR_SPEED);
}

void turnRight() {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, HIGH);
    analogWrite(ENA, MOTOR_SPEED);
    analogWrite(ENB, MOTOR_SPEED);
}

void setup() {
    Serial.begin(9600);       // USB serial, for debugging via your PC
    espSerial.begin(9600);    // link to ESP32

    pinMode(ENA, OUTPUT);
    pinMode(IN1, OUTPUT);
    pinMode(IN2, OUTPUT);
    pinMode(ENB, OUTPUT);
    pinMode(IN3, OUTPUT);
    pinMode(IN4, OUTPUT);

    stopMotors();
    Serial.println("Ready - waiting for commands from ESP32...");
}

void loop() {
    if (espSerial.available()) {
        char cmd = espSerial.read();

        switch (cmd) {
            case 'F': moveForward();  Serial.println("Forward");  break;
            case 'B': moveBackward(); Serial.println("Backward"); break;
            case 'L': turnLeft();     Serial.println("Left");     break;
            case 'R': turnRight();    Serial.println("Right");    break;
            case 'S': stopMotors();   Serial.println("Stop");     break;
            default: break;  // ignore unknown/garbage bytes
        }
    }
}
