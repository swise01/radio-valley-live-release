"""Only the fixed go2rtc MP4 route is reachable through the viewer."""
import http.client
import socket
from contextlib import contextmanager
from urllib.parse import urlencode


class RelayConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost', timeout=5)
        self.path = path

    def connect(self):
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.settimeout(self.timeout)
            connection.connect(self.path)
        except OSError:
            connection.close()
            raise
        self.sock = connection


@contextmanager
def video_from_alias(socket_path, alias):
    connection = RelayConnection(socket_path)
    try:
        query = urlencode({'src':alias,'video':'h264'})
        connection.request('GET','/api/stream.mp4?'+query)
        with connection.getresponse() as response:
            yield response
    finally:
        connection.close()
