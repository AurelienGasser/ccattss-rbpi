from lib.state_history import StateHistory
from typing import Callable
from threading import Thread
from datetime import datetime
from lib.state_history import State
from time import sleep
import urllib.request
from lib.pump import spray

class Sprayer:
    def __init__(self, record_video: Callable):
        self.record_video = record_video
        self.last_spray_timestamp = None

    def on_new_state(self, state: State):
        if self.should_spray(state):
            self.spray()

    def should_spray(self, state: State):
        now = datetime.now()
        if (
            state.computed.is_camera_pointing_inside_counter
            and state.computed.is_camera_pointing_at_cat
            and not state.computed.is_camera_pointing_at_human
            and state.computed.cat_confidence > 0.7
            and (
                self.last_spray_timestamp is None
                or (now - self.last_spray_timestamp).seconds >= 60 * 5
            )
        ):
            return True
        return False

    def spray(self):
        self.last_spray_timestamp = datetime.now()
        thrd = Thread(target=spray, args=(2,))
        thrd.start()
        sleep(4.5)
        video = self.record_video()
        ntfy(video["timestamp"])


HOST = "http://raspberrypi.local:5000"

def ntfy(video_timestamp):
    req = urllib.request.Request("https://ntfy.sh/cat_sprayed", data=f"{HOST}/api/videos/{video_timestamp}/download".encode("utf-8"))
    with urllib.request.urlopen(req) as resp:
        print(resp.status)
        print(resp.read().decode())
