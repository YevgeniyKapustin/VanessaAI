"""Ask the running gateway to restart once every turn has ended.

This is the restart Hermes itself uses before an update: it waits for the
turns in progress (yours included), then exits for systemd to start it again.

Usage: restart_when_idle.py <hermes-agent dir> <hermes home>
"""

import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])

from gateway.control_socket import query_gateway_control

answer = query_gateway_control(Path(sys.argv[2]), "pause-for-update")
sys.exit(0 if answer and answer.get("pausing") else 1)
