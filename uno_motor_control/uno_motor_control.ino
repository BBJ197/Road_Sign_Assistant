#include <SoftwareSerial.h>

#define ESP_RX_PIN 10  // Uno RX <- ESP32 TX
#define ESP_TX_PIN 11  // Uno TX -> ESP32 RX
SoftwareSerial espSerial(ESP_RX_PIN, ESP_TX_PIN);

#define ENA 5   // left motor speed (PWM)
#define IN1 6
#define IN2 7
#define ENB 9   // right motor speed (PWM)
#define IN3 8
#define IN4 4

int currentSpeed = 255;  // Default max speed
char currentDirection = 'S'; 

void stopMotors() {
    currentDirection = 'S';
    digitalWrite(IN1, LOW); digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW); digitalWrite(IN4, LOW);
    analogWrite(ENA, 0);
    analogWrite(ENB, 0);
}

void moveForward() {
    currentDirection = 'F';
    digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW);
    digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void moveBackward() {
    currentDirection = 'B';
    digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH);
    digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void turnLeft() {
    currentDirection = 'L';
    digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH);
    digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

void turnRight() {
    currentDirection = 'R';
    digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW);
    digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH);
    analogWrite(ENA, currentSpeed);
    analogWrite(ENB, currentSpeed);
}

// Instantly applies a new speed to whatever the car is currently doing
void updateSpeed() {
    if (currentDirection == 'F') moveForward();
    else if (currentDirection == 'B') moveBackward();
    else if (currentDirection == 'L') turnLeft();
    else if (currentDirection == 'R') turnRight();
}

void setup() {
    Serial.begin(9600);
    espSerial.begin(9600);

    pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
    pinMode(ENB, OUTPUT); pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);

    stopMotors();
    Serial.println("Ready - waiting for commands...");
}

void loop() {
    if (espSerial.available()) {
        char cmd = espSerial.read();

        switch (cmd) {
            // Direction Commands
            case 'F': moveForward();  break;
            case 'B': moveBackward(); break;
            case 'L': turnLeft();     break;
            case 'R': turnRight();    break;
            case 'S': stopMotors();   break;
            
            // Auto-Speed Control Commands sent by AI
            case '2': 
                currentSpeed = 100; // ~40% power
                Serial.println("AI Override: Speed Limit 20"); 
                updateSpeed(); 
                break;
            case '5': 
                currentSpeed = 150; // ~60% power
                Serial.println("AI Override: Speed Limit 50"); 
                updateSpeed(); 
                break;
            case '7': 
                currentSpeed = 200; // ~80% power
                Serial.println("AI Override: Speed Limit 70"); 
                updateSpeed(); 
                break;
            case '0': 
                currentSpeed = 255; // 100% power
                Serial.println("AI Override: Speed Limit 100"); 
                updateSpeed(); 
                break;
        }
    }
}