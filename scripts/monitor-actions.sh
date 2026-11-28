#!/usr/bin/env bash
# English Practice GitHub Actions Monitor

REPO="thirza258/english-practice"
API_URL="https://api.github.com/repos/${REPO}/actions"

echo "=================================================="
echo " GitHub Actions Monitor: ${REPO}"
echo "=================================================="

# Check if GH_TOKEN is provided or if gh is authenticated
if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    echo "Using GitHub CLI (gh)..."
    gh run list --repo "$REPO" --limit 5
    exit 0
fi

# Fallback to public GitHub REST API
echo "Fetching recent workflow runs..."
LATEST_RUN=$(curl -s -H "User-Agent: monitor" "${API_URL}/runs" | python3 -c '
import sys, json
data = json.load(sys.stdin)
runs = data.get("workflow_runs", [])
if not runs:
    print("No runs found.")
    sys.exit(0)

print("%-14s %-22s %-12s %-12s %-12s %-8s" % ("ID", "WORKFLOW", "STATUS", "CONCLUSION", "BRANCH/TAG", "COMMIT"))
print("-" * 84)
for r in runs[:6]:
    commit = (r.get("head_commit") or {}).get("id", "")[:7]
    conclusion = str(r.get("conclusion") or "running")
    name = str(r.get("name", ""))[:20]
    status = str(r.get("status", ""))
    branch = str(r.get("head_branch"))
    rid = str(r.get("id"))
    print(f"{rid:<14} {name:<22} {status:<12} {conclusion:<12} {branch:<12} {commit:<8}")
')
echo "$LATEST_RUN"

# Monitor latest run if requested or in progress
if [ "$1" = "--watch" ] || [ "$1" = "-w" ]; then
    RUN_ID=$(curl -s -H "User-Agent: monitor" "${API_URL}/runs" | python3 -c '
import sys, json
data = json.load(sys.stdin)
runs = data.get("workflow_runs", [])
if runs:
    print(runs[0].get("id"))
')
    if [ -n "$RUN_ID" ]; then
        echo ""
        echo "Watching run ${RUN_ID}..."
        while true; do
            STATUS_INFO=$(curl -s -H "User-Agent: monitor" "${API_URL}/runs/${RUN_ID}" | python3 -c '
import sys, json
r = json.load(sys.stdin)
status = r.get("status")
conclusion = r.get("conclusion")
print(f"Status: {status} | Conclusion: {conclusion}")
')
            echo -ne "\r${STATUS_INFO}    "
            if echo "$STATUS_INFO" | grep -q "completed"; then
                echo ""
                echo "Run ${RUN_ID} finished."
                break
            fi
            sleep 5
        done
    fi
fi
