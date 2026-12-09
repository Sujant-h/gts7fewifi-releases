# Changelog

Unofficial LineageOS 24.0 (Android 17) for the Samsung Galaxy Tab S7 FE Wi-Fi (SM-T733, `gts7fewifi`).

Release tags follow `24.0-YYYYMMDD` (build date, same as `ro.lineage.version`). One release per month after
syncing LineageOS; both variants of a release are built from the same sources and signed with the same keys.

## 24.0-20261209

Monthly release. Base: LineageOS 24.0 as of 2026-12-08, **Android security patch level 2026-12-01**, vendor patch
level 2025-06-01 (firmware T733XXS9DYF1). Installs over 24.0-20261126 through the Updater, data is kept (same keys,
same partition layout and encryption settings, checked by comparing both OTA packages).

### Highlights

- **Smoother UI with Android performance hints (ADPF)**: the kernel accepts `SCHED_FLAG_KEEP_PARAMS` (backport), the
  power HAL may set uclamp values, and HWUI and SurfaceFlinger send performance hints. Measured on this tablet:
  23 % fewer janky frames overall, 40 % fewer on the home screen, 18 % fewer when switching apps, same temperature
  and CPU time.
- **Apps no longer hang for 60 seconds at start** after Chrome's or WebView's native app zygote died: LineageOS
  `system/zygote` fix plus two framework fixes (stop waiting for a dead child zygote; isolated UID allocation without
  a crash, from Evolution X via crDroid).
- **Display wake with double-tap-to-wake**: the panel now gets a real hardware reset when the tablet wakes from the
  touch gesture mode (the touch driver released, and the display driver tracked, the shared panel reset line). Without
  it the panel could keep a bad state; on FocalTech tablets this showed as washed-out colors after turning the screen
  on. The FocalTech and Himax touch drivers and the display driver also got resume fixes (below).
- **microg**: microG 0.3.18.252432 and F-Droid 2.0.3. The F-Droid Privileged Extension is no longer included: F-Droid
  2.0 installs apps through the Android package installer. Allow F-Droid to install unknown apps once; apps that the
  extension installed ask for confirmation on their next update.

### Performance

- HWUI keeps its in-memory shader cache after `trimMemory` (AOSP change 4148115) instead of recompiling shaders.
- Faster notification shade (Compose `remember` in SystemUI, from crDroid).

### Fixes

- FocalTech touch: an incomplete display resume is retried (only the failed report transfer), a stale palm flag no
  longer blocks the next touch, invalid events and failed SPI reads are discarded.
- Himax touch: gesture wake resources are balanced, bus read errors reach the recovery path, resume is verified and
  retried, gesture setting changes during suspend are deferred.
- Display: a failed panel power-on rolls back cleanly. Wacom: the resume wake timeout uses milliseconds; incomplete
  pen packets are rejected.
- The speakers now use their factory calibration: the audio HAL was not allowed to write the values (SELinux label
  of the amplifier calibration nodes).
- Charging limit (Settings -> Battery -> Charging control) now holds the battery at the limit while the charger stays
  connected, instead of charging and discharging in cycles.
- Samsung's sensor service `factory.ssc` no longer crashes several times a day: the kernel no longer sends it a
  charging status message it does not handle.
- `/data` uses f2fs `fsync_mode=posix` instead of `nobarrier` (safer on sudden power loss).
- Taskbar stays visible when the navigation hint is disabled (LineageOS).
- Kernel: 33 fixes from LineageOS `android_kernel_qcom_sm8350` (November 2026), mostly security: af_unix, fuse-bpf,
  posix-cpu-timers, IPv4, tun, netfilter, tipc, crypto, QSEECOM, Adreno (kgsl), Wi-Fi (icnss2), UFS, rmnet and audio
  listen sessions. Two camera fixes do not apply to Samsung's camera driver and were left out.

### Features

- 30 media volume steps instead of 15.
- Optional three-finger swipe down gesture, e.g. for a screenshot (off by default; Settings -> System -> Buttons ->
  Multi-finger gestures).
- Letterboxed apps can be moved horizontally (double-tap), and the aspect ratio can be chosen per app
  (Settings -> Apps -> app -> Aspect ratio).

### Maintenance

- Kernel log buffer 4 MiB; periodic battery, thermal and amplifier log lines demoted to debug; TV tuner drivers
  disabled (no tuner in this tablet).
- Wi-Fi relies on early module loading; removed late WLAN probes, the RMNET boot fallback, duplicate audio module
  loading and a second sensor HAL configuration.
- The legacy recovery installer is no longer included: the update does not overwrite the recovery. The recovery of
  24.0-20261126 verifies this and later releases (same keys); a newer `recovery-<variant>.img` is attached for new
  installations.
- Recovery skips caching a sideload block if allocating its optional cache copy fails.
- **microg**: the build checks every downloaded microG and F-Droid APK against a pinned version, signing certificate
  and file hash.
- Changes to LineageOS projects without a fork (framework, recovery, build, lineage-sdk, LineageParts, partner_gms) are
  published as patches in [`patches/24.0-20261209/`](patches/24.0-20261209/); the pinned manifest names the commit
  they apply to.

## 24.0-20261126

Bug fix release. Base: LineageOS 24.0 as of 2026-11-26, Android security patch level 2026-11-01, vendor patch
level 2025-06-01. Installs over 24.0-20261125 through the Updater, data is kept.

- **Bluetooth file transfer works again** (OPP was disabled in the common tree; LineageOS fixed it upstream).
- Media volume on the lowest steps is no longer too loud (SoundBooster removed, as in LineageOS upstream).
- Super partition size set to the real size of this tablet (8325693440 bytes instead of the Galaxy A52s value).
  Prevents a future, larger OTA from failing halfway; no visible change now.
- The OTA zip now contains the release-signed `recovery.img`.
- Kernel: no longer writes a network statistics line to the kernel log every second.
- No longer declares pro audio support (`android.hardware.audio.pro`), which the stock firmware does not declare.
- Removed One UI-only init setup (freezer, cpusets) that nothing in LineageOS uses.

## 24.0-20261125 (first public release)

Base: LineageOS 24.0 as of 2026-11-13, Android security patch level 2026-11-01, vendor patch level 2025-06-01
(firmware T733XXS9DYF1, the last Samsung firmware for this model).

### Builds and signing

- Two variants from identical sources:
  - **microg**: microG and F-Droid preinstalled, signature spoofing for microG only.
  - **vanilla**: no Google or microG components; flash GApps yourself.
- Signed with private release keys.
- `ro.debuggable=0`, USB debugging needs authorization; `adb root` only via Developer options -> Rooted debugging.

### Changes

Device tree (`android_device_samsung_gts7fewifi`, based on the bring-up tree by Bush-cat):

- Fixed partition sizes (recovery, vendor_boot).
- Memory tuning for 4 GB RAM (Dalvik heap, lmkd, multi-gen LRU): fewer app reloads.
- Smoother scrolling (touch boost).
- Bluetooth: reported as tablet, phone profiles disabled.
- Security keys (e.g. YubiKey) work for passkeys in browsers.
- Privacy: hardware serial numbers hidden from apps.
- Wi-Fi: randomized MAC address on open networks.
- OTA updates through the LineageOS Updater.

Common tree (`android_device_samsung_sm7325-common`):

- Pending LineageOS changes for this tablet applied.
- zram increased to 75 % of RAM.

Kernel (`android_kernel_samsung_sm7325`, Linux 5.4):

- Updated to Linux 5.4.305.
- Updated Qualcomm drivers.
- Fixed Wi-Fi crash when switching the hotspot band.
- Fixed apps with tamper checks crashing at start (e.g. PayPal).
- Touchscreen: improved palm rejection.

Vendor files (private repository, built into the images):

- Dolby Atmos: steadier loudness for speech in the Smart and Voice profiles.
