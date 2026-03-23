# Plan: Dual Front Buffer Paths + QCOM Tiler Optimization

## Problem
- **Mi 5s Plus (Adreno 530, API 26):** EGL front buffer works → 198ms. But missing QCOM tiler hints that Oculus SDK uses.
- **T Phone (Mali-G57, API 34):** EGL `mutable_render_buffer` gives black screen. Need alternative path.

## Solution: Three-Level Front Buffer System

The existing `frontBufferRendering` toggle stays as-is for EGL-based front buffer (works on Adreno). We add:
1. A **new** `SurfaceControl.Transaction` path that bypasses BufferQueue (API 33+, for T Phone)
2. QCOM tiler hints for Adreno GPUs (enhances existing path)

### Architecture: Runtime Auto-Selection

When `frontBufferRendering = true`, the renderer picks the best available path:

```
if (API >= 33 && HardwareBuffer.isSupported(USAGE_FRONT_BUFFER)) {
    → Path B: SurfaceControl + HardwareBuffer (T Phone)
} else if (EGL_KHR_mutable_render_buffer available) {
    → Path A: EGL single-buffer (Mi 5s Plus)
} else {
    → Normal double/triple buffered path
}
```

No separate toggle needed — one toggle, automatic best path selection.

## Implementation Steps

### Step 1: Add QCOM Tiler Hints (Path A Enhancement)

**File:** `GlUpscaleRenderer.java`

In the existing front buffer render path, wrap `drawOesToScreen()` with QCOM tiling calls:

```java
// Before draw (in render method, when frontBufferActive && isAdreno)
if (hasQcomTiling) {
    // GL_QCOM_tiled_rendering: skip tile load, we overwrite everything
    glStartTilingQCOM(0, 0, fbW, fbH, 0); // preserveMask=0
}

drawOesToScreen();

if (hasQcomTiling) {
    glEndTilingQCOM(0x1); // GL_COLOR_BUFFER_BIT0_QCOM - only resolve color
}
```

**Detection:** Check GL extension string for `GL_QCOM_tiled_rendering` during `detectGpuCapsOnce()`. Load function pointers via reflection or JNI.

**Risk:** Low. These are optional hints; if unsupported, nothing changes.
**Estimated gain:** 1-2ms on Mi 5s Plus.

### Step 2: Add SurfaceControl Front Buffer Path (Path B — New)

**New file:** `SurfaceControlFrontBuffer.java` (or inner class in GlUpscaleRenderer)

This is the big change. Instead of rendering to the EGL window surface, we:

1. **Allocate a HardwareBuffer** with front buffer + overlay hints:
   ```java
   HardwareBuffer hwBuf = HardwareBuffer.create(
       width, height, HardwareBuffer.RGBA_8888,
       1, // layers
       HardwareBuffer.USAGE_GPU_SAMPLED_IMAGE |
       HardwareBuffer.USAGE_GPU_COLOR_OUTPUT |
       HardwareBuffer.USAGE_COMPOSER_OVERLAY |
       HardwareBuffer.USAGE_FRONT_BUFFER  // API 33+
   );
   ```

2. **Create an EGLImage from the HardwareBuffer** and attach it as an FBO color attachment:
   ```java
   // EGL_ANDROID_image_native_buffer / EGL_ANDROID_get_native_client_buffer
   EGLImageKHR image = eglCreateImageKHR(display, EGL_NO_CONTEXT,
       EGL_NATIVE_BUFFER_ANDROID, hwBuf.nativeHandle, ...);
   glEGLImageTargetRenderbufferStorageOES(GL_RENDERBUFFER, image);
   // Attach to FBO
   ```

3. **Create a child SurfaceControl** under the activity's SurfaceView:
   ```java
   SurfaceControl sc = new SurfaceControl.Builder()
       .setName("moonlight-frontbuf")
       .setParent(surfaceView.getSurfaceControl()) // API 29
       .setBufferSize(width, height)
       .build();
   ```

4. **Per-frame render loop:**
   ```java
   // Blit OES texture → FBO (backed by HardwareBuffer)
   bindFBO(frontBufFBO);
   drawOesToScreen();
   glFlush(); // No fence on fast path (per GLFrontBufferedRenderer pattern)

   // Submit to compositor via SurfaceControl transaction
   SurfaceControl.Transaction txn = new SurfaceControl.Transaction();
   txn.setBuffer(sc, hwBuf);
   txn.setVisibility(sc, true);
   txn.apply();
   ```

5. **The original EGL window surface stays unused** (or hidden) while this path is active.

**Files modified:**
- `GlUpscaleRenderer.java` — add Path B init in `onSurfaceCreated`, path B render in the frame loop, cleanup in `onSurfaceDestroyed`
- `PreferenceConfiguration.java` — no changes (reuses existing `frontBufferRendering` toggle)
- `build.gradle` — may need to bump `compileSdkVersion` if not already 33+

**API guards:** All Path B code wrapped in `if (Build.VERSION.SDK_INT >= 33)` checks. The Mi 5s Plus (API 26) will never enter this path.

**Risk:** Medium. The HardwareBuffer → EGLImage → FBO → SurfaceControl chain has many moving parts. The key unknown is whether Mali-G57's gralloc accepts `USAGE_FRONT_BUFFER` allocation.

**Estimated gain:** 16-33ms on T Phone (eliminates 1-2 frames of BufferQueue latency).

### Step 3: Fallback Chain

In `onSurfaceCreated`:
```
1. Try Path B (API 33+, HardwareBuffer front buffer)
   - If HardwareBuffer.create() fails → fall through
   - If SurfaceControl setup fails → fall through
2. Try Path A (EGL mutable_render_buffer)
   - If extension missing → fall through
   - If eglSurfaceAttrib fails → fall through
3. Normal double-buffered path
```

Log which path was selected so we can see it in limelog.txt.

### Step 4: Build and Test

1. Build `assembleNonRoot_gamePerf`
2. Install on T Phone first (the one that needs Path B)
3. Check limelog for path selection
4. Human benchmark test
5. Install on Mi 5s Plus
6. Verify Path A still works with QCOM tiler hints
7. Compare benchmarks

## Key Dependencies

- `compileSdkVersion >= 33` (check current build.gradle)
- `SurfaceView.getSurfaceControl()` requires API 29 (both phones qualify)
- `HardwareBuffer.USAGE_FRONT_BUFFER` requires API 33 (T Phone only)
- `SurfaceControl.Transaction.setBuffer(sc, HardwareBuffer)` requires API 33

## What Could Go Wrong

1. **Mali gralloc rejects USAGE_FRONT_BUFFER** — allocation fails, falls back to Path A (which also fails on Mali), then normal path. No worse than today.
2. **EGLImage from HardwareBuffer doesn't work** — need `EGL_ANDROID_get_native_client_buffer` extension. Should check.
3. **SurfaceControl child layer composited as CLIENT not DEVICE** — we still bypass BufferQueue (good), but don't get HW overlay (less good). Still a net win.
4. **Frame corruption/artifacts** — single HardwareBuffer being read by display while GPU writes. Same as EGL front buffer — produces tearing, which we accept.
