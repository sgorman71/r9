from loguru import logger
logger.remove()
from androguard.core.dex import DEX,HiddenApiClassDataItem
HiddenApiClassDataItem.DomapiApiFlag=int
import zipfile
d=DEX(zipfile.ZipFile('scratch/system/system/framework/framework.jar').read('classes2.dex'))
for m in d.get_class('Landroid/media/AudioSystem;').get_methods():
    if 'CodecParam' in m.get_name():
        print(m.get_name(),m.get_descriptor(),m.get_access_flags_string())
        if m.get_code():
            for off,i in m.get_instructions_idx():print(hex(off),i.get_name(),i.get_output())
