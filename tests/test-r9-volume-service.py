"""Host JNI integration with private test doubles for Android's hidden APIs."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STUBS = {
    "os/SystemClock": """
public class SystemClock {
    public static long now = 10;
    public static long uptimeMillis(){return now;}
}""",
    "os/Handler": "public class Handler { public boolean post(Runnable r){r.run();return true;} }",
    "os/UEventObserver": """
public abstract class UEventObserver {
    public static UEventObserver current;
    public static class UEvent extends java.util.HashMap<String,String> {
        private static final long serialVersionUID = 1;
        public String get(String key){return super.get(key);}
    }
    public abstract void onUEvent(UEvent e);
    public void startObserving(String match){current=this;}
}""",
    "view/KeyEvent": """
public class KeyEvent {
    public static final int KEYCODE_VOLUME_UP=24, KEYCODE_VOLUME_DOWN=25;
    public int getKeyCode(){return 24;}
    public int getScanCode(){return 115;}
    public int getDeviceId(){return 7;}
    public int getAction(){return 0;}
    public boolean isCanceled(){return false;}
    public int getRepeatCount(){return 0;}
    public long getEventTime(){return 1;}
}""",
    "os/RemoteException": """
public class RemoteException extends Exception {private static final long serialVersionUID = 1;}""",
    "os/HwBinder": """
public class HwBinder {
    public static IHwBinder factory;
    public static IHwBinder getService(String name,String instance,boolean retry) throws RemoteException {
        assert name.equals("android.hardware.audio@6.0::IDevicesFactory");
        assert instance.equals("default") && !retry;
        return factory;
    }
}""",
    "os/IHwBinder": """
public interface IHwBinder {
    interface DeathRecipient {void serviceDied(long cookie);}
    default boolean linkToDeath(DeathRecipient recipient,long cookie){return true;}
    void transact(int op,HwParcel in,HwParcel out,int flags) throws RemoteException;
}""",
    "os/HwParcel": """
public class HwParcel {
    public String token;
    public IHwBinder device;
    public boolean fail;
    public final java.util.ArrayDeque<Integer> data=new java.util.ArrayDeque<>();
    public void writeInterfaceToken(String iface){token=iface;}
    public void writeInt32(int arg){data.add(arg);}
    public int readInt32(){return data.remove();}
    public IHwBinder readStrongBinder(){return device;}
    public void verifySuccess() throws RemoteException {if(fail)throw new RemoteException();}
    public void releaseTemporaryStorage(){}
    public void release(){}
}""",
}


def run(stage, work):
    java = Path(os.environ["JAVA_HOME"])
    host = "darwin" if sys.platform == "darwin" else "linux"
    lib = "libr9volume.dylib" if host == "darwin" else "libr9volume.so"
    native = stage / "services/r9volume"
    src = stage / "services/core/java/com/android/server/audio"
    subprocess.run(["clang", "-Wall", "-Wextra", "-Werror", "-std=c11", "-shared", "-fPIC",
                    "-I", java / "include", "-I", java / "include" / host,
                    native / "volume-jni.c", "-o", work / lib], check=True)
    sources = []
    for name, stub in STUBS.items():
        folder, cls = name.split("/")
        path = work / (cls + ".java")
        path.write_text(f"package android.{folder};\n" + stub)
        sources.append(path)
    subprocess.run([java / "bin/javac", "-Xlint:all", "-Werror", "-d", work, *sources,
                    *sorted(src.glob("R9*.java")), ROOT / "tests/volume/R9ServiceTest.java"],
                   check=True)
    subprocess.run([java / "bin/java", "-Xcheck:jni", "-ea", f"-Djava.library.path={work}",
                    "-cp", work, "com.android.server.audio.R9ServiceTest"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    with tempfile.TemporaryDirectory() as tmp:
        run(parser.parse_args().stage, Path(tmp))
