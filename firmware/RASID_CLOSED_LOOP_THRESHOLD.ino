
/*
  RASID - Automatic Target Detection & Servo Correction
  VARIANT: runtime-adjustable detection threshold (for the RASID dashboard)

  Changes from RASID_CLOSED_LOOP.ino (everything else is identical):
    - DETECTION_MAX_CM (const 15.0) became the variable detectionMaxCm,
      still 15.0 at power-up.
    - The sketch reads serial commands:  SET_THRESHOLD <cm>\n
      Valid range 10..200 cm. Replies "ACK THRESHOLD: <cm>" on success,
      "ERR THRESHOLD <reason>" otherwise.
    - "THRESHOLD: <cm>" is printed once at start-up.
  The dashboard shows a threshold as active on hardware only after the ACK.
  Board: Arduino UNO

  Servo 1 (Scanner)  -> D5
  Servo 2 (Target)   -> D6
  HC-SR04 TRIG       -> D2
  HC-SR04 ECHO       -> D3

  Automatic operation:
  1. Servo 1 scans from 0 to 180 degrees and back.
  2. Ultrasonic sensor detects a target.
  3. Servo 1 pauses at the detection angle.
  4. Servo 2 moves to the detected angle.
  5. Wait 1 second.
  6. Servo 2 moves to the corrected angle.
  7. Wait for correction movement.
  8. Servo 1 automatically resumes scanning.
*/

#include <Servo.h>
#include <math.h>

// ---------------- PIN CONFIGURATION ----------------

const byte SCAN_SERVO_PIN   = 5;
const byte TARGET_SERVO_PIN = 6;

const byte TRIG_PIN = 2;
const byte ECHO_PIN = 3;

// ---------------- SERVO CONFIGURATION ----------------

Servo scanServo;
Servo targetServo;

const int SCAN_MIN  = 0;
const int SCAN_MAX  = 180;
const int SCAN_STEP = 10;

int scanAngle = 0;
int scanDirection = 1;

// ---------------- SCANNING SETTINGS ----------------

const unsigned long SCAN_INTERVAL_MS = 250;
const unsigned long SERVO_SETTLE_MS  = 35;

unsigned long lastScanTime = 0;

const float DETECTION_MIN_SETTABLE_CM = 10.0;
const float DETECTION_MAX_SETTABLE_CM = 200.0;
float detectionMaxCm = 15.0;   // was: const float DETECTION_MAX_CM = 15.0;

// ---------------- SERIAL COMMANDS ----------------

char cmdBuf[32];
byte cmdLen = 0;

void handleCommand(char *cmd) {
  // Expected: SET_THRESHOLD <cm>
  const char *prefix = "SET_THRESHOLD";
  if (strncmp(cmd, prefix, strlen(prefix)) != 0) {
    return;  // ignore anything else
  }
  char *arg = cmd + strlen(prefix);
  while (*arg == ' ') arg++;
  if (*arg == '\0') {
    Serial.println("ERR THRESHOLD missing value");
    return;
  }
  float v = atof(arg);
  if (v < DETECTION_MIN_SETTABLE_CM || v > DETECTION_MAX_SETTABLE_CM) {
    Serial.println("ERR THRESHOLD out of range (10-200)");
    return;
  }
  detectionMaxCm = v;
  Serial.print("ACK THRESHOLD: ");
  Serial.println(detectionMaxCm);
}

void pollSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      cmdBuf[cmdLen] = '\0';
      if (cmdLen > 0) handleCommand(cmdBuf);
      cmdLen = 0;
    } else if (cmdLen < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdLen++] = c;
    } else {
      cmdLen = 0;  // overflow: drop the line
    }
  }
}

// ---------------- ERROR CALIBRATION ----------------

// Experimental average absolute error
const float ESTIMATED_ERROR_DEG = 8.7083;

// Correction delay
const unsigned long CORRECTION_DELAY_MS = 1000;

// Allow Servo 2 to move before scanning resumes
const unsigned long RESUME_DELAY_MS = 500;

// ---------------- SYSTEM STATE ----------------

enum SystemState {
  SCANNING,
  WAITING_FOR_CORRECTION,
  WAITING_TO_RESUME
};

SystemState systemState = SCANNING;

unsigned long detectionTime = 0;
unsigned long correctionTime = 0;

int detectedAngle = 0;
int correctedAngle = 0;

// ---------------- ULTRASONIC FUNCTION ----------------

float readDistance() {

  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(3);

  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);

  digitalWrite(TRIG_PIN, LOW);

  unsigned long duration =
    pulseIn(ECHO_PIN, HIGH, 25000UL);

  if (duration == 0) {
    return -1.0;
  }

  float distance = duration * 0.0343 / 2.0;

  return distance;
}

// ---------------- TARGET DETECTION ----------------

void detectTarget(float distance) {

  // Pause scanner at detected angle
  scanServo.write(scanAngle);

  detectedAngle = scanAngle;

  // Calculate corrected angle
  correctedAngle = round(
    detectedAngle + ESTIMATED_ERROR_DEG
  );

  correctedAngle = constrain(
    correctedAngle, 0, 180
  );

  // Move Servo 2 to initial target angle
  targetServo.write(detectedAngle);

  detectionTime = millis();

  systemState = WAITING_FOR_CORRECTION;

  Serial.println("TARGET DETECTED");

  Serial.print("Distance: ");
  Serial.print(distance);
  Serial.println(" cm");

  Serial.print("Detected Angle: ");
  Serial.println(detectedAngle);

  Serial.print("Initial Servo 2 Angle: ");
  Serial.println(detectedAngle);

  Serial.print("Corrected Angle: ");
  Serial.println(correctedAngle);
}

// ---------------- SETUP ----------------

void setup() {

  Serial.begin(115200);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);

  scanServo.attach(SCAN_SERVO_PIN);
  targetServo.attach(TARGET_SERVO_PIN);

  scanServo.write(SCAN_MIN);
  targetServo.write(90);

  delay(500);

  Serial.println("RASID SYSTEM STARTED");
  Serial.println("AUTOMATIC SCANNING...");
  Serial.print("THRESHOLD: ");
  Serial.println(detectionMaxCm);
}

// ---------------- MAIN LOOP ----------------

void loop() {

  pollSerial();

  // STATE 1: AUTOMATIC SCANNING

  if (systemState == SCANNING) {

    if (millis() - lastScanTime <
        SCAN_INTERVAL_MS) {
      return;
    }

    lastScanTime = millis();

    scanServo.write(scanAngle);

    delay(SERVO_SETTLE_MS);

    float distance = readDistance();

    Serial.print("Scan Angle: ");
    Serial.print(scanAngle);

    Serial.print(" | Distance: ");
    Serial.println(distance);

    // Detect target
    if (distance > 0 &&
        distance <= detectionMaxCm) {

      detectTarget(distance);
      return;
    }

    // Update scan direction
    scanAngle += scanDirection * SCAN_STEP;

    if (scanAngle >= SCAN_MAX) {

      scanAngle = SCAN_MAX;
      scanDirection = -1;

    } 
    else if (scanAngle <= SCAN_MIN) {

      scanAngle = SCAN_MIN;
      scanDirection = 1;
    }
  }

  // STATE 2: WAIT BEFORE APPLYING CORRECTION

  else if (systemState == WAITING_FOR_CORRECTION) {

    if (millis() - detectionTime >=
        CORRECTION_DELAY_MS) {

      targetServo.write(correctedAngle);

      Serial.println("CORRECTION APPLIED");

      Serial.print("Final Servo 2 Angle: ");
      Serial.println(correctedAngle);

      Serial.println("RESUMING SCANNING SOON...");

      correctionTime = millis();

      systemState = WAITING_TO_RESUME;
    }
  }

  // STATE 3: RESUME AUTOMATIC SCANNING

  else if (systemState == WAITING_TO_RESUME) {

    if (millis() - correctionTime >=
        RESUME_DELAY_MS) {

      Serial.println("AUTOMATIC SCANNING RESUMED");

      systemState = SCANNING;

      // Continue from the next scan angle
      // without resetting the scan position.
      lastScanTime = millis();
    }
  }
}
