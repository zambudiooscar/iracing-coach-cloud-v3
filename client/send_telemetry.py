
# client/send_telemetry.py
import os, time, requests
SERVER = os.environ.get('COACH_SERVER','http://localhost:8000')
PILOT_ID = os.environ.get('PILOT_ID','pilot_test')
def send_sim():
    while True:
        payload = {"pilot_id":PILOT_ID,"car":"mx5","track":"spa","timestamp":time.time(), "data":{"speed_samples":[100,95,90,85], "lap_pct":0.5}}
        try:
            r = requests.post(SERVER + "/telemetry", json=payload, timeout=5)
            print("sent", r.status_code, r.text)
        except Exception as e:
            print("err", e)
        time.sleep(2)
if __name__=='__main__':
    send_sim()
