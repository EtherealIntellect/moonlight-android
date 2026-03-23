package com.limelight.render;

import android.hardware.HardwareBuffer;

/**
 * JNI bridge for HardwareBuffer → EGLImage → GL renderbuffer binding.
 * Used by Path B (SurfaceControl front buffer) to render into a
 * HardwareBuffer via an FBO, then submit it directly to the compositor.
 */
public final class FrontBufferNative {

    static {
        try {
            System.loadLibrary("frontbuffer_jni");
        } catch (UnsatisfiedLinkError e) {
            // Will be caught by nIsAvailable() returning false
        }
    }

    /**
     * Check if all required EGL/GL extensions are available.
     */
    public static native boolean nIsAvailable();

    /**
     * Bind a HardwareBuffer to the currently bound GL_RENDERBUFFER.
     * The renderbuffer must already be bound via glBindRenderbuffer(GL_RENDERBUFFER, rbo).
     * Returns 1 on success, 0 on failure.
     */
    public static native int nBindHardwareBufferToRenderbuffer(HardwareBuffer buffer);

    /**
     * Clean up the EGLImage created by nBindHardwareBufferToRenderbuffer.
     */
    public static native void nCleanup();
}
