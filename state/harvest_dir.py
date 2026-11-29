import ssl, urllib.request, re, json, time
from concurrent.futures import ThreadPoolExecutor, as_completed
CTX = ssl.create_default_context(); CTX.check_hostname=False; CTX.verify_mode=ssl.CERT_NONE
UA = {'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        return r.read(900000).decode('utf-8','ignore')

# --- WooCommerce structure
try:
    h = get("https://www.eachspy.com/woocommerce/stores/")
    wpages = sorted(set(re.findall(r'href="(/woocommerce/[^"]+)"', h)))
    print("woo pages on dir home:", len(wpages), wpages[:12])
    json.dump(wpages, open('woo_pages.json','w'))
except Exception as e:
    print("woo home fail:", e)
    wpages = []

# --- Shopify: fetch all 400 category pages, extract domains
cats = json.load(open('eachspy_cats.json'))["shopify"]
DOM_RE = re.compile(r'>((?:[a-z0-9-]+\.)+[a-z]{2,})<')
SKIP = ('eachspy.com','google.com','apple.com','microsoft.com','facebook.com','instagram.com','youtube.com','twitter.com','tiktok.com','cloudflare.com','shopify.com','wordpress.org','woocommerce.com','amazon.com')
def page_doms(path):
    try:
        h = get("https://www.eachspy.com" + path)
    except Exception:
        return path, set()
    doms = set()
    for d in DOM_RE.findall(h):
        d = d.lower().lstrip('.')
        if d in SKIP or d.endswith('eachspy.com') or len(d) > 40: continue
        if d.endswith(('.png','.jpg','.svg','.css','.js','.webp','.json')): continue
        doms.add(d)
    return path, doms

shop_doms = set()
with ThreadPoolExecutor(max_workers=12) as ex:
    futs = [ex.submit(page_doms, c) for c in cats]
    for i, f in enumerate(as_completed(futs)):
        path, doms = f.result()
        shop_doms |= doms
        if (i+1) % 100 == 0: print(f"  {i+1}/{len(cats)} cats, {len(shop_doms)} domains", flush=True)

print("TOTAL shopify directory domains:", len(shop_doms))
json.dump(sorted(shop_doms), open('shopify_dir_domains.json','w'))
