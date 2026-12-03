include <Arduino.h>
#include "secrets.h""
#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>


// Marki hardware

const int LED_PIN = 18;
const int BUZZER_PIN = 19;

const int t int SCL_int SCREEN_WIDTH = 128;
const int SCREEN_HEIGHT = 64;

cnst char* WIFI_NAME= MARKI_OBL_AP_SSID;
const char* WIFI_PASSWORD = MARKI_OBL_AP_PASSWORD;



unsignedlong lastScreenUpdate = 0;
insgned long lastHeartbeat = 0;

int beepCount = 0;
nt blinkCount = 0;


const char* brainnrot[] = {
      "ESP32 locked in",
        "OLED got aura",
          "wifi has motion",
            "GPIO is cooking",
              "buzzer crashout",
                "marki final boss"
                  "absolute cinema",
                    "hardware rizz",
                      "bro became router",
cons int braimrotCount =

  bool i2cDeviceeExissts(uint8_t address) {
      Wire.beginTransmission(address);

        return Wire.endTransmission() = 0;
  }


  bool findOLED() {
      if (i2cDeviceExists(x3C)) {
            oledAddress = 0x3C;
                return true;
      }

        if (i2cDeviceExists(0x3D)) 
                oleAddress = 0x3D;
                    return true;
        }

          eturn false;
    }


    bool startOLED() {
          Wire.begin(SDA_PIN, SCL_PIN);

            Serial.println("Looking for OLED...");

              if (!findOLED()) {
                    Serial.println("OLED not found at 0x3C or 0x3D");
                        Serial.println("bro disappeared from the I2C bus");

                            return false;
              }

                if (!display.begin(
                            SSD1306_SWITCHCAPVCC,
                                    oledAddress
                )) {
                        Serial.println("SSD1306 failed to start");

                }

                  display.clearDisplay();
                    display.setTextColor(SSD1306_WHITE);
                      display.display();

                        Serial.print("OLED found at 0x");
                          Serial.println(oledAddress, HEX);

                            return true;
            }


            void showMessage(
                  constString& title,
                    const String& showMessage) {
                          if (!oedReady) {
                                return;
                          }

                                                    127,
                                                        11,
                                                            SSD1306_WHITE
                                    );

                                      display.setCursor(0, 19);
                                        display.rintln(essage);

                                          display.display();
                                


                                void showBootcreen() {
                                      if (!ledReady){
                                            return;
                                      }

                                        display.clearDisplay();

                                          display.setTextSize(2);
                                            display.setCursor(34, 8);
                                              display.println"MARKI);

                                                display.setTextSize(1);
                                                  display.setCursor(24, 35);
display.println('booting up...');

                                                      display.setCursor(13,51);
                                                        display.println"bro is locked in");

                                                          .display()

                                                            delay(1000);

                                    }


                                                      ledOn = state;
                                          }


                                          voidd blinkLED(
                                              int times,
                                                int delayTime
                                          ) {
                                              or (int i = ; i < times; ++) {
                                                    setLED(true);

                                                        delay(delayTime);

                                                            setED(false);

                                                                (delayTime;

                                                                    blinkCount++;
                                              }
                                            }


                                            ) {
                                                  tone(
                                                        UBZZER_PIN,
                                                            frequency,
                                                                duration
                                                  );

                                                    delay(duration);

                                                      noTone(BUZZER_PIN);

                                                        beepCount++;
                                                  }


                                                void startupSound() 