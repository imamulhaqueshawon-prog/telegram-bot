import unittest
import math
import sys
import os

# Set headless mode for Pygame
os.environ["HEADLESS_TEST"] = "true"

from offline_shooter.server import GameServer, WEAPONS
from offline_shooter.client import GameClient

class TestOfflineShooterGame(unittest.TestCase):
    def setUp(self):
        # Create a server instance on a non-standard port for testing
        self.server = GameServer(host="127.0.0.1", port=15555)

    def test_map_initialization(self):
        # Test obstacles generated on map init
        self.assertTrue(len(self.server.obstacles) > 0)
        # Check that they have valid dimensions
        for obs in self.server.obstacles:
            self.assertIn("x", obs)
            self.assertIn("y", obs)
            self.assertTrue(obs["radius"] > 0)

    def test_loot_initialization(self):
        # Test dropped items count
        self.assertTrue(len(self.server.items) > 0)
        for item in self.server.items:
            self.assertIn("type", item)
            self.assertTrue(item["active"])

    def test_weapons_config(self):
        # Test WEAPONS configuration matches spec
        self.assertIn("Fist", WEAPONS)
        self.assertIn("Pistol", WEAPONS)
        self.assertIn("Rifle", WEAPONS)
        self.assertIn("Shotgun", WEAPONS)
        self.assertIn("Sniper", WEAPONS)

        self.assertEqual(WEAPONS["Fist"]["damage"], 15)
        self.assertEqual(WEAPONS["Sniper"]["damage"], 75)

    def test_bot_spawning(self):
        # Spawn some bots
        self.server.spawn_bots(5)
        # Filter for bots
        bots = [p for p in self.server.players.values() if p.get("is_bot")]
        self.assertEqual(len(bots), 5)

        # Test bot initial states
        for bot in bots:
            self.assertTrue(bot["is_alive"])
            self.assertEqual(bot["health"], 100)
            self.assertTrue(bot["weapon"] in ["Fist", "Pistol"])

    def test_storm_progression(self):
        # Test storm initialized correctly
        initial_radius = self.server.storm_radius
        self.assertTrue(initial_radius > 0)

        # Advance storm by small dt in waiting state
        self.server.update_storm(5.0)
        self.assertEqual(self.server.storm_state, "waiting")
        self.assertEqual(self.server.storm_radius, initial_radius)

        # Force shrink storm phase
        self.server.storm_timer = -1.0
        self.server.update_storm(1.0)
        self.assertEqual(self.server.storm_state, "shrinking")

        # Check that target radius has shrunk
        self.assertTrue(self.server.storm_target_radius < initial_radius)

    def test_bullet_physics_and_range(self):
        # Add a dummy player
        self.server.players["p_dummy"] = {
            "id": "p_dummy",
            "name": "Dummy",
            "x": 100,
            "y": 100,
            "angle": 0,
            "health": 100,
            "is_alive": True,
            "weapon": "Pistol",
            "ammo": 10,
            "medkits": 1,
            "kills": 0,
            "color": [255, 255, 255]
        }

        # Shoot weapon
        self.server.shoot_weapon("p_dummy")
        self.assertEqual(len(self.server.bullets), 1)

        # Check bullet properties
        bullet = self.server.bullets[0]
        self.assertEqual(bullet["owner_id"], "p_dummy")
        self.assertTrue(bullet["range_left"] > 0)

if __name__ == "__main__":
    unittest.main()
