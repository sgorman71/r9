// R9 beta only. Relative to 0x4a9210. Only the builder's listed spans are copied.
// Keep PO_SEL under the stock per-mode mute code. Low bank 0x4f covers
// AMP_EN, GAIN, THX_PWR_SW, LO_SW_MUTE and PO_MUTE on both pinned DTBs.
.text
Lprobe_return:
.org 0x4a92c8-0x4a9210
    cbnz w0, Lprobe_return
    mov w0, w20
    b Lprobe_return
.org 0x4a92e4-0x4a9210
// Probe and resume. Preserve reset order. Check output latch before enabling
// directions. Regmap readback is not physical confirmation.
    stp x29, x30, [sp, #-48]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    ldr x19, [x0, #16]
    mov w20, #2
Lnext:
    mov x0, x19
    mov w1, w20
    cmp w20, #6
    csetm w2, hs
    and w2, w2, #255
    bl Lwrite
    cbnz w0, Ldone
    cmp w20, #2
    b.ne Ladvance
    mov x0, x19
    mov w1, #2
    add x2, sp, #32
    bl Lread
    cbnz w0, Ldone
    ldr w8, [sp, #32]
    mov w0, #-5
    cbnz w8, Ldone
Ladvance:
    add w20, w20, #1
    cmp w20, #8
    b.lo Lnext
    mov x0, x19
    mov w1, #17
    mov w2, #16
    bl Lwrite
Ldone:
    ldp x19, x20, [sp, #16]
    ldp x29, x30, [sp], #48
    ret
.org 0x4a9470-0x4a9210
// direction_input. Never float guarded pins. x0 is gpiochip data.
    cmp w19, #16
    b.hs Linvalid
    mov w8, #1
    lsl w2, w8, w19
    mov w9, #0x4f
    tst w2, w9
    b.ne Ldeny
    ldr x0, [x0, #16]
    mov w1, #4
    add w1, w1, w19, lsr #3
    and w9, w19, #7
    lsl w2, w8, w9
    mov w3, w2
    mov x4, xzr
    mov w5, wzr
    mov w6, #1
    bl Lupdate
    b Lin_end
Ldeny:
    mov w0, #-1
    b Lin_end
Linvalid:
    mov w0, #-22
    b Lin_end
.org 0x4a94d4-0x4a9210
Lin_end:
.org 0x4a94ec-0x4a9210
    nop
.org 0x4a9574-0x4a9210
// direction_output. Set latch before direction. Propagate either failure.
    mov x21, x0
    mov w1, w20
    mov w2, w19
    bl Llatch
    cbnz w0, Lout_end
    ldr x0, [x21, #16]
    mov w1, #4
    add w1, w1, w20, lsr #3
    and w8, w20, #7
    mov w2, #1
    lsl w2, w2, w8
    mov w3, wzr
    mov x4, xzr
    mov w5, wzr
    mov w6, #1
    bl Lupdate
    b Lout_end
.org 0x4a95e8-0x4a9210
Lout_end:
.org 0x4a9600-0x4a9210
    nop
.org 0x4a974c-0x4a9210
Llatch:
.org 0x4a9794-0x4a9210
// Both .set and .direction_output converge here. Force the write under
// regmap's lock and never synthesize a bank byte from an unchecked read.
    cmp w1, #16
    b.hs Lbad
    mov w8, #0x4f
    cmp w1, #8
    csel w8, w8, wzr, lo
    and w9, w1, #7
    mov w10, #1
    lsl w9, w10, w9
    cmp w2, #0
    csel w3, wzr, w9, eq
    bic w3, w3, w8
    orr w2, w9, w8
    mov w10, #2
    add w1, w10, w1, lsr #3
    ldr x0, [x0, #16]
    mov x4, xzr
    mov w5, wzr
    mov w6, #1
    bl Lupdate
    b Llatch_end
Lbad:
    mov w0, #-22
.org 0x4a97e8-0x4a9210
Llatch_end:
.org 0x74f590-0x4a9210
Lwrite:
.org 0x750044-0x4a9210
Lupdate:
.org 0x7507ac-0x4a9210
Lread:
    nop
