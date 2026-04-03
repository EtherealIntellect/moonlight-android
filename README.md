# EtherealIntellect's Fork — DEVICE Composition & Front Buffer Rendering

This fork adds experimental low-latency display paths that bypass Android's triple-buffered SurfaceFlinger pipeline. Based on [derflacco's Artemide fork](https://github.com/derflacco/moonlight-android/tree/Artemide_Experimental_Async).

## What's New

### Path B: HardwareBuffer FBO + SurfaceControl (Mali/MediaTek, API 33+)
Renders decoded video into a `HardwareBuffer`-backed FBO via a JNI/EGLImage bridge, then submits directly via `SurfaceControl.Transaction.setBuffer()`. When the HWC assigns a hardware overlay plane (DEVICE composition), this **bypasses the triple-buffered framebuffer pipeline entirely**.

- **50th percentile display latency: 10ms** (down from 32ms)
- Tested on: Deutsche Telekom T Phone (MT6833 / Mali-G57 MC2 / Android 14)

### Path A: EGL Single-Buffer Front Buffer (Adreno)
Uses `EGL_KHR_mutable_render_buffer` to switch to `EGL_SINGLE_BUFFER` mode, bypassing the compositor entirely. Auto-detected on Adreno GPUs.

- **198ms human benchmark** (down from 240ms)
- Tested on: Xiaomi Mi 5s Plus (SD821 / Adreno 530 / Android 8)

### Setup for Path B (Mali/MediaTek)
1. Enable **Front Buffer Rendering** in settings
2. Set app orientation to **Portrait**
3. Set video scaling to **Fill** (not Fit)
4. Hold the phone in landscape — video content is rotated in GL

Portrait + Fill avoids ROT_90 and SCALE transforms that force CLIENT (GPU) composition on MediaTek's HWC.

### Technical Details

```
Normal pipeline:
  MediaCodec → Surface → BufferQueue (3 deep) → SF GPU composite → framebuffer (3 deep) → display
  Latency: ~33ms

Path B (this fork):
  MediaCodec → SurfaceTexture → GL blit → HardwareBuffer FBO → SurfaceControl.Transaction → HWC overlay → display
  Latency: ~10ms

Path A (this fork, Adreno only):
  MediaCodec → SurfaceTexture → GL blit → EGL single-buffer front buffer → display scans out directly
  Latency: ~0ms compositor overhead
```

See [readme_addon.txt](readme_addon.txt) for the full implementation guide with all the gotchas.

### Verify with ADB
```bash
# Check composition type (DEVICE = working, CLIENT = fallback)
adb shell dumpsys SurfaceFlinger | grep "moonlight-frontbuf" -A 2

# Measure latency
adb shell dumpsys gfxinfo com.limelight.perf.custom | grep percentile
```

---

# Artemis Android

Previously named Moonlight Noir

An open source client for [Apollo](https://github.com/ClassicOldSong/Apollo)/[Sunshine](https://github.com/LizardByte/Sunshine).

Artemis Android will allow you to stream your collection of games from your Windows PC to your Android device,
whether in your own home or over the internet.

Artemis is currently the best fork of Moonlight with loads of optimizations for office usage.

A more seamless experience with virtual display will be Artemis paired with [Apollo](https://github.com/ClassicOldSong/Apollo).

# Features

If you switch back to the main stream version, you'll be missing the following awesome features which are very unlikely to be added there:

1. Custom virtual buttons with import and export support.
2. [Custom resolutions](https://github.com/moonlight-stream/moonlight-android/pull/1349).
3. Custom bitrates.
4. [Multiple mouse mode switching](https://github.com/moonlight-stream/moonlight-android/pull/1304) (normal mouse, [multi-touch](https://github.com/moonlight-stream/moonlight-android/pull/1364), touchpad, disabled, local cursor mode).
5. Optimized virtual gamepad skins and free joystick.
6. External monitor mode.
7. Joycon D-pad support.
8. Simplified performance information display.
9. [Game back menu](https://github.com/moonlight-stream/moonlight-android/pull/1171).
10. Custom shortcut commands.
11. Easy soft keyboard switching.
12. Portrait mode.
13. Display on top mode, useful for foldable phones.
14. [Virtual touchpad space and sensitivity adjustment](https://github.com/moonlight-stream/moonlight-android/issues/1348#issuecomment-2236344729) for playing right-click view games, such as Warcraft.
15. Force use device's own vibration motor (in case your gamepad's vibration is not effective).
16. Gamepad debugging page to view gamepad vibration and gyroscope information, as well as Android kernel version information.
17. Trackpad tap/scrolling support
18. Natural track pad mode with touch screen
19. Non-QWERTY keyboard layout support
20. Quick Meta key with physical BACK button
21. Frame rate lock fix for some devices
22. Video scale mode: Fit/Fill/Stretch
23. View pan/zoom support
24. Rotate screen in-game
25. Add option to quit app directly
26. Samsung DeX scrolling support
27. Proper click/scroll/right-click for trackpad on generic Android tablet when using local cursor
28. Virtual Display integration with [Apollo](https://github.com/ClassicOldSong/Apollo)
29. Server Command integration with [Apollo](https://github.com/ClassicOldSong/Apollo)
30. Clipboard sync (requires Apollo)
31. SBS 3D for external Displays (Using AI MiDaS v2 Lite)

# Disclaimer

This is the `go away` version of Moonlight Android.

I got kicked from Moonlight and Sunshine's Discord server literally for helping people out.

This is what I got for finding a bug, opened an issue, getting no response, troubleshoot myself, fixed the issue myself, shared it by PR to the main repo hoping my efforts can help someone else during the maintainance gap.

Yes, I'm going away. Fixes and improvements on this fork are not necessarily be merged to the main repo either. I have also started [a fork of Sunshine called Apollo](https://github.com/ClassicOldSong/Apollo) and will add useful features that will never get merged by the main repo shortly. [Apollo](https://github.com/ClassicOldSong/Apollo) and [Moonlight Noir](https://github.com/ClassicOldSong/moonlight-android) will no longer be compatible with OG Sunshine and OG Moonlight eventually, but they'll work even better with much more carefully designed features.

The main repo had stayed silent for 5 months, with nobody actually responding to issues, and people are getting totally no help besides the limited FAQ in their Discord server. I tried to answer issues and questions, solve problems within my ablilty but I got kicked out just for helping others.

**PRs for feature improvements are welcomed here unlike the main repo, your ideas are more likely to be appreciated and your efforts are actually being respected. We welcome people who can and willing to share their efforts, helping yourselves and other people in need.**

**Update**: They have contacted me and apologized for this incident, but the fact it **happened** still motivated me to start my own fork.

## Downloads
* [Download APK directly](https://github.com/ClassicOldSong/moonlight-android/releases)
* [Use Obtainium](https://apps.obtainium.imranr.dev/redirect?r=obtainium://app/%7B%22id%22%3A%22com.limelight.noir%22%2C%22url%22%3A%22https%3A%2F%2Fgithub.com%2FClassicOldSong%2Fmoonlight-android%22%2C%22author%22%3A%22ClassicOldSong%22%2C%22name%22%3A%22Artemis%22%2C%22additionalSettings%22%3A%22%7B%5C%22apkFilterRegEx%5C%22%3A%5C%22nonRoot%5C%22%2C%5C%22matchGroutToUse%5C%22%3A%5C%22%241%5C%22%2C%5C%22versionExtractionRegEx%5C%22%3A%5C%22v(.%2B)%5C%22%7D%22%7D) (recommended)

## Building
* Install Android Studio and the Android NDK
* Run ‘git submodule update --init --recursive’ from within moonlight-android/
* In moonlight-android/, create a file called ‘local.properties’. Add an ‘ndk.dir=’ property to the local.properties file and set it equal to your NDK directory.
* Build the APK using Android Studio or gradle

## Authors

* [Cameron Gutman](https://github.com/cgutman)  
* [Diego Waxemberg](https://github.com/dwaxemberg)  
* [Aaron Neyer](https://github.com/Aaronneyer)  
* [Andrew Hennessy](https://github.com/yetanothername)

Moonlight is the work of students at [Case Western](http://case.edu) and was
started as a project at [MHacks](http://mhacks.org).
