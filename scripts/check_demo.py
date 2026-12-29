"""Check the running AskLedger demo using only the Python standard library."""

import json
from http.client import HTTPConnection


def request(path, question=None, expected=200):
    connection = HTTPConnection("127.0.0.1", 8000, timeout=5)
    try:
        if question is None:
            connection.request("GET", path)
        else:
            body = json.dumps({"question": question})
            connection.request("POST", path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        print("GET" if question is None else "POST", path, response.status)
        if response.status != expected:
            raise SystemExit(f"Expected HTTP {expected}")
        return json.load(response)
    finally:
        connection.close()


def main():
    if request("/health") != {"status": "ok", "as_of": "2026-12-28"}:
        raise SystemExit("Unexpected snapshot")
    if len(request("/schema")["tables"]) != 5:
        raise SystemExit("Expected five synthetic tables")
    examples = request("/examples")
    if examples["mode"] != "demo" or len(examples["questions"]) != 20:
        raise SystemExit("Expected the 20-question offline demo")
    question = "What is the total unpaid invoice amount by currency?"
    print(question)
    answer = request("/ask", question)
    rows = [["CAD", 9283.74], ["EUR", 13125.98], ["USD", 10297.15]]
    if answer["mode"] != "demo" or answer["rows"] != rows or not answer["sql"].endswith("LIMIT 100"):
        raise SystemExit("Unexpected demo response")
    print(answer["mode"], answer["sql"], answer["rows"], sep="\n")
    rejection = request("/ask", examples["guardrail_example"], expected=422)
    if rejection["detail"]["code"] != "query_rejected":
        raise SystemExit("Expected a guardrail rejection")
    print(rejection["detail"])
    if request("/ask", question) != answer:
        raise SystemExit("The same question changed after the rejection")
    print("PASS demo, guardrail and recovery")


if __name__ == "__main__":
    main()
