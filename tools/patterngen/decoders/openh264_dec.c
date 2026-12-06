/*
 * Minimal H.264 Annex-B -> raw I420 decoder built on Cisco's openh264.
 * Used by Check 2 as a decoder independent of FFmpeg.
 *
 * Usage: openh264_dec input.h264 > output.yuv
 * Build: cc -O2 -o openh264_dec openh264_dec.c -lopenh264
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wels/codec_api.h>

static unsigned char *read_all(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(2); }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    unsigned char *buf = malloc((size_t)n + 4);
    if (!buf || fread(buf, 1, (size_t)n, f) != (size_t)n) { fprintf(stderr, "read error\n"); exit(2); }
    fclose(f);
    memset(buf + n, 0, 4);
    *len = (size_t)n;
    return buf;
}

static long frames_out = 0;

static void write_frame(unsigned char *planes[3], const SBufferInfo *info) {
    int w = info->UsrData.sSystemBuffer.iWidth;
    int h = info->UsrData.sSystemBuffer.iHeight;
    int sy = info->UsrData.sSystemBuffer.iStride[0];
    int sc = info->UsrData.sSystemBuffer.iStride[1];
    for (int y = 0; y < h; y++) fwrite(planes[0] + (size_t)y * sy, 1, (size_t)w, stdout);
    for (int p = 1; p < 3; p++)
        for (int y = 0; y < h / 2; y++) fwrite(planes[p] + (size_t)y * sc, 1, (size_t)w / 2, stdout);
    frames_out++;
}

/* Find the next Annex-B start code at or after pos; returns len if none. */
static size_t next_start(const unsigned char *b, size_t len, size_t pos) {
    for (size_t i = pos; i + 3 <= len; i++)
        if (b[i] == 0 && b[i + 1] == 0 && (b[i + 2] == 1 || (b[i + 2] == 0 && i + 3 < len && b[i + 3] == 1)))
            return i;
    return len;
}

int main(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: %s input.h264 > out.yuv\n", argv[0]); return 2; }
    size_t len;
    unsigned char *bs = read_all(argv[1], &len);

    ISVCDecoder *dec = NULL;
    if (WelsCreateDecoder(&dec) != 0 || !dec) { fprintf(stderr, "cannot create decoder\n"); return 2; }
    SDecodingParam param;
    memset(&param, 0, sizeof(param));
    param.sVideoProperty.eVideoBsType = VIDEO_BITSTREAM_AVC;
    param.eEcActiveIdc = ERROR_CON_DISABLE;
    if ((*dec)->Initialize(dec, &param) != 0) { fprintf(stderr, "cannot init decoder\n"); return 2; }

    unsigned char *planes[3];
    SBufferInfo info;
    size_t pos = next_start(bs, len, 0);
    while (pos < len) {
        size_t nxt = next_start(bs, len, pos + 3);
        memset(&info, 0, sizeof(info));
        DECODING_STATE st = (*dec)->DecodeFrameNoDelay(dec, bs + pos, (int)(nxt - pos), planes, &info);
        if (st != dsErrorFree) { fprintf(stderr, "decode error 0x%x at byte %zu\n", st, pos); return 1; }
        if (info.iBufferStatus == 1) write_frame(planes, &info);
        pos = nxt;
    }
    /* Flush any remaining frame. */
    int end = 1;
    (*dec)->SetOption(dec, DECODER_OPTION_END_OF_STREAM, &end);
    memset(&info, 0, sizeof(info));
    (*dec)->FlushFrame(dec, planes, &info);
    if (info.iBufferStatus == 1) write_frame(planes, &info);

    (*dec)->Uninitialize(dec);
    WelsDestroyDecoder(dec);
    free(bs);
    fprintf(stderr, "openh264_dec: %ld frames\n", frames_out);
    return 0;
}
