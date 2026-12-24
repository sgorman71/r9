from loguru import logger
logger.remove()
from androguard.core.dex import DEX
import zipfile
d=DEX(zipfile.ZipFile('scratch/system/system/framework/services.jar').read('classes.dex'))
for m in d.get_class('Lcom/android/server/audio/AudioService$VolumeStreamState;').get_methods():
 if m.get_name()=='setStreamVolumeIndex':
  for off,ins in m.get_instructions_idx():print(hex(off),ins.get_name(),ins.get_output())
