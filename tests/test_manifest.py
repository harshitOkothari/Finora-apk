"""Finora must never look like a banking trojan. Banking apps (YONO SBI and others) warn about apps that can watch the screen or draw over them.
This fails if the manifest ever asks for those powers:  python tests/test_manifest.py"""
import glob, os, re, sys, xml.dom.minidom
M = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "android", "app", "src", "main", "AndroidManifest.xml")).read()
perms = set(re.findall(r'uses-permission android:name="android\.permission\.(\w+)"', M))
FORBIDDEN = {"BIND_ACCESSIBILITY_SERVICE": "accessibility (banking apps flag it)", "SYSTEM_ALERT_WINDOW": "draw over other apps (banking apps flag it)",
             "INTERNET": "no network at all", "BIND_NOTIFICATION_LISTENER_SERVICE": "reading other apps' notifications",
             "BIND_DEVICE_ADMIN": "device admin", "QUERY_ALL_PACKAGES": "listing your apps", "REQUEST_INSTALL_PACKAGES": "installing apps",
             "CAPTURE_VIDEO_OUTPUT": "screen capture", "MANAGE_EXTERNAL_STORAGE": "all files access", "RECORD_AUDIO": "microphone", "CAMERA": "camera", "ACCESS_FINE_LOCATION": "location"}
bad = [f"{p}: {why}" for p, why in FORBIDDEN.items() if p in perms]
bad += ["an accessibility service is declared" for _ in [0] if "android.accessibilityservice.AccessibilityService" in M]
bad += ["a notification listener is declared" for _ in [0] if "android.service.notification.NotificationListenerService" in M]
bad += ["a VPN or media-projection service is declared" for _ in [0] if re.search(r"BIND_VPN_SERVICE|mediaProjection", M)]
assert "READ_CONTACTS" in perms and "READ_SMS" in perms and "ScanActivity" in M, "READ_SMS exists only for the optional Samsung routine scan"
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "android", "app", "src", "main")
for f in [os.path.join(base, "AndroidManifest.xml")] + glob.glob(os.path.join(base, "res", "**", "*.xml"), recursive=True):
    try:
        xml.dom.minidom.parse(f)                      # catches duplicate attributes, unclosed tags and so on
    except Exception as e:
        bad.append(f"{os.path.relpath(f, base)} is not valid XML: {e}")
for p in sorted(perms): print("allowed:", p)
print("FAIL\n" + "\n".join(bad) if bad else "\nOK   no accessibility, overlay, screen-capture or internet powers (READ_SMS is only for the optional routine scan)\nALL GOOD"); sys.exit(1 if bad else 0)
