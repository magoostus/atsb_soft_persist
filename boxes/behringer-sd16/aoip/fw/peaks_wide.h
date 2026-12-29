/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The peaks of a box with 32 inputs and 16 outputs (audio_s32.v), for the main file of each of them: include it once. The gateware shows 24 of the 48 at a time, channels 0 to 23 or 24 to 47;
 * AUD_PEAK_SEL chooses, and is only written when the other half is wanted. */
uint32_t peaks_take(unsigned ch)
{
    static uint8_t high;
    if (high != (ch >= 24)) { high = ch >= 24; aud_write(AUD_PEAK_SEL, high ? AUD_PEAKS_HIGH : 0); }
    return aud_read(8 + ch % 24) & 0xffffff;
}
