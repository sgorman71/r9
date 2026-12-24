from loguru import logger
logger.remove()
from androguard.core.dex import DEX
import zipfile
for app in ['SystemUI','Settings']:
    with zipfile.ZipFile('scratch/system_ext/priv-app/'+app+'/'+app+'.apk') as z:
        d=DEX(z.read('classes.dex'))
    for cl in d.get_classes():
        if not any(n in cl.get_name() for n in ['OutputModeVolumeControler;', 'GainSettingTile;', 'LineSettingTile;', 'BalSettingTile;', 'GainPreferenceController;']):continue
        for m in cl.get_methods():
            if not m.get_code():continue
            if m.get_name() in ('changeGainValue','setOutputType','setCurrentOutputModeGain','getCurrentOutputModeGain','changeOutputMode','setOutputMode'):
                print(cl.get_name(),m.get_name(),m.get_descriptor(),flush=True)
                for off,i in m.get_instructions_idx():print(hex(off),i.get_name(),i.get_output())
