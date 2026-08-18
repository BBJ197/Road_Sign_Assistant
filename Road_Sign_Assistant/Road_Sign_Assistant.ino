#include <WiFi.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include "esp_camera.h"

const char* ssid     = "Bbj";
const char* password = "11111111";

// PUT YOUR ACTUAL PC IP HERE
const char* serverUrl = "http://192.168.0.4:5000/upload";  

#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

#define UNO_RX_PIN 14  // Unused (prevents 5V damage)
#define UNO_TX_PIN 15  // ESP32 TX -> Uno RX
HardwareSerial UnoSerial(2);

WebServer server(80);

unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL_MS = 200;

void connectWiFi() {
    WiFi.begin(ssid, password);
    Serial.print("Connecting to Wi-Fi");
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
        if (millis() - start > 20000) {
            WiFi.disconnect();
            WiFi.begin(ssid, password);
            start = millis();
        }
    }
    Serial.println("\nWiFi connected!");
    Serial.print("ESP32-CAM IP address: ");
    Serial.println(WiFi.localIP()); 
}

void setupCamera() {
    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer   = LEDC_TIMER_0;
    config.pin_d0       = Y2_GPIO_NUM;
    config.pin_d1       = Y3_GPIO_NUM;
    config.pin_d2       = Y4_GPIO_NUM;
    config.pin_d3       = Y5_GPIO_NUM;
    config.pin_d4       = Y6_GPIO_NUM;
    config.pin_d5       = Y7_GPIO_NUM;
    config.pin_d6       = Y8_GPIO_NUM;
    config.pin_d7       = Y9_GPIO_NUM;
    config.pin_xclk     = XCLK_GPIO_NUM;
    config.pin_pclk     = PCLK_GPIO_NUM;
    config.pin_vsync    = VSYNC_GPIO_NUM;
    config.pin_href     = HREF_GPIO_NUM;
    config.pin_pwdn     = PWDN_GPIO_NUM;
    config.pin_reset    = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size   = FRAMESIZE_QVGA;
    config.jpeg_quality = 12;
    config.fb_count     = 1;

    // FIX 5: Use the corrected 'sccb' naming convention for newer boards
    // (If this throws an error during compiling, change "sccb" back to "sscb")
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;

    // FIX 4: Explicitly set fb_location based on available hardware memory
    if (psramFound()) {
        config.fb_location = CAMERA_FB_IN_PSRAM;
    } else {
        config.fb_location = CAMERA_FB_IN_DRAM;
    }

    // FIX 3: Catch esp_camera_init() errors instead of failing silently
    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("CRITICAL ERROR: Camera init failed with error 0x%x\n", err);
        Serial.println("Check power supply! ESP32-CAM requires a solid 5V/2A source.");
        while (1) { delay(1000); } // Halt execution
    }
    Serial.println("Camera initialized successfully!");
}

void sendFrame() {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("Failed to capture frame.");
        return;
    }

    if (WiFi.status() == WL_CONNECTED) {
        HTTPClient http;
        http.begin(serverUrl);
        http.addHeader("Content-Type", "image/jpeg");
        
        // FIX 7: Short timeout prevents sendFrame() from blocking the drive commands
        http.setTimeout(1000); 
        
        http.POST(fb->buf, fb->len);
        http.end();
    }
    esp_camera_fb_return(fb);
}

void handleDrive() {
    if (!server.hasArg("cmd")) {
        server.send(400, "text/plain", "Missing cmd");
        return;
    }

    String cmd = server.arg("cmd");
    cmd.toUpperCase();

    if (cmd.length() != 1 || "FBLRS2570".indexOf(cmd) < 0) {
        server.send(400, "text/plain", "Invalid cmd");
        return;
    }

    UnoSerial.print(cmd);
    server.send(200, "text/plain", "OK");
}

void setup() {
    Serial.begin(115200);
    delay(1000);
    
    // FIX 1: This sketch is strictly for the ESP32. 
    UnoSerial.begin(9600, SERIAL_8N1, UNO_RX_PIN, UNO_TX_PIN);

    connectWiFi();
    setupCamera();

    server.on("/drive", handleDrive);
    server.begin();
}

void loop() {
    if (WiFi.status() != WL_CONNECTED) connectWiFi();
    
    server.handleClient();

    unsigned long now = millis();
    if (now - lastSendTime >= SEND_INTERVAL_MS) {
        lastSendTime = now;
        sendFrame();
    }
}