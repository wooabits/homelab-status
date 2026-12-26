"""Checks what does, and doesn't, end up in the public file.  python3 -m unittest discover tests"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(__file__)
os.environ["CONFIG"] = os.path.join(HERE, "..", "collector", "services.example.json")
sys.path.insert(0, os.path.join(HERE, "..", "collector"))
import collect  # noqa: E402

CLUSTER = [
    {"type": "node", "node": "pve1", "status": "online", "cpu": 0.25, "maxcpu": 8, "mem": 6, "maxmem": 24, "uptime": 172800},
    {"type": "node", "node": "pve2", "status": "online", "cpu": 0.05, "maxcpu": 8, "mem": 11, "maxmem": 22, "uptime": 90000},
    {"type": "lxc", "vmid": 101, "name": "secret-name", "status": "running"},
    {"type": "lxc", "vmid": 102, "name": "other-name", "status": "stopped"},
]


class Build(unittest.TestCase):
    def test_numbers(self):
        d = collect.build(CLUSTER, None, [], 1000)
        self.assertEqual(d["nodes"]["main"], {"up": True, "cpu": 25.0, "ram": 25.0})
        self.assertEqual((d["hist"], d["days"], d["at"]), ([15.0], 2.0, 1000))

    def test_only_safe_fields_get_out(self):
        d = collect.build(CLUSTER, {"Pi-hole main": True}, [], 1000)
        self.assertEqual(set(d), {"at", "nodes", "services", "hist", "watts", "days"})
        text = json.dumps(d)
        for private in ("pve1", "pve2", "secret-name", "other-name", "101", "Pi-hole"):
            self.assertNotIn(private, text)

    def test_running_but_failing_its_check_is_down(self):
        self.assertFalse(collect.build(CLUSTER, {"Pi-hole": False}, [], 1000)["services"]["dns"])

    def test_unchecked_service_is_left_out(self):
        self.assertNotIn("vpn", collect.build(CLUSTER, {}, [], 1000)["services"])

    def test_offline_node(self):
        d = collect.build([{**CLUSTER[0], "status": "offline"}, *CLUSTER[1:]], None, [], 1000)
        self.assertEqual(d["nodes"]["main"], {"up": False, "cpu": 0, "ram": 0})


if __name__ == "__main__":
    unittest.main()
