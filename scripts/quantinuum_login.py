#!/usr/bin/env python3
"""Quantinuum Nexus interactive login script.

Run this script to authenticate your Quantinuum / Nexus account and list available devices:
    python scripts/quantinuum_login.py
"""
import sys

try:
    import qnexus as qnx
except ImportError:
    print("Error: qnexus package is not installed.")
    print("Please run: pip install qnexus")
    sys.exit(1)


def main():
    print("==========================================================================")
    print(" Quantinuum Nexus Authentication & Device Preflight")
    print("==========================================================================")
    print("Initiating Quantinuum Nexus authentication...")
    print("A browser window / device authorization link will open to complete login.\n")

    try:
        # Trigger interactive login
        qnx.auth.login()
        print("\n✅ Successfully authenticated with Quantinuum Nexus!")
    except Exception as exc:
        print(f"\n❌ Login failed or interrupted: {exc}")
        print("Note: If running in WSL/headless mode, copy-paste the printed authorization URL into your browser.")
        sys.exit(1)

    # Fetch and list available devices
    print("\nFetching available Quantinuum devices...")
    try:
        devices = qnx.devices.get_all()
        print(f"Found {len(devices)} available devices/targets:\n")
        print(f"{'Device Name':<25} {'Category/Type':<35}")
        print("-" * 60)
        for dev in devices:
            name = str(dev.name) if hasattr(dev, "name") else str(dev)
            cat = str(dev.category) if hasattr(dev, "category") else "Quantinuum Target"
            print(f"{name:<25} {cat:<35}")
        print("\nReady for Helios-1SC (free emulator) and Helios-1E / Helios-1 execution!")
    except Exception as exc:
        print(f"Warning: Could not list devices ({exc})")

    print("==========================================================================")


if __name__ == "__main__":
    main()
