# Hardware findings

All physical evidence comes from one FiiO R9. Observations were reported visually. No colorimeter was used.

## Findings that informed the driver

- A stock ADB sweep confirmed the same eight fixed presets on both zones. Values 8–15 on the knob produced a blue-green Rainbow effect. Only value 8 was checked for Rainbow on the strip.
- Changing the strip to blue left the knob red. The first successful palette experiment on 1.0.6 mapped Orange to pink on both lights through native Settings.
- The dynamic experiment preserved preset 7 as gold and changed both lights to different arbitrary colors during a single boot. See the [paired observations](../README.md#what-worked-on-hardware).
- The knob used Constantly on and the strip used Rhythm. FiiO's saved choices remained independent of temporary driver writes. The stock interface does not reliably report the current light color.

## Next measurements

Send identical colors to both zones under matched brightness and working modes. Repeat lime and warm white before adjusting any calibration. Record requested values, observed colors, firmware, zone, mode and brightness. Test slow ramps before increasing update frequency.

A successful ADB write does not establish app access. The diagnostic app must work with the USB cable disconnected, without a privileged helper. Independent zone selection and factory restoration are acceptance criteria.
