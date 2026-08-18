#include <SoftwareSerial.h>

// ---------------------------------------------------------------------------
// SoftwareSerial Communication with ESP32-CAM
// ESP32 GPIO 15 (TX) -> Arduino Uno Pin 10 (RX)
// Note: Pin 11 (TX) is left unconnected to eliminate any 5V risk to the ESP32.
// ---------------------------------------------------------------------------
#define ESP_RX_PIN 10  // Receives commands from ESP32 TX
#define ESP_TX_PIN 11  // Unused
SoftwareSerial espSerial(ESP_RX_PIN, ESP_TX_PIN);

// ---------------------------------------------------------------------------
// L298N Motor Driver Pins
// ---------------------------------------------------------------------------
#define ENA 5   // Left motor PWM speed
#define IN1 6   // Left motor direction
#define IN2 7   // Left motor direction
#define ENB 9   // Right motor PWM speed
#define IN3 8   // Right motor direction
#define IN4 4   // Right motor direction

// Speed and state tracking
int currentSpeed = 255;       // Default speed (0-255)
char currentDirection = 'S';  // Tracks active motion: 'F', 'B', 'L', 'R', or 'S'

void stopMotors() {
    currentDirection = 'S';
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, 0);
    analogWrite(ENB, 0);
}

void moveForward() {
    currentDirection = 'F';
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void moveBackward() {
    currentDirection = 'B';
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, HIGH);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void turnLeft() {
    currentDirection = 'L';
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, LOW);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void turnRight() {
    currentDirection = 'R';
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, HIGH);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

// Re-applies active movement when AI dynamically changes the speed
void updateSpeed() {
    if (currentDirection == 'F') moveForward();
    else if (currentDirection == 'B') moveBackward();
    else if (currentDirection == 'L') turnLeft();
    else if (currentDirection == 'R') turnRight();
}

void setup() {
    Serial.begin(9600);     // USB Serial Monitor for debugging
    espSerial.begin(9600);  // Serial link to ESP32

    pinMode(ENA, OUTPUT);
    pinMode(IN1, OUTPUT);
    pinMode(IN2, OUTPUT);
    pinMode(ENB, OUTPUT);
    pinMode(IN3, OUTPUT);
    pinMode(IN4, OUTPUT);

    stopMotors();
    Serial.println("Arduino Uno Ready. Listening on Pin 10...");
}

void loop() {
    if (espSerial.available()) {
        char cmd = espSerial.read();

        switch (cmd) {
            // Direction Controls (from Phone / D-Pad)
            case 'F': moveForward();  Serial.println("CMD: Forward");  break;
            case 'B': moveBackward(); Serial.println("CMD: Backward"); break;
            case 'L': turnLeft();     Serial.println("CMD: Left");     break;
            case 'R': turnRight();    Serial.println("CMD: Right");    break;
            case 'S': stopMotors();   Serial.println("CMD: Stop");     break;

            // ADAS Speed Overrides (from AI Sign Classifier)
            case '2': 
                currentSpeed = 100; // ~40% power for 20 km/h limit
                Serial.println("ADAS: Set speed 20 (PWM 100)");
                updateSpeed();
                break;

            case '5': 
                currentSpeed = 150; // ~60% power for 50 km/h limit
                Serial.println("ADAS: Set speed 50 (PWM 150)");
                updateSpeed();
                break;

            case '7': 
                currentSpeed = 200; // ~80% power for 70 km/h limit
                Serial.println("ADAS: Set speed 70 (PWM 200)");
                updateSpeed();
                break;

            case '0': 
                currentSpeed = 255; // 100% max power for 100 km/h limit
                Serial.println("ADAS: Set speed 100 (PWM 255)");
                updateSpeed();
                break;

            default:
                break; // Ignore unexpected bytes
        }
    }
}