#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the production alsd loop against an eager service that fails after its reply."""

import os
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
HEADERS = [
    "aidl/vendor/xiaomi/sensor/citsensorservice/ICitSensorService.h",
    "android/binder_manager.h",
    "log/log.h",
]

HARNESS = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <fcntl.h>
#include <memory>
#include <string>
#include <unistd.h>
#include <vector>

#define ALOGE(...) ((void)0)
#define ALOGW(...) ((void)0)
#define ALOGI(...) ((void)0)
struct Done {};
struct AIBinder {};
namespace ndk {
struct SpAIBinder {
    AIBinder *ptr;
    explicit SpAIBinder(AIBinder *p) : ptr(p) {}
};
}
static AIBinder binder;
static int lookups, sessions, frames, fdCount, brightnessCalls;
static bool dark = true;
static std::vector<long> sleeps;
static const int framesBeforeFailure[] = {1, 1, 1, 1, 1, 1, 1, 12, 1, 0};
static AIBinder *AServiceManager_checkService(const char *name) {
    assert(!std::strcmp(name, "vendor.xiaomi.sensor.citsensorservice.ICitSensorService/default"));
    if (++lookups <= 2) return nullptr;
    if (sessions == 10) throw Done{};
    ++sessions;
    frames = 0;
    return &binder;
}
struct Status {
    bool ok;
    bool isOk() const { return ok; }
    std::string getDescription() const { return "test"; }
};
namespace aidl::vendor::xiaomi::sensor::citsensorservice {
struct ICitSensorService {
    static std::shared_ptr<ICitSensorService> fromBinder(const ndk::SpAIBinder& b) {
        return b.ptr ? std::make_shared<ICitSensorService>() : nullptr;
    }
    Status setBrightness(int32_t b, int32_t *result) {
        assert(b == 75);
        ++brightnessCalls;
        *result = 0;
        return {sessions != 10};  // also exercise failure during brightness setup
    }
    Status triggerCwbDump(int32_t display, int32_t status, bool enable, int32_t *result) {
        assert(!dark && display == 0 && status == 0 && enable);
        *result = 0;
        return {frames++ < framesBeforeFailure[sessions - 1]};
    }
};
}
static int test_open(const char *path, int) {
    if (std::strstr(path, "panel1")) return -1;
    assert(!fdCount);
    ++fdCount;
    return 101;
}
static int test_close(int fd) { assert(fd == 101 && fdCount == 1); --fdCount; return 0; }
static ssize_t test_pread(int fd, char *buf, size_t n, off_t off) {
    assert(fd == 101 && fdCount == 1 && off == 0);
    return std::snprintf(buf, n, "%d", dark ? 0 : 75);
}
static int test_nanosleep(const timespec *t, timespec *) {
    long ms = 1000 * t->tv_sec + t->tv_nsec / 1000000;
    if (fdCount && dark) {
        assert(sessions == 1 && ms == 1500);
        dark = false;
    } else if (fdCount) {
        assert(ms == 300);
    } else {
        sleeps.push_back(ms);
    }
    return 0;
}
#define open test_open
#define close test_close
#define pread test_pread
#define nanosleep test_nanosleep
#define main alsd_main
#include "alsd.cpp"
#undef main

int main() {
    try { alsd_main(); }
    catch (const Done&) {
        // The last iteration opens the backlight before attempting lookup.
        assert(fdCount == 1 && brightnessCalls == 10);
        const std::vector<long> expected = {
            1500, 1500, 1500, 3000, 6000, 12000, 24000, 30000, 30000,
            1500, 3000, 6000,
        };
        assert(sleeps == expected);
        return 0;
    }
    return 1;
}
'''

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for name in HEADERS:
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
    exe = root / "reconnect"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra",
                    "-Werror", "-I", str(SOURCE), "-I", str(root), "-x", "c++", "-",
                    "-o", str(exe)], input=HARNESS, text=True, check=True)
    subprocess.run([exe], check=True, timeout=8)
print("PASS absent service, idle panel, asynchronous death, capped retries and recovery")
