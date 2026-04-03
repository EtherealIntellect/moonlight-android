 Great question. Here's the implementation guide — everything someone would need to replicate this:

  ---
  How to achieve DEVICE composition (10ms) on Android with MediaTek/Mali

  The Problem

  Android's SurfaceFlinger triple-buffers everything. Every frame goes through a 3-deep buffer queue + GPU composition,
  adding ~33ms of display latency that no app-level API can reduce. This affects ALL apps equally.

  The Solution

  Bypass the BufferQueue entirely using HardwareBuffer + SurfaceControl.Transaction, and trick the HWC into using
  hardware overlay (DEVICE composition) by eliminating all transforms.

  Prerequisites

  - Android API 33+ (for SurfaceControl.Transaction.setBuffer with HardwareBuffer)
  - EGL_ANDROID_get_native_client_buffer extension (for JNI bridge)
  - EGL_KHR_image_base extension
  - NDK build support (for 3 EGL calls not available in Java)

  The Pipeline

  Normal Moonlight:
    MediaCodec → Surface → BufferQueue (3 deep) → SurfaceFlinger GPU composite → framebuffer (3 deep) → display
    Latency: ~33ms

  Our path:
    MediaCodec → SurfaceTexture → GL blit → HardwareBuffer FBO → SurfaceControl.Transaction.setBuffer() → HWC overlay →
  display
    Latency: ~10ms

  Critical Implementation Details (the stuff that took us a day to figure out)

  1. App MUST be in portrait mode
  The phone's panel is physically portrait. If your app is landscape, SurfaceFlinger applies ROT_90 to all layers.
  MediaTek's HWC cannot do rotation in overlay mode and falls back to CLIENT (GPU) composition. Force the Activity to
  portrait orientation, then rotate the video content in GL.

  2. Use Fill scaling mode
  The video (16:9) doesn't match the phone panel (9:20). Fit mode adds letterboxing via the parent SurfaceView, which
  introduces a SCALE transform. HWC can't scale in overlay mode → CLIENT fallback. Fill mode makes the SurfaceView cover
   the full screen = no SCALE = DEVICE stays.

  3. JNI bridge is required (3 functions)
  Java/Android SDK cannot create an EGLImage from a HardwareBuffer. You need native code for:
  - eglGetNativeClientBufferANDROID(AHardwareBuffer*) → EGLClientBuffer
  - eglCreateImageKHR(display, EGL_NO_CONTEXT, EGL_NATIVE_BUFFER_ANDROID, clientBuffer, attribs) → EGLImage
  - glEGLImageTargetRenderbufferStorageOES(GL_RENDERBUFFER, eglImage) → attaches to renderbuffer

  Use dlsym() to load these at runtime (they're not available at link time for API 21 minimum).

  4. HardwareBuffer usage flags
  long usage = USAGE_GPU_SAMPLED_IMAGE | USAGE_GPU_COLOR_OUTPUT | USAGE_COMPOSER_OVERLAY;
  // Do NOT add USAGE_FRONT_BUFFER — MediaTek gralloc rejects it

  5. Keep the EGL window surface current
  On Mali, switching to a pbuffer breaks EGLImage-backed renderbuffer writes. The FBO only works when the original
  window surface is current. Do NOT call eglSwapBuffers on it — just keep it as the current surface for GL context
  purposes.

  6. Skip eglSwapBuffers in the render loop
  When Path B is active, the render loop is: bind FBO → draw OES texture → glFlush →
  SurfaceControl.Transaction.setBuffer(hardwareBuffer).apply(). No eglSwapBuffers. The window surface just keeps the
  context alive.

  7. Flip Y in the vertex data
  FBOs render with OpenGL Y-origin at bottom, SurfaceControl presents with Android Y-origin at top. Swap the top/bottom
  Y values in your quad vertices.

  8. Rotate the content 90° in GL for landscape video
  Since the app is portrait but the video is landscape, rotate the UV coordinates 90° in the vertex data so the
  landscape video fills the portrait buffer correctly. The user holds the phone sideways.

  9. Touch input needs 180° flip
  With the app in portrait but held landscape, trackpad/touch input axes are inverted. Apply -deltaX, -deltaY to mouse
  move deltas when portrait front-buffer mode is active.

  10. Geometry bugs look like driver bugs
  If the SurfaceControl child layer has wrong position/size, you see black. We wasted hours concluding "Mali can't write
   to EGLImage renderbuffers" when actually the layer was 66 pixels tall. Always check dumpsys SurfaceFlinger for
  displayFrame dimensions before concluding rendering is broken.

  What does NOT work on Mali-G57

  - EGL single-buffer (EGL_KHR_mutable_render_buffer): Driver accepts the call but still double-buffers. Confirmed by
  absence of tearing.
  - USAGE_FRONT_BUFFER: Gralloc rejects the allocation.
  - Landscape DEVICE composition: ROT_90 forces CLIENT on this HWC. No workaround without root.
  - Pbuffer + EGLImage FBO: EGLImage-backed renderbuffer writes silently fail.

  What works on Adreno (Snapdragon) instead

  On Adreno GPUs (tested Adreno 530), the simpler EGL single-buffer path works:
  - EGL_KHR_mutable_render_buffer + EGL_SINGLE_BUFFER + EGL_ANDROID_front_buffer_auto_refresh
  - Bypasses SurfaceFlinger entirely — 0ms compositor overhead
  - Gives visible tearing (acceptable for streaming)
  - Skip glClear (causes black bar tearing), use glFlush not glFinish

  Verification Commands

  # Check composition type (DEVICE = win, CLIENT = lose)
  adb shell dumpsys SurfaceFlinger | grep "moonlight-frontbuf" -A 2

  # Check for SCALE/ROT transforms (any = CLIENT fallback)
  adb shell dumpsys SurfaceFlinger | grep "HWC layers" -A 20

  # Measure actual latency
  adb shell dumpsys gfxinfo com.your.package | grep percentile

  ---
  That's the complete recipe. The key insight nobody documents: the path to DEVICE composition on MediaTek is portrait +
   fill + no transforms, not any special API flag.