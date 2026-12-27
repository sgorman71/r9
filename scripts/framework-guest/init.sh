#!/bin/busybox sh
set -eu
[ "$$" = 1 ] || exit 1
export PATH=/bin
/bin/busybox --install -s /bin
trap 'poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
for mod in crc32c_generic crc16 mbcache jbd2 ext4 virtio_mmio virtio_blk; do
    insmod "/$mod.ko"
done
insmod /binder_linux.ko devices=binder,hwbinder,vndbinder
if [ -f /modules ]; then
    while read -r mod; do insmod "$mod"; done </modules
fi
sleep 1
for disk in /dev/vd?; do
    sysdisk=/sys/block/${disk##*/}
    if [ "$(cat "$sysdisk/serial" 2>/dev/null || :)" = r9lab-persistent ]; then
        [ -z "${persistent:-}" ] && [ "$(cat "$sysdisk/size")" = 2048 ] &&
            [ "$(cat "$sysdisk/ro")" = 0 ] || exit 1
        # The virtual overlay labels only vda. Fail closed if QEMU reordered it.
        [ "$disk" = /dev/vda ] || exit 1
        persistent=1
        continue
    fi
    label=$(dd if="$disk" bs=1 skip=1144 count=16 2>/dev/null | tr -d '\000')
    case "$label" in
        system) mount -t ext4 -o ro "$disk" /new ;;
        vendor) vendor=$disk ;;
        system_ext) system_ext=$disk ;;
        product) product=$disk ;;
        lab) lab=$disk ;;
        *) exit 1 ;;
    esac
done
mount -t ext4 -o ro "$vendor" /new/vendor
mount -t ext4 -o ro "$product" /new/product
mount -t ext4 -o ro "$system_ext" /new/system_ext
mount -t ext4 -o ro "$lab" /new/debug_ramdisk
mount -o bind /new/debug_ramdisk/init.environ.rc /new/init.environ.rc
mount -o bind /new/debug_ramdisk/fstab.default /new/vendor/etc/fstab.default
if [ -f /new/debug_ramdisk/init.rc ]; then
    if [ -f /new/debug_ramdisk/surfaceflinger.rc ]; then
        if grep -q 'setprop sys.use_memfd true' /new/debug_ramdisk/init.rc; then
            if [ -f /new/debug_ramdisk/vendor_sepolicy.cil ]; then
                mount -o bind /new/debug_ramdisk/vendor_sepolicy.cil /new/vendor/etc/selinux/vendor_sepolicy.cil
                if [ -f /new/debug_ramdisk/numservice.sh ]; then
                    mount -o bind /new/debug_ramdisk/numservice.sh /new/system/bin/numservice.sh
                    mount -o bind /new/debug_ramdisk/r9-factory-probe /new/vendor/bin/r9-factory-probe
                    mount -o bind /new/debug_ramdisk/plat_property_contexts /new/system/etc/selinux/plat_property_contexts
                    mount -o bind /new/debug_ramdisk/vendor_property_contexts /new/vendor/etc/selinux/vendor_property_contexts
                    if [ -f /new/debug_ramdisk/audioserver.rc ]; then
                        mount -o bind /new/debug_ramdisk/audioserver.rc /new/system/etc/init/audioserver.rc
                        mount -o bind /new/debug_ramdisk/hw /new/system/lib64/hw
                        mount -o bind /new/debug_ramdisk/libaudiohal@6.0.so /new/system/lib64/libaudiohal@6.0.so
                        if [ -f /new/debug_ramdisk/virtual ]; then
                            mount -o bind /new/debug_ramdisk/virtual /new/system/bin/surfaceflinger
                            [ -n "${persistent:-}" ] || exit 1
                            mount -o bind /new/debug_ramdisk/vendor_file_contexts /new/vendor/etc/selinux/vendor_file_contexts
                            mount -o bind /new/debug_ramdisk/ueventd.rc /new/system/etc/ueventd.rc
                            mount -o bind /new/debug_ramdisk/device.xml /new/vendor/etc/vintf/manifest.xml
                            mount -o bind /new/debug_ramdisk/boot.xml /new/vendor/etc/vintf/manifest/android.hardware.boot@1.1.xml
                            mount -o bind /new/debug_ramdisk/boot.rc /new/vendor/etc/init/android.hardware.boot@1.1-service.rc
                            if [ -f /new/debug_ramdisk/keymint.rc ]; then
                                mount -o bind /new/debug_ramdisk/keymint.rc /new/vendor/etc/init/android.hardware.keymaster@4.0-service-qti.rc
                            fi
                            if [ -f /new/debug_ramdisk/libjnigraphics.so ]; then
                                mount -o bind /new/debug_ramdisk/framework.jar /new/system/framework/framework.jar
                                mount -o bind /new/debug_ramdisk/libjnigraphics.so /new/system/lib64/libjnigraphics.so
                            fi
                            echo 'R9LAB disposable persistent block ready'
                            if [ -f /new/debug_ramdisk/pcm-tap.so ]; then
                                mount -o bind /new/debug_ramdisk/pcm-tap.so /new/vendor/lib/hw/audio.primary.sdm660.so
                                if [ -f /new/debug_ramdisk/hw/music.sh ]; then
                                    mount -o bind /new/debug_ramdisk/gate.rc /new/vendor/etc/init/android.hardware.gatekeeper@1.0-service-qti.rc
                                    # No physical wake source exists on this virtual machine.
                                    mount -o bind /sys/power/state /sys/power/state
                                    mount -o remount,bind,ro /sys/power/state
                                    echo 'R9LAB profile=music'
                                else
                                    echo 'R9LAB profile=pcm'
                                fi
                            else
                                echo 'R9LAB profile=virtual'
                            fi
                        elif [ -f /new/debug_ramdisk/composition ]; then
                            mount -o bind /new/debug_ramdisk/composition /new/system/bin/surfaceflinger
                            echo 'R9LAB profile=composition'
                        elif [ -f /new/debug_ramdisk/display ]; then
                            mount -o bind /new/debug_ramdisk/display /new/system/bin/surfaceflinger
                            echo 'R9LAB profile=nodisplay'
                        else
                            echo 'R9LAB profile=direct'
                        fi
                    else
                        echo 'R9LAB profile=framework'
                    fi
                elif [ -f /xfrm_user.ko ]; then
                    echo 'R9LAB profile=virt'
                else
                    echo 'R9LAB profile=audio'
                fi
            elif [ -f /modules ]; then
                echo 'R9LAB profile=netfilter'
            else
                echo 'R9LAB profile=memfd'
            fi
        else
            echo 'R9LAB profile=headless'
        fi
        mount -o bind /new/debug_ramdisk/surfaceflinger.rc /new/system/etc/init/surfaceflinger.rc
        for cfg in android.hardware.graphics.composer@2.1-service.rc vendor.qti.hardware.display.allocator-service.rc; do
            mount -o bind "/new/debug_ramdisk/$cfg" "/new/vendor/etc/init/$cfg"
        done
    else
        echo 'R9LAB profile=single'
    fi
    mount -o bind /new/debug_ramdisk/build.prop /new/vendor/build.prop
    mount -o bind /new/debug_ramdisk/init.rc /new/system/etc/init/hw/init.rc
else
    echo 'R9LAB profile=ab'
fi
umount /new/debug_ramdisk
for part in data metadata mnt apex linkerconfig cache; do
    mount -t tmpfs tmpfs /new/$part
done
mount -t tmpfs -o mode=0755 tmpfs /dev
mknod -m 600 /dev/kmsg c 1 11
mknod -m 666 /dev/null c 1 3
mknod -m 666 /dev/zero c 1 5
mknod -m 666 /dev/random c 1 8
mknod -m 666 /dev/urandom c 1 9
mknod -m 600 /dev/console c 5 1
mknod -m 666 /dev/ptmx c 5 2
mkdir -p /dev/socket /dev/pts /dev/block
mount -t devpts devpts /dev/pts
mount -t selinuxfs selinuxfs /sys/fs/selinux
echo "R9 LAB enforcing=$(cat /sys/fs/selinux/enforce)"
for d in proc sys dev; do mount -o move "/$d" "/new/$d"; done
export PATH=/system/bin:/vendor/bin
exec /bin/busybox switch_root /new /system/bin/init selinux_setup
