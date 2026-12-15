#!/usr/bin/env bash
# =====================================================================
# Member 3 run script — ECU calibration + hot-calibration demo.
#
# Works with:
#   * XCPlite hello_xcp  — virtual XCP-on-Ethernet ECU (calibration writes)
#   * EcuBus-Pro simulate — CAN traffic source for read-only observation
#
# SAFETY: No live ECU write happens unless you explicitly pass --authorize
# and the target ECU reports calibration support. Default is offline-safe.
# =====================================================================
set -euo pipefail

ELYNDRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ELYNDRA_DIR"

PYTHON="can_env/bin/python"

AUTHORIZE=0
RUN_XCP=0
RUN_OBSERVE=0
BUILD_XCP=0
HOST="localhost"
PORT="5555"
CAN_CHANNEL="vcan0"

usage() {
  cat <<EOF
Usage: $0 [options]

Options:
  --build-xcp       Build XCPlite hello_xcp example before running
  --run-xcp         Connect to XCPlite hello_xcp (default port $HOST:$PORT)
  --host HOST       XCP server host (default: $HOST)
  --port PORT       XCP server port (default: $PORT)
  --observe-can     Observe CAN bus read-only via SocketCAN ($CAN_CHANNEL)
  --authorize       Allow Member 3 calibration write path (DANGER: live write)
  --help            Show this help

Examples:
  # Offline-only self-check (safe, no hardware):
  $0

  # Build + connect to XCPlite virtual ECU (no write):
  $0 --build-xcp --run-xcp

  # Full demo against XCPlite with authorization granted:
  $0 --build-xcp --run-xcp --authorize

  # Observe EcuBus-Pro CAN traffic on vcan0 (read-only):
  sudo ip link add vcan0 type vcan && sudo ip link set vcan0 up
  $0 --observe-can
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-xcp) BUILD_XCP=1 ; shift ;;
    --run-xcp)   RUN_XCP=1 ; shift ;;
    --host)      HOST="$2" ; shift 2 ;;
    --port)      PORT="$2" ; shift 2 ;;
    --observe-can) RUN_OBSERVE=1 ; shift ;;
    --authorize) AUTHORIZE=1 ; shift ;;
    --help)      usage ; exit 0 ;;
    *) echo "Unknown option: $1" ; usage ; exit 1 ;;
  esac
done

echo "=== Member 3: Elyndra ECU Calibration ==="
echo "Directory: $ELYNDRA_DIR"
echo "Python:    $PYTHON"

# ------------------------------------------------------------------
# 1. Build XCPlite hello_xcp (virtual XCP ECU) if requested
# ------------------------------------------------------------------
if [[ $BUILD_XCP -eq 1 ]]; then
  echo ""
  echo "--- Building XCPlite hello_xcp ---"
  cd "$ELYNDRA_DIR/XCPlite"
  ./build.sh examples || { echo "XCPlite build failed"; exit 1; }
  cd "$ELYNDRA_DIR"
  echo "XCPlite build complete."
fi

# ------------------------------------------------------------------
# 2. Run the Python demo
# ------------------------------------------------------------------
echo ""
echo "--- Running Member 3 demo ---"
DEMO_ARGS=()
if [[ $RUN_XCP -eq 1 ]]; then
  DEMO_ARGS+=(--run-xcp --host "$HOST" --port "$PORT")
fi
if [[ $RUN_OBSERVE -eq 1 ]]; then
  DEMO_ARGS+=(--observe-can --can-channel "$CAN_CHANNEL")
fi
if [[ $AUTHORIZE -eq 1 ]]; then
  DEMO_ARGS+=(--authorize)
fi

"$PYTHON" demo.py "${DEMO_ARGS[@]}"
