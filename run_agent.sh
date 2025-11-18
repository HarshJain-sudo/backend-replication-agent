#!/bin/bash
# Backend Replication Agent - Convenient Runner Script

# Get the directory where the script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Activate virtual environment
source "$SCRIPT_DIR/venv/bin/activate"

# Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:${SCRIPT_DIR}"

# Run the agent with all arguments passed to this script
python3 "$SCRIPT_DIR/agent/runner.py" "$@"

