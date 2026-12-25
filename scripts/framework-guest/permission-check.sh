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
fi;
# A process attachment can precede publication of the service Binder.
if [ x$checked = x1 ]; then
    controller=$(pidof com.android.permissioncontroller);
    case $controller in
        ''|*[!0-9]*) ;;
        *)
            echo R9-BIND begin=$controller;
            timeout 30 dumpsys activity services com.android.permissioncontroller |
                grep -E 'ServiceRecord|app=|requested=|binder=|executeNesting|executing|ConnectionRecord|IntentBindRecord|AppBindRecord|ProcessRecord|lastActivity';
            echo R9-BIND end=$controller;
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
