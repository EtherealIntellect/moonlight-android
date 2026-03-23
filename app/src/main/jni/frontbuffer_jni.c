/**
 * frontbuffer_jni.c — JNI bridge for HardwareBuffer → EGLImage → GL renderbuffer
 *
 * Uses dlsym to load all functions at runtime so we can compile for API 21
 * but run on API 26+ (HardwareBuffer) / API 33+ (USAGE_FRONT_BUFFER).
 */

#include <jni.h>
#include <android/log.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <GLES2/gl2ext.h>
#include <dlfcn.h>
#include <stdint.h>

#define TAG "FrontBufferJNI"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, TAG, __VA_ARGS__)
#define LOGW(...) __android_log_print(ANDROID_LOG_WARN, TAG, __VA_ARGS__)

// Opaque AHardwareBuffer type (we never dereference it, just pass pointers)
typedef struct AHardwareBuffer AHardwareBuffer;

// Function pointer types
typedef AHardwareBuffer* (*PFN_AHardwareBuffer_fromHardwareBuffer)(JNIEnv*, jobject);
typedef EGLClientBuffer (EGLAPIENTRYP PFN_eglGetNativeClientBufferANDROID)(const AHardwareBuffer*);
typedef EGLImageKHR (EGLAPIENTRYP PFN_eglCreateImageKHR)(EGLDisplay, EGLContext, EGLenum, EGLClientBuffer, const EGLint*);
typedef EGLBoolean (EGLAPIENTRYP PFN_eglDestroyImageKHR)(EGLDisplay, EGLImageKHR);
typedef void (GL_APIENTRYP PFN_glEGLImageTargetRenderbufferStorageOES)(GLenum, GLeglImageOES);

static PFN_AHardwareBuffer_fromHardwareBuffer s_fromHWB = NULL;
static PFN_eglGetNativeClientBufferANDROID s_getNativeClient = NULL;
static PFN_eglCreateImageKHR s_createImage = NULL;
static PFN_eglDestroyImageKHR s_destroyImage = NULL;
static PFN_glEGLImageTargetRenderbufferStorageOES s_imageTargetRBO = NULL;

static int s_initialized = 0;
static EGLImageKHR s_currentImage = EGL_NO_IMAGE_KHR;

static int init_functions() {
    if (s_initialized) return s_initialized > 0 ? 1 : 0;

    // Load AHardwareBuffer_fromHardwareBuffer from libandroid.so
    void *libandroid = dlopen("libandroid.so", RTLD_LAZY);
    if (libandroid) {
        s_fromHWB = (PFN_AHardwareBuffer_fromHardwareBuffer)
                dlsym(libandroid, "AHardwareBuffer_fromHardwareBuffer");
    }
    if (!s_fromHWB) {
        LOGW("AHardwareBuffer_fromHardwareBuffer not available (API < 26?)");
        s_initialized = -1;
        return 0;
    }

    // Load EGL extension functions
    s_getNativeClient = (PFN_eglGetNativeClientBufferANDROID)
            eglGetProcAddress("eglGetNativeClientBufferANDROID");
    s_createImage = (PFN_eglCreateImageKHR)
            eglGetProcAddress("eglCreateImageKHR");
    s_destroyImage = (PFN_eglDestroyImageKHR)
            eglGetProcAddress("eglDestroyImageKHR");
    s_imageTargetRBO = (PFN_glEGLImageTargetRenderbufferStorageOES)
            eglGetProcAddress("glEGLImageTargetRenderbufferStorageOES");

    if (!s_getNativeClient || !s_createImage || !s_destroyImage || !s_imageTargetRBO) {
        LOGW("Missing EGL/GL extension: getNative=%p createImage=%p destroyImage=%p imageTarget=%p",
             s_getNativeClient, s_createImage, s_destroyImage, s_imageTargetRBO);
        s_initialized = -1;
        return 0;
    }

    LOGI("All functions loaded successfully");
    s_initialized = 1;
    return 1;
}

JNIEXPORT jint JNICALL
Java_com_limelight_render_FrontBufferNative_nBindHardwareBufferToRenderbuffer(
        JNIEnv *env, jclass clazz, jobject hardwareBuffer) {

    if (!init_functions()) return 0;

    // Convert Java HardwareBuffer → AHardwareBuffer*
    AHardwareBuffer *ahb = s_fromHWB(env, hardwareBuffer);
    if (!ahb) {
        LOGW("fromHardwareBuffer returned null");
        return 0;
    }
    LOGI("Got AHardwareBuffer: %p", ahb);

    // AHardwareBuffer → EGLClientBuffer
    EGLClientBuffer clientBuf = s_getNativeClient(ahb);
    if (!clientBuf) {
        LOGW("eglGetNativeClientBufferANDROID failed");
        return 0;
    }
    LOGI("Got EGLClientBuffer: %p", clientBuf);

    // EGLClientBuffer → EGLImage
    EGLDisplay display = eglGetCurrentDisplay();
    if (display == EGL_NO_DISPLAY) {
        LOGW("No current EGL display");
        return 0;
    }

    if (s_currentImage != EGL_NO_IMAGE_KHR) {
        s_destroyImage(display, s_currentImage);
        s_currentImage = EGL_NO_IMAGE_KHR;
    }

    EGLint attrs[] = { EGL_NONE };
    s_currentImage = s_createImage(display, EGL_NO_CONTEXT,
            0x3140 /* EGL_NATIVE_BUFFER_ANDROID */, clientBuf, attrs);
    if (s_currentImage == EGL_NO_IMAGE_KHR) {
        LOGW("eglCreateImageKHR failed, error=0x%x", eglGetError());
        return 0;
    }
    LOGI("Created EGLImage: %p", s_currentImage);

    // EGLImage → currently bound renderbuffer
    s_imageTargetRBO(GL_RENDERBUFFER, (GLeglImageOES)s_currentImage);
    GLenum err = glGetError();
    if (err != GL_NO_ERROR) {
        LOGW("glEGLImageTargetRenderbufferStorageOES failed, GL error=0x%x", err);
        s_destroyImage(display, s_currentImage);
        s_currentImage = EGL_NO_IMAGE_KHR;
        return 0;
    }

    LOGI("HardwareBuffer → EGLImage → Renderbuffer: SUCCESS");
    return 1;
}

JNIEXPORT void JNICALL
Java_com_limelight_render_FrontBufferNative_nCleanup(JNIEnv *env, jclass clazz) {
    if (s_currentImage != EGL_NO_IMAGE_KHR && s_destroyImage) {
        EGLDisplay display = eglGetCurrentDisplay();
        if (display != EGL_NO_DISPLAY) {
            s_destroyImage(display, s_currentImage);
        }
        s_currentImage = EGL_NO_IMAGE_KHR;
    }
    LOGI("Cleanup complete");
}

JNIEXPORT jboolean JNICALL
Java_com_limelight_render_FrontBufferNative_nIsAvailable(JNIEnv *env, jclass clazz) {
    return (jboolean)(init_functions() ? JNI_TRUE : JNI_FALSE);
}
