# Known issues

Status for 24.0-20261209. Reports with logs (`adb logcat -d`, time of the problem) are welcome as issues.

## 24.0-20261126 (fixed in 24.0-20261209)

- **Apps hang on their start screen for about 60 seconds** after Chrome's or WebView's native app zygote died
  (touch has no effect meanwhile).
- **Charging control lets the battery discharge** while the charger is connected instead of holding the limit.
- The factory speaker calibration is not applied.

## 24.0-20261125 (fixed in 24.0-20261126)

- **Sending and receiving files over Bluetooth does not work** (`bluetooth.profile.opp.enabled=false`, a LineageOS
  sm7325-common change that was fixed upstream on 2026-11-21).
- **`recovery.img` inside the OTA zip is signed with test keys.** The zip does not flash it and the in-app update
  is not affected. Do not extract it from the zip: use the separate `recovery.img` asset of the release, otherwise
  the recovery rejects the signed release zips ("failed to verify whole-file signature").

## Apps

- **Banking and other apps with Play Integrity** may refuse to work: the bootloader is unlocked, so the device
  never passes "device integrity". With the microg variant, enable Google SafetyNet in microG Settings first.
  Tested and working on the microg variant: PayPal, Trade Republic (login).
- **Aurora Store 4.8.4 crashes about 2 s after start** (home feed contains an app twice). Upstream issue:
  https://gitlab.com/AuroraOSS/AuroraStore/-/work_items/1611. Workaround: tap "Search" right after start.
- **Aurora Store shows "Installing" forever** for an app that is not installed. With the microG installer Aurora gets
  no result back, so a failed installation stays in that state. Fix: Aurora -> Downloads, delete the entry, install again.
- **microG**: push notifications need Google device registration and Cloud Messaging (both off by default).
  Some Google features (e.g. ML Kit modules that are downloaded by Play services) may be missing.

## System

- **Colors look washed out after turning the screen on**, for about 20 s up to minutes; turning the screen off
  and on again fixes it. 24.0-20261209 contains the fix for the most likely cause (the panel got no hardware reset
  when waking with double-tap-to-wake enabled); under observation until it has not come back for a while.
- **SystemUI restarts** occasionally in desktop mode or when opening Recents (WM Shell exceptions in framework
  code, not device specific). Observed twice on one day; under observation.
- **`factory.ssc` tombstones** (`SIGABRT`) appear in the logs from time to time. It is a closed-source Samsung
  sensor calibration service; sensors keep working. Harmless.
- **Thermal HAL tombstones** (`vendor.samsung.hardware.thermal@1.0-service`, `SIGABRT` "Failed HIDL return status
  not checked") appear occasionally; seen so far during long load tests. It is a closed-source Samsung service; no
  throttling or app crashes were observed with it.
- dmesg: `sysfs: cannot create duplicate filename '//wifi'` at boot. Harmless.
- **Updates never replace the recovery**, and the Updater option **"Update recovery" does nothing**. The ZIP only
  flashes boot, dtbo and vendor_boot (as on other LineageOS devices without A/B slots), and the service behind the
  option no longer exists in Android 17. If your recovery still shows an older version (e.g. 23.2), flash
  `recovery-<variant>.img` by hand, see INSTALL.md section 1, steps 2-3.

## Security notes

- Unlocked bootloader and disabled verified boot (`vbmeta` flags 3), as with every build for this tablet. Anyone
  with physical access can flash other software. Use a screen lock; data is encrypted (FBE).
- Vendor security patch level stays at **2025-06-01**: T733XXS9DYF1 is the last Samsung firmware, Samsung
  delivers no newer blobs. Android framework patches follow LineageOS monthly.
- Samsung camera driver security fixes from newer stock kernels are **not** ported to this kernel yet. The
  affected driver is only reachable through the camera HAL (no direct app access).
- `adb root` is available after enabling Developer options -> Rooted debugging (LineageOS default). Leave it off.
