# Sourced as part of the virtual r9permission command. Android init joins the
# command into a single line, so keep shell separators explicit.
if [ x$checked = x ] && pidof com.android.systemui >/dev/null; then
    service=com.android.permissioncontroller/.permission.service.PermissionControllerServiceImpl;
    pending=$(timeout 30 dumpsys activity services com.android.permissioncontroller | grep -F 'Pending ServiceRecord');
    case $pending in
        *' u0 '$service'}'*)
            state=$(timeout 45 dumpsys activity processes | grep -E 'OnHold .* 0:com[.]android[.]permissioncontroller/u0a|mProcessesReady=');
            case $state in
                *'OnHold '*' 0:com.android.permissioncontroller/u0a'*'mProcessesReady=true mSystemReady=true mBooted=false'*)
                    checked=1;
                    echo R9-PERMISSION held-ready;
                    package=$(timeout 15 cmd package list packages -U --user 0 com.android.permissioncontroller | grep '^package:com[.]android[.]permissioncontroller uid:');
                    case $package in
                        'package:com.android.permissioncontroller uid:'[1-9][0-9][0-9][0-9][0-9])
                            workuid=${package##*:};
                            timeout 10 cmd binder_calls_stats --enable &&
                                timeout 10 cmd binder_calls_stats --work-source-uid $workuid &&
                                echo R9-PERMISSION tracking=$workuid;
                            ;;
                    esac;
                    timeout 45 cmd activity start-activity --user 0 -a android.intent.action.MANAGE_PERMISSIONS -p com.android.permissioncontroller;
                    echo R9-PERMISSION start-status=$?;
                    ;;
            esac
            ;;
    esac;
fi;
# A process attachment can precede publication of the service Binder.
if [ x$checked = x1 ]; then
    controller=$(pidof com.android.permissioncontroller);
    case $controller in
        '')
            if [ x$missed = x1 ]; then
                missed=2;
                timeout 10 dumpsys power | grep -E 'mWakefulness=|mBootCompleted=|mSystemReady=';
                timeout 15 dumpsys activity activities | grep -E 'permissioncontroller|mSleeping=|mBooting=|mBooted=' | head -n 12;
            elif [ x$missed = x ]; then missed=1; fi;
            ;;
        *[!0-9]*) ;;
        *)
            echo R9-BIND begin=$controller;
            timeout 30 dumpsys activity services com.android.permissioncontroller |
                grep -E 'ServiceRecord|app=|requested=|binder=|executeNesting|executing|ConnectionRecord|IntentBindRecord|AppBindRecord|ProcessRecord|lastActivity';
            echo R9-BIND end=$controller;
            if [ x$workuid != x ]; then
                echo R9-CALLS begin=$controller uid=$workuid;
                timeout 20 dumpsys binder_calls_stats --work-source-uid $workuid |
                    grep -Ei 'runtimepermissionsversion|androidfuture|permissionmanager|isdeviceupgrading|getinstalledpackages|getpackagesholdingpermissions|summary:|call_desc|error|denial' | head -n 60;
                echo R9-CALLS end=$controller;
            fi;
            if [ x$sampled != x$controller ]; then
                sampled=$controller;
                timeout 30 dumpsys activity processes com.android.permissioncontroller |
                    grep -Ei 'permissioncontroller|pendingStart|attach|executing|mProcessesReady=';
                timeout 20 dumpsys activity service $service |
                    grep -Ei 'SERVICE |timeout|failure|exception|error|nothing matches';
            fi;
            ;;
    esac;
fi
