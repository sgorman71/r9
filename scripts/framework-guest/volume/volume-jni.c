// Private to the serialized AudioService worker. No device files or shell access.
#include <jni.h>
#include "volume.h"

typedef struct {
    JNIEnv *env;
    jobject session;
    jmethodID command;
    unsigned epoch;
} Session;

static int invoke(Session *s, unsigned code, unsigned argument) {
    JNIEnv *env = s->env;
    if ((*env)->ExceptionCheck(env)) return -1;
    jint value = (*env)->CallIntMethod(env, s->session, s->command,
                                      (jint)s->epoch, (jint)code, (jint)argument);
    return (*env)->ExceptionCheck(env) ? -1 : value;
}

static R9Route snapshot(void *context) {
    Session *s = context;
    if (invoke(s, 0, 0) != 0) return (R9Route){0};
    return (R9Route){s->epoch, R9_PO, 1, 1, 1, 1};
}

static _Bool call(void *context, unsigned code, const unsigned *args,
                  unsigned count, unsigned *out) {
    if (code == R9_GET_CODEC && out && count == 1 &&
        (*args == R9_GAIN || *args == R9_LEVEL)) {
        int read = invoke(context, code, *args);
        if (read < 0) return 0;
        *out = (unsigned)read;
        return 1;
    }
    if (code == R9_DAC && !out && count == 1 && *args <= R9_STEPS)
        return invoke(context, code, *args) == 0;
    if (code == R9_SET_CODEC && !out && count == 4 && args[0] == R9_GAIN &&
        !args[1] && !args[2] && !args[3])
        return invoke(context, code, R9_GAIN) == 0;
    return 0;
}

JNIEXPORT jint JNICALL Java_com_android_server_audio_R9VolumeSession_apply(
        JNIEnv *env, jobject self, jintArray state, jint epoch, jint delta) {
    if (!state || (*env)->GetArrayLength(env, state) != 4 || epoch <= 0) return R9_BLOCKED;
    jclass cls = (*env)->GetObjectClass(env, self);
    if (!cls) return R9_BLOCKED;
    jmethodID cmd = (*env)->GetMethodID(env, cls, "command", "(III)I");
    if (!cmd) return R9_BLOCKED;
    Session session = {env, self, cmd, (unsigned)epoch};
    R9Port port = {&session, snapshot, call};
    jint data[4];
    (*env)->GetIntArrayRegion(env, state, 0, 4, data);
    if ((*env)->ExceptionCheck(env)) return R9_BLOCKED;
    R9Volume v = {(unsigned)data[0], (unsigned)data[1], (unsigned)data[2], data[3] == 1};
    R9Result result = delta ? r9_detent(&v, port, epoch, delta) : r9_begin(&v, port, epoch);
    if ((*env)->ExceptionCheck(env)) return R9_BLOCKED;
    jint updated[] = {(jint)v.epoch, (jint)v.step, (jint)v.gain, v.ready};
    (*env)->SetIntArrayRegion(env, state, 0, 4, updated);
    return (jint)result;
}
