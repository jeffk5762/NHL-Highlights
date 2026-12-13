import contextlib
import io
import socket
import struct
import unittest
from unittest import mock

import nhl_live_reaper_cues_Version11 as cues


class ReaperOscTests(unittest.TestCase):
    def test_sends_marker_action_to_local_udp_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
            receiver.bind(("127.0.0.1", 0))
            receiver.settimeout(1)
            self.assertTrue(cues.send_reaper_marker_osc(receiver.getsockname()[1]))
            packet, _ = receiver.recvfrom(1024)
        self.assertEqual(packet, b"/action\0,i\0\0" + struct.pack(">i", 40157))

    def test_send_failure_is_reported(self):
        with mock.patch.object(cues.socket, "socket", side_effect=OSError("network error")):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertFalse(cues.send_reaper_marker_osc(8000))
        self.assertIn("network error", output.getvalue())

    def test_live_save_uses_osc_without_sending_key(self):
        play = {"event_id": "1", "period": 1, "time_in_period": "01:00"}
        args = ["script", "123", "--from-start", "--send-osc", "--osc-port", "8765"]
        with mock.patch("sys.argv", args), \
             mock.patch.object(cues, "ensure_csv_header"), \
             mock.patch.object(cues, "load_seen_ids", return_value=set()), \
             mock.patch.object(cues, "save_seen_ids"), \
             mock.patch.object(cues, "fetch_play_by_play_with_fallback", return_value=({}, "new")), \
             mock.patch.object(cues, "get_plays_from_response", return_value=[play]), \
             mock.patch.object(cues, "normalize_play", return_value=play), \
             mock.patch.object(cues, "is_save_event", return_value=True), \
             mock.patch.object(cues, "build_marker_name", return_value="save"), \
             mock.patch.object(cues, "send_reaper_marker_osc", return_value=True) as send_osc, \
             mock.patch.object(cues, "send_reaper_marker_key") as send_key, \
             mock.patch.object(cues, "append_cue") as append:
            cues.main()
        send_osc.assert_called_once_with(8765)
        send_key.assert_not_called()
        self.assertFalse(append.call_args.args[3])

    def test_marker_methods_are_mutually_exclusive(self):
        with mock.patch("sys.argv", ["script", "123", "--send-hotkey", "--send-osc"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                cues.main()
        self.assertEqual(error.exception.code, 2)

    def test_invalid_port_is_rejected(self):
        with mock.patch("sys.argv", ["script", "123", "--send-osc", "--osc-port", "0"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                cues.main()
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
