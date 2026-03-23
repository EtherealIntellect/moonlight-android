# Android.frontbuffer.mk — HardwareBuffer → EGLImage JNI bridge

FRONTBUF_THIS_MK := $(abspath $(lastword $(MAKEFILE_LIST)))
FRONTBUF_DIR     := $(patsubst %/,%,$(dir $(FRONTBUF_THIS_MK)))

LOCAL_PATH := $(FRONTBUF_DIR)

include $(CLEAR_VARS)
LOCAL_MODULE := frontbuffer_jni
LOCAL_SRC_FILES := frontbuffer_jni.c
LOCAL_CFLAGS := -O3 -Wall
LOCAL_LDLIBS := -llog -lEGL -lGLESv2 -ldl
include $(BUILD_SHARED_LIBRARY)
