import os
import threading

import zmq

WORKER_URL = os.environ.get("WORKER_URL", "tcp://localhost:5555")

_socket = None
_lock = threading.Lock()


def send_task(task: dict):
    global _socket
    try:
        with _lock:
            if _socket is None:
                _socket = zmq.Context.instance().socket(zmq.PUSH)
                _socket.setsockopt(zmq.LINGER, 0)
                _socket.connect(WORKER_URL)
            _socket.send_json(task, flags=zmq.NOBLOCK)
    except zmq.ZMQError as e:
        print(f"Nie udalo sie przekazac zadania do workera: {e}")
