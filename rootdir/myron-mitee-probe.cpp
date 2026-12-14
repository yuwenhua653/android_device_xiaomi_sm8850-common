// SPDX-License-Identifier: Apache-2.0

#include <android-base/properties.h>
#include <sys/stat.h>

namespace {

constexpr char kNodes[] = "vendor.myron.mitee.nodes";

bool IsCharacterDevice(const char* path) {
    struct stat st {};
    return lstat(path, &st) == 0 && S_ISCHR(st.st_mode);
}

}  // namespace

int main() {
    // This is an availability hint for init, not a signal of TEE readiness.
    if (android::base::GetBoolProperty(kNodes, false) || !IsCharacterDevice("/dev/tee0") ||
        !IsCharacterDevice("/dev/teepriv0")) {
        return 0;
    }
    return android::base::SetProperty(kNodes, "1") ? 0 : 1;
}
