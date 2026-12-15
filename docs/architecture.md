# Lighting architecture

Both zones use the same UM800x color routine with separate state. FiiO Settings selects factory modes. [RGB Lab](../app/README.md) selects one or both zones for manual input. Artwork automation is pending.

## Encoder contract

The [root interface table](../README.md#lighting-interface) identifies both sysfs files. Write one decimal integer per command. For custom colors, validate each component as an integer in the inclusive range 0–255. Set the high byte to 1 and pack red, green and blue in descending byte order.

| Meaning | Encoded hex | Decimal text |
| --- | --- | --- |
| Factory red | 0x00000000 | 0 |
| Factory Rainbow | 0x00000008 | 8 |
| Custom black | 0x01000000 | 16777216 |
| Custom #123456 | 0x01123456 | 17970262 |
| Custom white | 0x01FFFFFF | 33554431 |

Only the dynamic driver understands the tag. The OS version alone cannot identify that driver. RGB Lab checks the model and build, then asks the user to visually confirm a pink knob test before allowing general RGB writes. Standard presets remain available without that test.

## Driver and simulation

Each implementation ([Android 10](../kernel/android-10/rgb.s), [Android 12](../kernel/android-12/rgb.s)) routes tagged values around the preset lookup. Untagged values retain the original signed input check and Rainbow fallback. Only indices 0–7 access the stock table. The hardware routine sends a start packet followed by red, green and blue, preserving 80, 30 and 30 delay calls between transfers.

The [shared simulator](../tests/simulator.py) decodes the actual image, models the color path and checks send arguments and wait counts. Its mocked calls invalidate scratch registers used by this path. The simulator does not establish timing, electrical behavior or performance.

## Ownership

Last writer wins. In the planned automation, a track change triggers a write only for enabled zones. A subsequent FiiO command may override it. Disabling automation stops future writes. Investigate actual conflicts before adding background behavior.
