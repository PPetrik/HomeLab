"""Two fixed synthetic clients. Each input line requests a single, bounded cycle."""
import hashlib
import http.client
import json
import sys

OPERATIONS = {"preview": ("control", "protected"), "verify": ("verify",)}
EXPECTED = hashlib.sha256(b"Synthetic protected data\n").hexdigest()


def request(op):
    conn = http.client.HTTPConnection("frontend", 80, timeout=4)
    try:
        conn.request("GET", "/api/" + op)
        response = conn.getresponse()
        body = json.loads(response.read(4096))
        status = response.status
    finally:
        conn.close()

    valid = {200: "allowed", 403: "denied", 500: "error"}.get(status)
    if not valid or body.get("status") != valid:
        raise ValueError("Invalid response for " + op)
    if status == 200:
        if op == "verify":
            if body.get("sha256") != EXPECTED:
                raise ValueError("Invalid digest")
        elif body.get("message") != "Synthetic " + op + " data":
            raise ValueError("Incorrect synthetic content")
    return status


def main(role):
    # The host owns the clock. No autonomous traffic after the command pipe closes.
    for line in sys.stdin:
        if line.strip() != "tick":
            raise ValueError("Expected tick")
        print(json.dumps({op: request(op) for op in OPERATIONS[role]}), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in OPERATIONS:
        sys.exit("usage: python traffic.py preview|verify")
    main(sys.argv[1])
