# Sourced as part of the virtual r9checks command. Android init joins the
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
                    timeout 45 cmd activity start-activity --user 0 -a android.intent.action.MANAGE_PERMISSIONS -p com.android.permissioncontroller;
                    echo R9-PERMISSION start-status=$?;
                    ;;
            esac
            ;;
    esac;
fi
