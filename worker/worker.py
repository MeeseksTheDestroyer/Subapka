import os
import time

import zmq

BIND_URL = os.environ.get("BIND_URL", "tcp://*:5555")


def send_mail(task: dict):
    sub = task["subscription"]
    if task["kind"] == "subscription_created":
        subject = f"Dodano subskrypcje: {sub['name']}"
        text = f"dodalismy do Twojego konta subskrypcje {sub['name']}"
    else:
        subject = f"Usunięto subskrypcje: {sub['name']}"
        text = f"usunelismy z Twojego konta subskrypcje {sub['name']}"

    time.sleep(2)


    print(
        f"----- MAIL -----\n"
        f"Do: {task['to']}\n"
        f"Temat: {subject}\n\n"
        f"Cześć {task['user_name']}, {text} "
        f"({sub['price']:.2f} {sub['currency']}, odnowienie {sub['renewal_date']}).\n"
        f"----------------",
        flush=True,
    )



sock = zmq.Context().socket(zmq.PULL)
sock.bind(BIND_URL)
print(f"Worker gotowy {BIND_URL}", flush=True)

while True:
    try:
        task = sock.recv_json()
        send_mail(task)
    except (ValueError, KeyError, TypeError) as e:
        print(f"Niepoprawne zadanie: {e}", flush=True)



