#!/usr/bin/env python3
"""Build the Nico Lead Machine Android APK.

Injects the verbatim signature card into app.js, assembles the WebView
assets, then runs the aapt2/javac/d8/zipalign/apksigner chain.
Requires JDK at /tmp/jdk and build-tools + platform android.jar as laid
out by the bootstrap (see HANDOVER app section).
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "app", "src")
APK = "/tmp/apk"
JDK = "/tmp/jdk"
BT = "/tmp/androidsdk/android-14"
PLAT = "/tmp/androidsdk/android-34/android.jar"
OUT = os.path.join(ROOT, "app", "nico-lead-machine-v1.1.apk")

ENV = dict(os.environ)
ENV["JAVA_HOME"] = JDK
ENV["PATH"] = f"{JDK}/bin:{BT}:{ENV.get('PATH','')}"


def run(cmd, **kw):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, env=ENV, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-4000:])
        print(r.stderr[-4000:], file=sys.stderr)
        sys.exit(f"FAILED: {cmd[0]}")
    return r


def main():
    sig = open(os.path.join(ROOT, "tools", "signature_nico.html"), encoding="utf-8").read().strip()
    js = open(os.path.join(SRC, "app.js"), encoding="utf-8").read()
    if "__SIGNATURE_CARD__" in js:
        js = js.replace("__SIGNATURE_CARD__", json.dumps(sig)[1:-1])
    elif json.dumps(sig)[1:-1] not in js:
        sys.exit("signature card not found in app.js")
    open(os.path.join(SRC, "app.js"), "w", encoding="utf-8").write(js)

    os.makedirs(f"{APK}/assets/icons", exist_ok=True)
    shutil.copy(f"{SRC}/index.html", f"{APK}/assets/index.html")
    shutil.copy(f"{SRC}/app.js", f"{APK}/assets/app.js")
    shutil.copy(f"{SRC}/manifest.webmanifest", f"{APK}/assets/manifest.webmanifest")
    for f in os.listdir(f"{SRC}/icons"):
        shutil.copy(f"{SRC}/icons/{f}", f"{APK}/assets/icons/{f}")

    run(["aapt2", "compile", "--dir", f"{APK}/res", "-o", f"{APK}/res.zip"])
    run(["aapt2", "link", "-o", f"{APK}/unsigned.apk", "-I", PLAT,
         "--manifest", f"{APK}/AndroidManifest.xml",
         "--java", f"{APK}/gen", "--auto-add-overlay",
         "--version-code", "2", "--version-name", "1.1",
         "--min-sdk-version", "24", "--target-sdk-version", "34", f"{APK}/res.zip"])
    run(["javac", "-source", "17", "-target", "17", "-classpath", PLAT,
         "-d", f"{APK}/classes", f"{APK}/gen/com/nico/leadmachine/R.java",
         f"{APK}/java/com/nico/leadmachine/MainActivity.java"])
    os.makedirs(f"{APK}/dex", exist_ok=True)
    run(["jar", "cf", f"{APK}/classes.jar", "-C", f"{APK}/classes", "."])
    run(["d8", "--lib", PLAT, "--release", "--output", f"{APK}/dex",
         f"{APK}/classes.jar"])

    import zipfile
    with zipfile.ZipFile(f"{APK}/unsigned.apk") as src, \
         zipfile.ZipFile(f"{APK}/packed.apk", "w") as out:
        for info in src.infolist():
            zi = zipfile.ZipInfo(info.filename, date_time=(2026, 11, 30, 0, 0, 0))
            zi.compress_type = info.compress_type
            out.writestr(zi, src.read(info.filename))
        zi = zipfile.ZipInfo("classes.dex", date_time=(2026, 11, 30, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        out.writestr(zi, open(f"{APK}/dex/classes.dex", "rb").read())
        for root, _, files in os.walk(f"{APK}/assets"):
            for f in files:
                p = os.path.join(root, f)
                zi = zipfile.ZipInfo(os.path.relpath(p, APK), date_time=(2026, 11, 30, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(zi, open(p, "rb").read())

    run(["zipalign", "-f", "4", f"{APK}/packed.apk", f"{APK}/aligned.apk"])
    if not os.path.exists(f"{APK}/debug.keystore"):
        run(["keytool", "-genkeypair", "-v", "-keystore", f"{APK}/debug.keystore",
             "-alias", "androiddebugkey", "-keyalg", "RSA", "-keysize", "2048",
             "-validity", "10000", "-storepass", "android", "-keypass", "android",
             "-dname", "CN=Android Debug,O=Android,C=US"])
    run(["apksigner", "sign", "--ks", f"{APK}/debug.keystore",
         "--ks-pass", "pass:android", "--out", OUT, f"{APK}/aligned.apk"])
    run(["apksigner", "verify", "--print-certs", OUT])
    print("OK", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
