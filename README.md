# Common device configuration for the Xiaomi SM8850 family

## Supported devices

- Xiaomi 17 Pro Max (`popsicle`)
- Redmi K90 Pro Max / POCO F8 Ultra (`myron`)
- [Xiaomi 17 Ultra](https://github.com/yuwenhua653/android_device_xiaomi_nezha/tree/nazha) (`nezha`)

## Xiaomi 17 Ultra (nezha)

The Evolution X product is `lineage_nezha`. It uses blobs from the Chinese
`OS4.0.7.0.XPACNXM` release and builds the kernel, DTBs, DTBO and modules
from source by default.

Use the `nazha` branch for both device trees. The device codename remains
`nezha`. The [device dependencies](https://github.com/yuwenhua653/android_device_xiaomi_nezha/blob/nazha/evolution.dependencies)
list this tree and the three kernel repositories. Keep the matching Xiaomi
hardware, vendor and MIUI Camera projects in the ROM checkout.

On a shared SM8850 checkout, check `repo manifest -o -` before syncing.
Roomservice skips paths that are already listed in a manifest.

```sh
python3 vendor/lineage/build/tools/roomservice.py lineage_nezha true
repo sync -c -j3 device/xiaomi/sm8850-common kernel/xiaomi/sm8850 kernel/xiaomi/sm8850-modules kernel/xiaomi/sm8850-devicetrees
```

From the ROM root, use the release configured for your checkout.
The example below uses `cp2a`.

```sh
unset TARGET_FORCE_PREBUILT_KERNEL OUT_DIR_COMMON_BASE
export OUT_DIR=out_nezha_oss
source build/envsetup.sh
lunch lineage_nezha-cp2a-userdebug
m -j4 bootimage vendorbootimage dtboimage recoveryimage system_dlkmimage vendor_dlkmimage
```

Images are written to `$OUT_DIR/target/product/nezha/`. Run
`m -j4 otapackage` in the same environment to build a full OTA.

The [kernel rules](kernel/nezha) pack 12 merged base DTBs into `vendor_boot`
and two board overlays into `dtbo` in the order specified by
[dtbo.cfg](https://github.com/yuwenhua653/android_device_xiaomi_nezha/blob/nazha/configs/dtbo.cfg).
Recovery uses a separate A/B partition and the kernel from `boot`.
Both DLKM partitions use EROFS.

To reproduce the stock kernel baseline, use `device/xiaomi/nezha-kernel`
and `device/xiaomi/nezha-headers`, set `TARGET_FORCE_PREBUILT_KERNEL=true`
before lunch and choose a separate output directory. The
[stock image tools](tools/nezha) are optional for source builds.
