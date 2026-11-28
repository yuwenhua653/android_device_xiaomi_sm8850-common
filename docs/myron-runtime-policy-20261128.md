# Myron thermal policy follow-up

The current 6.12.118 runtime exposed two independent denials:

1. mi_thermald setting vendor.sys.thermal.bcl.boot_completed fell through to
   vendor_default_prop. Label only that exact boolean with the existing
   vendor_thermal_normal_prop, which mi_thermald already has permission to set.
2. vendor_hal_perf_default reading the thermal config directory was denied.
   Allow directory enumeration with r_dir_perms; retain the existing read-only
   file rule. This grants no configuration creation, replacement or writes.

Source checks: the property mapping is unique and exact, its type and setter
already exist, and git diff --check passes. A complete Android SELinux build,
neverallow verification and real-device validation remain required. The
property correction does not prove that board_sensor_temp now receives data.
The current QTI performance HAL remains in use; libperfmgr is not enabled.

VPP is deliberately unchanged at the user's request. Adding an allow for its
observed qdsp access would conflict with the current QCOM neverallow. This
alone does not establish that a new policy fork is required: first match the
service/FastRPC blobs and intended DSP node to the platform. See
`myron-vpp-reference-20261128.md` for the SM8550/SM8750 comparison.

Apply through this repository's lineage-24.0 history, preserving local device
changes. Use the normal ROM build after merging the common tree and the kernel
follow-up, for example from the configured Evolution X tree:

```sh
cd ~/evo
export OUT_DIR=out-myron-native
source build/envsetup.sh
lunch lineage_myron-cp2a-userdebug
m -j4 bacon
```

Boot/vendor_boot-only builds do not carry this SELinux correction. Do not mix
new kernel images with old DLKM images or assume a source review is a device
validation result.
