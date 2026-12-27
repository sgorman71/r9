#!/system/bin/sh
# Isolated Android guest only. The serial menu accepts fixed operations, never shell commands.
[ "$(getprop ro.boot.serialno)" = R9LAB ] || exit 1
pkg=com.fiio.music
base=/system/lib64/hw
track=$base/r9.wav
media=content://media/external_primary/audio/media
component=$pkg/.activity.SplashActivity
mark() {
    echo "R9MUSIC $*"
    log -t R9Music "$*"
}
install_music() {
    [ -f "$base/FiiOMusic.apk" ] || return 1
    mark install
    # PackageManager accepts stdin by size alone. A trailing dash is rejected.
    if [ "$1" = local ]; then
        cp "$base/FiiOMusic.apk" /data/local/tmp/FiiOMusic.apk || return 1
        timeout 900 pm install --user 0 /data/local/tmp/FiiOMusic.apk
    else
        cat "$base/FiiOMusic.apk" | timeout 900 pm install --user 0 -S 126969016
    fi
    rc=$?
    mark "install-rc=$rc"
    [ "$rc" = 0 ] || return 1
    pm path "$pkg"
    pm grant "$pkg" android.permission.READ_MEDIA_AUDIO
    mark "grant-rc=$?"
    dumpsys package "$pkg" | grep -E 'versionName=|userId=|appId=|primaryCpuAbi=|READ_MEDIA_AUDIO:'
}
publish() {
    mark publish
    timeout 120 content insert --uri "$media" --bind _display_name:s:r9.wav --bind mime_type:s:audio/wav --bind relative_path:s:Music/
    row=$(timeout 90 content query --uri "$media" --projection _id --where "_display_name='r9.wav'" | sed -n 's/^Row: [0-9]* _id=\([0-9]*\)$/\1/p' | head -1)
    if [ -n "$row" ]; then
        uri=$media/$row
        timeout 120 content write --uri "$uri" < "$track"
        mark "write-rc=$? uri=$uri"
        timeout 60 content query --uri "$uri" --projection _id:_display_name:_size
        timeout 120 content read --uri "$uri" | sha256sum
    else
        mark no-media-row
    fi
}
state() {
    ps -AZ | grep -F "$pkg"
    timeout 45 dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity|com.fiio.music' | head -12
    timeout 45 dumpsys audio | grep -E 'piid:|STREAM_MUSIC|com.fiio.music' | head -20
    timeout 45 dumpsys media_session | grep -E 'com.fiio.music|PlaybackState' | head -10
}
readback() {
    reading=$(timeout 45 cmd media_session volume --stream 3 --get)
    echo "$reading"
    actual=$(echo "$reading" | sed -n 's/^.*volume is \([0-9]*\) in range.*/\1/p')
    mark "readback=${actual:-unknown}"
}
volume() {
    mark "volume-request=$1"
    # IAudioService.setStreamVolume on the pinned Android 14 framework.
    # Attribute the call to this shell uid's actual package.
    timeout 45 service call audio 12 i32 3 i32 "$1" i32 0 s16 com.android.shell
    mark "volume-rc=$?"
    sleep 3
    readback
}
view() {
    mark "view=$1"
    timeout 90 am start --user 0 -a android.intent.action.VIEW -d "$1" -t audio/wav --grant-read-uri-permission -n "$component"
    mark "view-rc=$?"
}
launch() {
    input keyevent KEYCODE_WAKEUP
    wm dismiss-keyguard
    mark launch
    timeout 90 am start --user 0 -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "$component"
    mark "launch-rc=$?"
}
trial() {
    volume 5
    view "${uri:-file://$track}"
    sleep 25
    ps -AZ | grep -F "$pkg"
    volume 10
    if [ "$actual" = 5 ]; then
        mark volume-key-up
        input keyevent KEYCODE_VOLUME_UP
        sleep 3
        readback
    fi
    sleep 15
    state
}
ready() {
    # PackageManagerNative services the playback-capture query in createTrack.
    # Avoid starting a track while unlock-time package reconciliation is busy.
    for i in $(seq 1 30); do
        if timeout 5 pm path com.android.shell | grep -q '^package:' &&
           timeout 5 service check media.audio_flinger | grep -q ': found' &&
           timeout 5 service check audio | grep -q ': found'; then
            mark package-ready
            return 0
        fi
        sleep 10
    done
    mark readiness-timeout
    return 1
}
pair() {
    for index in 5 10; do
        volume "$index"
        ready || return 1
        mark reference
        "$base/r9pcm" || return 1
    done
}
mark ready
getprop ro.vndk.version
getenforce
df -h /data
for i in $(seq 1 60); do
    if timeout 30 cmd user is-user-unlocked 0 | grep -q '^true' ||
       timeout 45 dumpsys activity users | grep -q 'User #0: state=RUNNING_UNLOCKED'; then
        mark unlocked
        service check android.service.gatekeeper.IGateKeeperService
        # Let setup and package reconciliation finish before creating tracks.
        sleep 60
        if ready; then
            pair
            if [ -f "$base/FiiOMusic.apk" ]; then install_music local; fi
        fi
        break
    fi
    sleep 20
done
if pm path "$pkg" | grep -q '^package:'; then
    launch
    sleep 45
    state
    publish
    trial
fi
mark menu
while read -r action; do
    case "$action" in
        install) install_music ;;
        local) install_music local ;;
        package) pm path "$pkg"; dumpsys package "$pkg" | grep -E 'userId=|appId=|versionName=|READ_MEDIA_AUDIO:' ;;
        audio) timeout 45 dumpsys media.audio_flinger | grep -iE 'active tracks|track name|fiio|session id'; timeout 45 dumpsys audio | grep -E 'piid:|STREAM_MUSIC|com.fiio.music' ;;
        home) input keyevent KEYCODE_HOME ;;
        back) input keyevent KEYCODE_BACK ;;
        publish) publish ;;
        launch) launch ;;
        state) state ;;
        trial) trial ;;
        file) view "file://$track" ;;
        view) [ -n "$uri" ] && view "$uri" ;;
        low) volume 5 ;;
        high) volume 10 ;;
        up) mark volume-key-up; input keyevent KEYCODE_VOLUME_UP; readback ;;
        down) mark volume-key-down; input keyevent KEYCODE_VOLUME_DOWN; readback ;;
        raise) cmd media_session volume --stream 3 --adj raise; readback ;;
        levels) timeout 45 dumpsys audio | grep -A10 -E 'STREAM_MUSIC:|Volume group MUSIC|Volume event|volume changes' | head -60; readback ;;
        unlocked) cmd user is-user-unlocked 0; dumpsys activity users | grep 'User #0:' ;;
        appops) cmd appops get "$pkg" READ_MEDIA_AUDIO ;;
        focus) timeout 45 dumpsys window windows | grep -Ei 'fiio|CurrentFocus|FocusedApp' | head -20 ;;
        ref) am force-stop "$pkg"; readback; mark reference; "$base/r9pcm" ;;
        direct) am start -W --user 0 -a android.intent.action.VIEW -d "file://$track" -t audio/wav -n "$component" ;;
        media) timeout 60 content query --uri "$media" --projection _id:_display_name:_size | head -20 ;;
        window) timeout 45 dumpsys window windows | grep -E 'mCurrentFocus=|mFocusedApp=|mFrame=|fiio' | head -40 ;;
        get) readback ;;
        play) input keyevent KEYCODE_MEDIA_PLAY ;;
        wake) input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard ;;
        storage) ls -ld /sdcard/Music /storage/emulated/0; df -h /data; sm list-volumes ;;
        ui) timeout 120 uiautomator dump /data/local/tmp/r9.xml && sed 's/<node/\n<node/g' /data/local/tmp/r9.xml ;;
        enter) input keyevent KEYCODE_ENTER ;;
        next) input keyevent KEYCODE_TAB ;;
        tap\ *) set -- $action; case "$2:$3" in *[!0-9:]*) continue ;; esac; input tap "$2" "$3" ;;
        stop) am force-stop "$pkg" ;;
        reference) am force-stop "$pkg"; pair ;;
        gate) service check android.service.gatekeeper.IGateKeeperService; service check android.hardware.gatekeeper.IGatekeeper/default ;;
        compare) cmd media_session volume --stream 3 --set 5 --get; readback ;;
        *) continue ;;
    esac
    mark "done=$action"
done
