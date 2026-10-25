"""
test_stream_receiver.py
-----------------------
Unit tests for StreamReceiver configuration, parsing, and URL sanitization.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stream_receiver import StreamReceiver, sanitize_url, StreamState


def test_sanitize_url_masks_credentials():
    url_with_creds = "rtsp://admin:supersecret123@192.168.1.100:554/stream"
    sanitized = sanitize_url(url_with_creds)
    assert "supersecret123" not in sanitized
    assert "admin:****@" in sanitized

    http_url = "http://user:mypassword@192.168.1.50:8080/video"
    sanitized = sanitize_url(http_url)
    assert "mypassword" not in sanitized
    assert "user:****@" in sanitized

    plain_url = "http://192.168.1.50:8080/video"
    assert sanitize_url(plain_url) == plain_url

    webcam_idx = 0
    assert sanitize_url(webcam_idx) == "0"


def test_stream_receiver_source_parsing():
    cfg = {
        "stream": {
            "source": "0",
            "source_type": "webcam",
            "width": 640,
            "height": 480,
            "reconnect_enabled": False,
        }
    }
    receiver = StreamReceiver(cfg)
    assert receiver.source == 0
    assert receiver.state == StreamState.DISCONNECTED


def test_stream_receiver_url_source():
    cfg = {
        "stream": {
            "source": "http://192.168.1.100:8080/video",
            "source_type": "ip_camera",
            "width": 640,
            "height": 480,
            "reconnect_enabled": False,
        }
    }
    receiver = StreamReceiver(cfg)
    assert receiver.source == "http://192.168.1.100:8080/video"
