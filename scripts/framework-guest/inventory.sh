check() {
    present=false
    if [ -f "/mnt/vendor/persist/$2" ] && [ ! -L "/mnt/vendor/persist/$2" ]; then present=true; fi
    /vendor/bin/setprop "vendor.fiio.check.$1" "$present"
}
check sn fiio/sn_num
check wifi wlan_mac.bin
check bt bluetooth/.bt_nv.bin
check nb fiio/bn_num
