/* SPDX-License-Identifier: GPL-3.0-only */
/* Expected sites and guards for volatile_hstype_zve10m2_102 (ZV-E10 II 1.02).
 * Matches volatile_hstype_zve10m2_102.json; cpapp-b.bin SHA-256:
 * 99a1d5ac2f1c873cb560cdb8983c9f001fcdf3efbc1f0b68a323fbfb86f7331c
 */
#ifndef EXPECTED_SITES_VOL_HSTYPE_ZVE10M2_H
#define EXPECTED_SITES_VOL_HSTYPE_ZVE10M2_H

#define SITE_PAGE_COUNT 1U
#define SITE_COUNT 1U
#define CODE_ANCHOR_COUNT 4U
#define NVRAM_GUARD_PAGE_COUNT 1U
#define NVRAM_GUARD_COUNT 3U

struct site {
    unsigned int addr;
    unsigned int page;
    unsigned char stock[4];
    unsigned char target[4];
};

struct guard {
    unsigned int addr;
    unsigned int page;
    unsigned int len;
    unsigned char bytes[16];
};

static const unsigned int site_pages[SITE_PAGE_COUNT] = {
    0x00483000U,
};

static const struct site sites[SITE_COUNT] = {
    /* H1: HsTypeToIndex movs r1, #2 -> movs r1, #4 (4-byte aligned, .text) */
    { 0x0048399cU, 0U, { 0x02, 0x21, 0x00, 0x2c }, { 0x04, 0x21, 0x00, 0x2c } },
};

static const struct guard code_anchors[CODE_ANCHOR_COUNT] = {
    { 0x00483950U, 0U, 16U, { 0xf0, 0xb5, 0x03, 0xaf, 0x4d, 0xf8, 0x04, 0xbd, 0x0e, 0x46, 0xb9, 0x68, 0x1c, 0x46, 0x15, 0x46 } },
    { 0x0048398cU, 0U, 16U, { 0x04, 0x21, 0x0c, 0xe0, 0x01, 0x21, 0x06, 0x2d, 0x08, 0xbf, 0x02, 0x21, 0x07, 0xe0, 0x02, 0x22 } },
    { 0x004839a0U, 0U, 16U, { 0x18, 0xbf, 0x04, 0x21, 0x00, 0x28, 0x08, 0xbf, 0x11, 0x46, 0x4f, 0xf2, 0x80, 0x02, 0xc0, 0xf2 } },
    { 0x004839c4U, 0U, 16U, { 0x01, 0x28, 0x04, 0xd1, 0x48, 0x1e, 0x02, 0x28, 0x07, 0xd2, 0x03, 0x20, 0x1d, 0xe0, 0x01, 0x29 } },
};

static const unsigned int nvram_guard_pages[NVRAM_GUARD_PAGE_COUNT] = {
    0x015ff000U,
};

static const struct guard nvram_guards[NVRAM_GUARD_COUNT] = {
    { 0x015ff088U, 0U,  8U, { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0, 0, 0, 0, 0, 0, 0, 0 } },
    { 0x015ff090U, 0U,  4U, { 0x00, 0x00, 0x00, 0x00, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 } },
    { 0x015ff094U, 0U,  4U, { 0x00, 0x00, 0x00, 0x00, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 } },
};

#endif
