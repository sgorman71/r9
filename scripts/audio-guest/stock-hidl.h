// Include inside namespace android in the pinned HIDL v6 implementation only.
static int r9Call(const sp<hardware::IBinder>& primary, unsigned op, unsigned arg) {
    hardware::Parcel request, reply;
    if (request.writeInterfaceToken("android.hardware.audio@6.0::IDevice") != OK
            || request.writeUint32(op == 3 ? 2 : arg) != OK) return -1;
    if (op == 3 && (request.writeUint32(arg) != OK || request.writeUint32(0) != OK
            || request.writeUint32(0) != OK)) return -1;
    if (primary->transact(op, request, &reply, 0, {}) != OK) return -1;
    int32_t value;
    if (reply.readInt32(&value) != OK || value != 0
            || reply.readInt32(&value) != OK || value != 0) return -1;
    if (op == 4) {
        int32_t extra;
        if (reply.readInt32(&value) != OK || reply.readInt32(&extra) != OK || extra
                || reply.readInt32(&extra) != OK || extra) return -1;
    }
    return reply.dataAvail() == 0 ? value : -1;
}
