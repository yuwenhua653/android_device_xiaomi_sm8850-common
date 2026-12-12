# Common device configuration for the Xiaomi SM8850 family

## Supported devices

- Xiaomi 17 Pro Max (`popsicle`)
- Redmi K90 Pro Max / POCO F8 Ultra (`myron`)
- [Xiaomi 17 Ultra](https://github.com/yuwenhua653/android_device_xiaomi_nezha/tree/nazha) (`nezha`)

## Building the shared kernel

Myron and Nezha source builds include [the common kernel configuration](kernel/BoardConfigKernel.mk).
It selects `gki_defconfig`, `vendor/canoe_GKI.config` and
`vendor/$(PRODUCT_DEVICE)_GKI.config` in that order. The ordered external
module catalogs live in `kernel/xiaomi/sm8850-modules/android/<device>-native/external-modules.list`.
Keep the board's DTB and DTBO rules and partition load lists with the product.
Use separate output directories when switching devices.

## Xiaomi 17 Ultra (nezha)

The Evolution X product is `lineage_nezha`. It uses blobs from the Chinese
`OS4.0.7.0.XPACNXM` release and builds the kernel, DTBs, DTBO and modules
from source by default.

Use `lineage-24.0` for the following five shared projects.

- `device/xiaomi/sm8850-common`
- `vendor/xiaomi/sm8850-common`
- `kernel/xiaomi/sm8850`
- `kernel/xiaomi/sm8850-modules`
- `kernel/xiaomi/sm8850-devicetrees`

The [device-specific tree](https://github.com/yuwenhua653/android_device_xiaomi_nezha/tree/nazha)
uses the branch name `nazha`. The device codename is `nezha`.
Keep the matching Xiaomi hardware, vendor and MIUI Camera projects in the
ROM checkout. When extracting common blobs for this device, set
`XIAOMI_BLOB_PROFILE=nezha-stock407` for that invocation only. Leave the
variable unset for Myron. Both profiles live in `vendor/xiaomi/sm8850-common/profiles/`.
Use the updated device extraction scripts to refresh one profile at a time.
The Myron checkout requires Git LFS. The device vendor and Nezha camera
projects must import their matching profile namespaces.

Roomservice skips paths that are already listed in a manifest. After
running it, check the five shared project revisions in your manifest and
set them to `lineage-24.0` before syncing.

```sh
python3 vendor/lineage/build/tools/roomservice.py lineage_nezha true
repo manifest -o -
```

```sh
repo sync -c -j3 device/xiaomi/sm8850-common vendor/xiaomi/sm8850-common kernel/xiaomi/sm8850 kernel/xiaomi/sm8850-modules kernel/xiaomi/sm8850-devicetrees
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
