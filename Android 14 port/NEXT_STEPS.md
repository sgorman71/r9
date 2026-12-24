# Next bounded experiment

1. Obtain FiiO's audio 6.0 interface definitions if available. Otherwise trace both sides of openOutputStream, setMasterVolumeDac, get/setCodecParam and get/setOutputState. Record types, field order, callbacks and error paths.
2. Build a host-only mock with independent expected messages derived from the original server. Check a normal PCM stream request, wrong-ID rejection, mute, route changes, service restart and unknown gain values. Never send test transactions to the R9.
3. Trace the Android 12 index conversion, output-specific limits and mute sequencing. Identify which app and service control paths are actually active on R9.

**Stop before a ROM build** if the stream request or volume and route semantics remain ambiguous. Seek vendor documentation. A pass authorises further offline investigation only. Next check target image compatibility and recovery independently.

## R9-02 · PCM verification

Add the [PCM test](PCM_PACKING.md) to client regression checks. Resolve packed-input units before enabling that route. Retain the recovery and volume safety holds.
