#!/bin/busybox sh
# Only run as init inside the disposable ARM64 guest.
[ "$$" = 1 ] || exit 2
export PATH=/bin
/bin/busybox --install -s /bin
mount -t devtmpfs devtmpfs /dev
mount -t proc proc /proc
mount -t sysfs sysfs /sys
for suite in trial controls; do
    echo "SUITE=$suite"
    if [ "$suite" = trial ]; then
        images="a12 a14 fixed"
        phases="clean dirty forced"
        fixture=/isolated.gz
        inodes="11 12 20 28 31 36 44"
    else
        images="a14 fixed"
        phases=forced
        fixture=/controls.gz
        inodes=11
    fi
    for image in $images; do
        echo "===$image"
        ln -s "/$image/system" /system || poweroff -f
        export LD_LIBRARY_PATH=/system/lib64
        sha256sum /system/bin/e2fsck
        /system/bin/e2fsck -V
        for phase in $phases; do
            echo "PHASE=$phase"
            gzip -dc "$fixture" >/tmp/test || poweroff -f
            sha256sum /tmp/test
            set -- -y
            case "$phase" in
                forced) set -- -f -y ;;
                dirty) printf '\000\000' | dd of=/tmp/test bs=1 seek=1082 conv=notrunc 2>/dev/null ;;
            esac
            /system/bin/e2fsck "$@" /tmp/test
            echo "result=$?"
            /system/bin/e2fsck -fn /tmp/test
            echo "second=$?"
            for i in $inodes; do
                offset=$((34*4096+256*(i-1)+26))
                links=$(od -An -j "$offset" -N2 -tu2 /tmp/test)
                echo "inode=$i links=$links"
            done
        done
        unset LD_LIBRARY_PATH
        unlink /system || poweroff -f
    done
done
echo END-TESTS
poweroff -f
