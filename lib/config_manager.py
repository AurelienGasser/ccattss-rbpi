"""
Configuration management for the CATS application
"""

import json
import os
from datetime import datetime


DEFAULT_SENTINEL_SPEED_NS_PER_SEC = 2000


class ConfigManager:
    def __init__(self, config_dir="config", config_file="config.json"):
        self.config_dir = config_dir
        self.config_file = os.path.join(config_dir, config_file)
        self.config = {
            "mode": "manual",
            "sentinel_speed_ns_per_sec": DEFAULT_SENTINEL_SPEED_NS_PER_SEC,
            "counters": [],
        }

    def load(self):
        """Load configuration from file and update state"""
        if os.path.exists(self.config_file):
            with open(self.config_file, "r") as f:
                config = json.load(f)

            self.config["mode"] = config.get("mode", "manual")
            self.config["sentinel_speed_ns_per_sec"] = config.get(
                "sentinel_speed_ns_per_sec", 2000
            )
            self.config["counters"] = config.get("counters", [])
            for counter in config["counters"]:
                for point in counter['coords']:
                    print(counter['coords'][point])

            print(
                f"Loaded config: mode={self.config['mode']}, sentinel_speed_ns_per_sec={self.config['sentinel_speed_ns_per_sec']} {len(self.config['counters'])} counter entries"
            )
        else:
            print("No configuration file found, creating default...")
            self.create_default()
        return self.config

    def save(self):
        print("save start")
        self.config["timestamp"] = datetime.now().isoformat()

        os.makedirs(self.config_dir, exist_ok=True)

        # Backup existing file if it exists
        if os.path.exists(self.config_file):
            backup_name = self._create_backup_filename()
            os.rename(self.config_file, backup_name)
            print(f"Backed up existing config to {backup_name}")

        # Save new configuration
        with open(self.config_file, "w") as f:
            json.dump(self.config, f, indent=2)

        print("save end")
        return True

    def update_config(self, config):
        for key in config.keys():
            self.config[key] = config[key]
        self.save()

    def update_counters(self, counters):
        self.config["counters"] = counters
        self.save()

    def _create_backup_filename(self):
        """Create a non-overlapping backup filename"""
        base_name, ext = os.path.splitext(self.config_file)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{base_name}_backup_{timestamp}{ext}"

        # If somehow this backup name exists, add a counter
        counter = 1
        while os.path.exists(backup_name):
            backup_name = f"{base_name}_backup_{timestamp}_{counter}{ext}"
            counter += 1

        return backup_name
