import ssl, urllib.request, re, json, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
CTX = ssl.create_default_context(); CTX.check_hostname=False; CTX.verify_mode=ssl.CERT_NONE
UA = {'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
BAD = ('domain.com','example.com','yourdomain','user@','email@','name@','sentry.io','wix.com','wixpress','godaddy','shopify.com','squarespace','cloudflare','klaviyo','.png','.jpg','.jpeg','.gif','.webp','.svg','.css','.js','noreply','no-reply','mystore.com')
NEW_STATES = {'CA':'california','WA':'washington','OR':'oregon','CO':'colorado','NC':'north carolina','TN':'tennessee','NV':'nevada'}
OLD_STATES = ['NY','IL','TX','FL','GA','NJ','OH','IN','MI','MO','VA','PA','MA','WI','MN','MD','CT','IA','KY','NE','KS','DC','NH','AZ']

def fetch(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=9, context=CTX) as r:
            return r.read(350000).decode('utf-8','ignore')
    except Exception:
        return ''

def check(d):
    for scheme in ('https://www.','https://'):
        html = fetch(scheme + d + '/')
        if html: break
    if not html: return {'domain': d, 'alive': False}
    low = html.lower()
    shopify = ('cdn/shop' in low) or ('shopify.theme' in low) or ('myshopify.com' in low) or ('shopifycdn' in low)
    woo = ('wp-content/plugins/woocommerce' in low) or ('woocommerce.js' in low) or ('woocommerce' in low and 'wp-content' in low)
    if not shopify and not woo:
        return {'domain': d, 'alive': True, 'platform': 'other'}
    emails = sorted({e.lower().strip('.>') for e in EMAIL_RE.findall(html)
                     if not any(b in e.lower() for b in BAD) and len(e) < 50})[:4]
    state = None
    m = re.search(r', (?:([A-Z]{2})) \d{5}', html)
    if m and m.group(1) in OLD_STATES:
        return {'domain': d, 'alive': True, 'platform': 'shopify' if shopify else 'woo', 'state': m.group(1), 'old': True, 'emails': emails}
    for ab, full in NEW_STATES.items():
        if re.search(r', ' + ab + r' \d{5}', html) or re.search(re.escape(full), low):
            state = ab; break
    return {'domain': d, 'alive': True, 'platform': 'shopify' if shopify else 'woo',
            'state': state, 'emails': emails}

domains = json.load(open('shopify_dir_domains.json')) + json.load(open('woo_dir_domains.json'))
domains = list(dict.fromkeys(domains))
start, end = int(sys.argv[1]), int(sys.argv[2])
chunk = domains[start:end]
print(f"chunk {start}:{end} = {len(chunk)} domains", flush=True)
results = []
done = 0
with ThreadPoolExecutor(max_workers=16) as ex:
    futs = {ex.submit(check, d): d for d in chunk}
    for f in as_completed(futs):
        try: results.append(f.result())
        except Exception: pass
        done += 1
        if done % 400 == 0:
            json.dump(results, open(f'verify_chunk_{start}.json','w'))
            n_state = sum(1 for r in results if r.get('state'))
            print(f"  {done}/{len(chunk)} | new-state hits: {n_state}", flush=True)
json.dump(results, open(f'verify_chunk_{start}.json','w'))
alive = sum(1 for r in results if r.get('alive'))
newstate = [r for r in results if r.get('state')]
withemail = [r for r in newstate if r.get('emails')]
print(f"alive {alive} | new-state US {len(newstate)} | with emails {len(withemail)}")
from collections import Counter
print("platforms:", Counter(r.get('platform') for r in results if r.get('alive')))
print("states:", Counter(r.get('state') for r in newstate))
