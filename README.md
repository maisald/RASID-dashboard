# RASID | رَاصِد
**Radar-Based Autonomous Surveillance & Intelligent Detection** — Arduino-Based Radar Detection, Target Tracking & Control System
MEN 322 – System Dynamics & Control. *Educational prototype, not a military/security system.*

## Run on macOS (Terminal inside Cursor)
```bash
cd ~/MEN322_DASHBOARD              # go into the project folder
python3 -m venv .venv              # create a private Python environment (first time only)
source .venv/bin/activate          # switch it on (do this in every new terminal)
pip install -r requirements.txt    # install the libraries (first time, or after updates)
streamlit run app.py               # start the dashboard; your browser opens at http://localhost:8501
```
Stop it with `Ctrl + C` in the terminal.

## DEMO MODE (default)
Replays the real recorded experiment from `data/MEN322_Open_Loop_Test(1).xlsx`. Nothing is simulated or invented.
Use Play / Pause / Restart, the speed selector and the slider on **Live Radar**.

## LIVE MODE
1. Upload the sketch and **close the Arduino IDE Serial Monitor** (only one program can use the port).
2. Sidebar → *LIVE MODE* → pick the port (e.g. `/dev/cu.usbmodem1301`), baud **9600**, **Connect**.
3. Expected lines: `Time_s,Angle_deg,Distance_cm,Danger` (and `NO READING,UNKNOWN` for no echo). Servo 2 shows *unavailable* unless a 5th `Servo2_Target` column is sent.

## Structure
`app.py` entry · `core/` data, serial, control maths, report · `components/` charts, radar, diagrams, theme · `views/` the 7 pages ·
`data/` workbook · `tests/` · `dashboard/` + `legacy_app_v1.py` = retired v1 simulator (kept, unused).

## Limitations
Closed-loop results are theoretical (no output-angle sensor). Servo 2 position is not measured. PDF is text/tables only.
