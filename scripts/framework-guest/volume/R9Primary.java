package com.android.server.audio;

import android.os.HwBinder;
import android.os.HwParcel;
import android.os.IHwBinder;
import android.os.RemoteException;

/** Android 14 hidden HIDL APIs. Only invoked after an independent physical interlock. */
final class R9Primary implements R9VolumeSession.Primary {
    private static final String FACTORY = "android.hardware.audio@6.0::IDevicesFactory";
    private static final String DEVICE = "android.hardware.audio@6.0::IDevice";
    private final IHwBinder.DeathRecipient death;
    private IHwBinder primary;

    R9Primary(Runnable invalidate) {
        death = cookie -> invalidate.run();
    }

    private IHwBinder open() throws RemoteException {
        IHwBinder factory = HwBinder.getService(FACTORY, "default", false);
        if (factory == null) return null;
        HwParcel request = new HwParcel();
        HwParcel reply = new HwParcel();
        try {
            request.writeInterfaceToken(FACTORY);
            factory.transact(2, request, reply, 0); // openPrimaryDevice
            reply.verifySuccess();
            if (reply.readInt32() != 0) return null;
            IHwBinder device = reply.readStrongBinder();
            return device != null && device.linkToDeath(death, 0) ? device : null;
        } finally {
            request.releaseTemporaryStorage();
            reply.release();
        }
    }

    @Override public int transact(int code, int argument) {
        if (!((code == 2 && argument >= 0 && argument <= 1200 && argument % 10 == 0)
                || (code == 3 && argument == 2)
                || (code == 4 && (argument == 2 || argument == 4)))) return -1;
        // Never resolve a replacement during a nonzero write or a failed session.
        try {
            if (primary == null && code == 2 && argument == 0) primary = open();
            if (primary == null) return -1;
            HwParcel request = new HwParcel();
            HwParcel reply = new HwParcel();
            try {
                request.writeInterfaceToken(DEVICE);
                request.writeInt32(argument);
                if (code == 3) {
                    request.writeInt32(0);
                    request.writeInt32(0);
                    request.writeInt32(0);
                }
                primary.transact(code, request, reply, 0);
                reply.verifySuccess();
                if (reply.readInt32() != 0) return -1;
                if (code != 4) return 0;
                int value = reply.readInt32();
                return reply.readInt32() == 0 && reply.readInt32() == 0 ? value : -1;
            } finally {
                request.releaseTemporaryStorage();
                reply.release();
            }
        } catch (RemoteException | RuntimeException e) {
            return -1;
        }
    }
}
