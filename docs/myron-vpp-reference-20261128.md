# VPP reference review and remaining runtime evidence

VPP stays deferred. No QCOM policy fork, permissive domain, FastRPC relabeling,
blob patch or kernel access bypass is introduced by this review. libperfmgr
also remains out of scope.

## What the reference devices actually carry

| Reference | Device integration | Public QCOM policy |
| --- | --- | --- |
| Xiaomi SM8550, Lineage 24 | Vendor VPP HIDL 2.0 service/libraries, init directories/PID file, properties | VPP reads vendor_qdsp_device; domain neverallow exempts VPP |
| OnePlus SM8750, Lineage 24 | Vendor VPP AIDL V1 service/libraries and DSP skeletons, init directories | VPP reads vendor_xdsp_device; qdsp neverallow does not exempt VPP |
| Current Myron SM8850 | AIDL VPP service; log shows read denied on fastrpc-nsp1000 labeled vendor_qdsp_device | Current SM8850 policy permits xdsp, not the observed qdsp read |

Pinned primary sources:

- [Xiaomi SM8550 proprietary-files](https://github.com/LineageOS/android_device_xiaomi_sm8550-common/blob/f9a8fe87c9334c6ca2df588aa3f1e7f25f71d8d1/proprietary-files.txt),
  [init](https://github.com/LineageOS/android_device_xiaomi_sm8550-common/blob/f9a8fe87c9334c6ca2df588aa3f1e7f25f71d8d1/init/init.qcom.rc),
  [properties](https://github.com/LineageOS/android_device_xiaomi_sm8550-common/blob/f9a8fe87c9334c6ca2df588aa3f1e7f25f71d8d1/configs/properties/odm.prop).
- [OnePlus SM8750 proprietary-files](https://github.com/LineageOS/android_device_oneplus_sm8750-common/blob/64069553f492bc26ab87053f4d963b893f6f0194/proprietary-files.txt),
  [extraction rules](https://github.com/LineageOS/android_device_oneplus_sm8750-common/blob/64069553f492bc26ab87053f4d963b893f6f0194/extract-files.py).
- [SM8550 VPP policy](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/3246964ec405f5c7f9c6aa15e7331b4de1c04bbc/qva/vendor/common/vppservice.te),
  [SM8550 domain rules](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/3246964ec405f5c7f9c6aa15e7331b4de1c04bbc/generic/vendor/common/domain.te).
- [SM8750 VPP policy](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/19dd1d9a3ce4ac8d993203edac1ec05749a8d60b/qva/vendor/common/vppservice.te),
  [SM8750 domain rules](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/19dd1d9a3ce4ac8d993203edac1ec05749a8d60b/generic/vendor/common/domain.te).
- [SM8850 VPP policy](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/520af592e4b13685e241f3f99b9b74d7a5f87e21/qva/vendor/common/vppservice.te),
  [FastRPC labels](https://github.com/LineageOS/android_device_qcom_sepolicy_vndr/blob/520af592e4b13685e241f3f99b9b74d7a5f87e21/generic/vendor/common/file_contexts).

These reviewed device files show standard vendor-service/configuration and
existing common-policy integration, not a device-specific VPP kernel repair.
They do not prove that these other phones have no VPP runtime failures. The
SM8550 debug.media.video.vpp=false property is not proof that its service is
disabled: ro.vendor.media.video.vpp.support=true and other tuning remain.

The earlier statement that a new QCOM policy fork was necessarily required
was premature. It is true only that granting the *observed qdsp access* under
the present policy conflicts with its neverallow. First establish whether the
Myron service/FastRPC library/firmware/node combination should select that
route. If matching configuration fixes the route, a device/vendor correction
may suffice. If the intended route is indeed qdsp, review the common policy
with its neverallow; a device-only allow cannot override it. No kernel patch
is justified solely by this SELinux denial.

## Other gaps and unprivileged capture

The board-temperature sysfs bridge exists. mi_thermald contains a real writer
thread, but initialization depends on parsed virtual sensors and successfully
opening the bridge. ENODATA means no valid published sample was observed; it
does not establish that the temperature hardware itself is missing. The prior
boot-property permission correction still requires a rebuilt ROM and retest.

SPMI slave 4/13 ID reads fail at 0x104. Their nodes also occur in the older
merged DTB and have regulator/thermal users. Do not disable them or change
USID pairing just to silence an early error without runtime binding evidence.

The user cannot confirm adb root or su. Capture without either:

```sh
python3 device/xiaomi/sm8850-common/tools/collect-runtime-gaps.py --root none --bugreport
```

Run from the ROM root with one authorized Android device and adb on PATH, or
run the downloaded script from any computer with Python 3 and adb. The script
accepts --serial and --adb for explicit selection. It writes a partial-capture
ZIP and, if Android permits, a separate bugreport ZIP to the current folder.
It never roots the device unless explicitly invoked with a root option, never
changes thermal settings, and never uploads automatically. Permission-denied
results are recorded; invalid/truncated BTF output is not accepted as BTF.
Android bugreport may expose useful service/kernel summaries through dumpstate,
but it cannot guarantee access to the missing daemon stacks/configuration.
Inspect logs for personal identifiers before sharing.

Validation: six mocked-device tests cover default non-root capture, permission
denials, malformed BTF, unavailable root, explicit adb-root checking, valid
bugreport capture and bugreport failure preserving the partial archive.
Run `python3 tools/tests/test_collect_runtime_gaps.py` from this repository.
