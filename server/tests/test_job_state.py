"""Focused tests for low-write maintenance heartbeats."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import job_state


class JobStatePublisherTests(unittest.TestCase):
    def test_only_heartbeat_change_is_suppressed_before_interval(self):
        state = {"status": "success", "next_run": "2026-10-24T03:00:00+00:00"}
        elapsed = [0]
        with patch.object(job_state, "write") as write:
            publish = job_state.publisher("scryfall", state, clock=lambda: elapsed[0])
            self.assertTrue(publish())
            heartbeat = state["heartbeat"]
            elapsed[0] = 5
            state["next_run"] = "2026-10-24T03:00:00+00:00"
            self.assertFalse(publish())
        self.assertEqual(write.call_count, 1)
        self.assertEqual(state["heartbeat"], heartbeat)

    def test_heartbeat_is_renewed_periodically(self):
        state = {"status": "success"}
        elapsed = [0]
        instants = iter((
            datetime(2026, 10, 23, 12, 0, tzinfo=timezone.utc),
            datetime(2026, 10, 23, 12, 0, 20, tzinfo=timezone.utc),
        ))
        with patch.object(job_state, "write") as write, patch.object(job_state, "now", side_effect=instants):
            publish = job_state.publisher("backup", state, clock=lambda: elapsed[0])
            self.assertTrue(publish())
            first = state["heartbeat"]
            elapsed[0] = job_state.HEARTBEAT_INTERVAL
            self.assertTrue(publish())
        self.assertEqual(write.call_count, 2)
        self.assertNotEqual(state["heartbeat"], first)

    def test_state_change_is_published_immediately(self):
        state = {"status": "running", "phase": "Démarrage", "processed": 0}
        elapsed = [0]
        with patch.object(job_state, "write") as write:
            publish = job_state.publisher("scryfall", state, clock=lambda: elapsed[0])
            self.assertTrue(publish())
            elapsed[0] = 2
            state.update(phase="Import", processed=1000)
            self.assertTrue(publish())
        self.assertEqual(write.call_count, 2)

    def test_unavailable_threshold_keeps_a_safe_margin(self):
        instant = datetime(2026, 10, 23, 12, 0, tzinfo=timezone.utc)
        self.assertLess(job_state.HEARTBEAT_INTERVAL, job_state.UNAVAILABLE_AFTER)
        states = [
            {"heartbeat": (instant - timedelta(seconds=59)).isoformat()},
            {"heartbeat": (instant - timedelta(seconds=61)).isoformat()},
        ]
        with patch.object(job_state, "read", side_effect=states), patch.object(job_state, "request_path") as request_path, patch.object(job_state, "now", return_value=instant):
            request_path.return_value.exists.return_value = False
            self.assertFalse(job_state.status("backup")["unavailable"])
            self.assertTrue(job_state.status("backup")["unavailable"])


if __name__ == "__main__":
    unittest.main()
