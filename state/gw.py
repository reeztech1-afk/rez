"""Mistral connector gateway helper: call Apify MCP tools via REST."""
import json, time, urllib.request, ssl

KEY = open("/workspace/leadgen/.hfkey").read().strip()
CONN = "apify_b55e"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

def call(tool, arguments, cred="default", timeout=120, retries=3):
    url = f"https://api.mistral.ai/v1/connectors/{CONN}/tools/{tool}/call"
    body = json.dumps({"credentialsName": cred, "arguments": arguments}).encode()
    req = urllib.request.Request(url, data=body, method="POST",
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    for attempt in range(retries):
        try:
            r = urllib.request.urlopen(req, timeout=timeout, context=CTX)
            text = r.read().decode()
            try:
                outer = json.loads(text)
                inner = outer.get("content", [{}])
                if inner and isinstance(inner, list) and inner[0].get("type") == "text":
                    t = inner[0]["text"]
                    try:
                        return json.JSONDecoder().raw_decode(t)[0]
                    except Exception:
                        return t
                return outer
            except Exception:
                return text
        except urllib.error.HTTPError as e:
            err = e.read().decode()[:400]
            if e.code == 429 and attempt < retries - 1:
                print(f"  429, waiting 30s (attempt {attempt+1})"); time.sleep(30); continue
            return {"HTTP_ERROR": e.code, "body": err}
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(10); continue
            return {"ERROR": str(e)}

def list_tools(cred="default"):
    url = f"https://api.mistral.ai/v1/connectors/{CONN}/tools"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}"})
    try:
        r = urllib.request.urlopen(req, timeout=30, context=CTX)
        return json.loads(r.read().decode())
    except Exception as e:
        return {"ERROR": str(e)}

if __name__ == "__main__":
    import sys
    tool = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    cred = sys.argv[3] if len(sys.argv) > 3 else "default"
    print(json.dumps(call(tool, args, cred), indent=1)[:3000])
