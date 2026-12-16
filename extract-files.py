#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2026 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import os
from pathlib import Path

from extract_utils.fixups_blob import (
    BlobFixupCtx,
    File,
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixup_remove,
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

def apply_binary_patches(
    file_path: str,
    patches: list[tuple[int, bytes, bytes]],
):
    with open(file_path, 'rb+') as f:
        content = bytearray(f.read())
        if all(content[o:o + 4] == old for o, old, _ in patches):
            for o, _, new in patches:
                content[o:o + 4] = new
            f.seek(0)
            f.write(content)


def blob_fixup_misoundfx_close_deadlock(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    # EffectMiSound::command(STOP) enters DRAINING via startDraining() without
    # setting EffectThread::mStop, and EffectImpl::close() calls notifyEventFlag()
    # before destroyThread(). If the worker wakes before destroyThread() sets
    # mStop/mExit, threadLoop() re-enters EventFlag::wait() and deadlocks
    # pthread_join(). Call stopThread() before notifyEventFlag() in close().
    patches = [
        # Skip LOG(INFO) in RETURN_OK_IF(mState == State::INIT) to reuse 0x76040
        (0x75EDC, b'\x21\xfd\xff\xb0', b'\x05\x00\x00\x14'),  # b 0x75ef0
        (0x75F38, b'\x81\xe6\x40\xb9', b'\x42\x00\x00\x14'),  # b 0x76040
        (0x76040, b'\xa4\x41\x00\x94', b'\x80\x42\x01\x91'),  # add x0, x20, #0x50
        (0x76044, b'\xf5\x03\x00\xaa', b'\x8d\x42\x00\x94'),  # bl EffectThread::stopThread@plt
        (0x76048, b'\x17\x00\x40\xb9', b'\x81\xe6\x40\xb9'),  # ldr w1, [x20, #0xe4]
        (0x7604C, b'\x21\xfd\xff\x90', b'\xe0\x03\x14\xaa'),  # mov x0, x20
        (0x76050, b'\x21\x3c\x3b\x91', b'\x84\x42\x00\x94'),  # bl EffectImpl::notifyEventFlag@plt
        (0x76054, b'\x24\xfd\xff\x90', b'\xbc\xff\xff\x17'),  # b 0x75f44
    ]
    apply_binary_patches(file_path, patches)


namespace_imports = [
    'device/xiaomi/sm8850-common',
    'hardware/qcom-caf/sm8850',
    'hardware/qcom-caf/wlan',
    'hardware/xiaomi',
    'vendor/qcom/opensource/commonsys/display',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/qcom/opensource/dataservices',
]

def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None


# Use a fixed directory map. ExtractUtils cleans vendor_path before extracting.
PROFILE_DIRS = {
    'default': 'myron',
    'myron': 'myron',
    'nezha-stock407': 'nezha',
    'nezha-stock307': 'nezha-stock307',
}
profile = os.environ.get('XIAOMI_BLOB_PROFILE', 'myron')
if profile not in PROFILE_DIRS:
    raise ValueError(f'Unknown XIAOMI_BLOB_PROFILE: {profile!r}')

is_nezha = profile in ('nezha-stock307', 'nezha-stock407')
if is_nezha:
    lib_fixups: lib_fixups_user_type = {
        **lib_fixups,
        (
            'vendor.qti.ImsRtpService-V2-ndk',
            'vendor.qti.diaghal-V1-ndk',
            'vendor.qti.qccsyshal_aidl-V1-ndk',
            'vendor.qti.qccvndhal_aidl-V1-ndk',
        ): lib_fixup_vendor_suffix,
        (
            'libcamxcommonutils',
            'libframemaster',
            'libmialgo',
        ): lib_fixup_remove,
    }
    blob_fixups: blob_fixups_user_type = {
        'system_ext/etc/init/qspa_system.rc': blob_fixup()
            .regex_replace(r'\$\{ro\.boot\.vendor\.qspa:-default\}', 'default'),
        (
            'vendor/lib64/libVoiceSdk.so',
            'vendor/lib64/libcapiv2uvvendor.so',
            'vendor/lib64/liblistensoundmodel2vendor.so',
        ): blob_fixup()
            .replace_needed('libtensorflowlite_c.so', 'libtensorflowlite_c_vendor.so'),
        (
            'odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl',
            'odm/lib64/hw/displayfeature.default.so',
            'odm/lib64/libmiXmlParser.so',
            'vendor/bin/hw/audiohalservice.qti',
            'vendor/bin/hw/vendor.qti.hardware.display.composer-service',
            'vendor/bin/poweropt-service',
            'vendor/bin/poweropt-service',
            'vendor/bin/qsap_mpamsvc',
            'vendor/lib64/hw/libaudioeffecthal.qti.so',
            'vendor/lib64/libaodoptfeature.so',
            'vendor/lib64/libaudiocloudctrl.so',
            'vendor/lib64/libcamerapoweroptfeature.so',
            'vendor/lib64/libdemura_oem_plugin.so',
            'vendor/lib64/libgamepoweroptfeature.so',
            'vendor/lib64/liblearningmodule.so',
            'vendor/lib64/liboffscreenpoweroptfeature.so',
            'vendor/lib64/libpowercallback.so',
            'vendor/lib64/libpowercore.so',
            'vendor/lib64/libpsmoptfeature.so',
            'vendor/lib64/libsdmclient.so',
            'vendor/lib64/libstandbyfeature.so',
            'vendor/lib64/libvideooptfeature.so',
            'vendor/lib64/libxlog.so',
            'vendor/lib64/soundfx/libquasar.so',
        ): blob_fixup()
            .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
         (
           'odm/lib64/hw/displayfeature.default.so',
           'odm/lib64/libadaptivehdr.so',
           'odm/lib64/libcolortempmode.so',
           'odm/lib64/libdither.so',
           'odm/lib64/libflatmode.so',
           'odm/lib64/libhistprocess.so',
           'odm/lib64/libmiBrightness.so',
           'odm/lib64/libmiSensorCtrl.so',
           'odm/lib64/libpaperMode.so',
           'odm/lib64/librhytheyecare.so',
           'odm/lib64/libsdr2hdr.so',
           'odm/lib64/libsre.so',
           'odm/lib64/libtruetone.so',
           'odm/lib64/libvideomode.so',
         ): blob_fixup()
            .replace_needed('android.hardware.sensors-V2-ndk.so','android.hardware.sensors-V3-ndk.so'),
         (
           'odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl',
         ): blob_fixup()
            .replace_needed('android.hardware.graphics.common-V6-ndk.so','android.hardware.graphics.common-V7-ndk.so'),
        (
            'vendor/lib64/libqcodec2_core.so',
        ): blob_fixup()
            .replace_needed('android.hardware.graphics.common-V5-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
        (
            'vendor/bin/hw/vendor.qti.media.c2@1.0-service',
            'vendor/bin/hw/vendor.qti.media.c2audio@1.0-service',
        ): blob_fixup()
            .replace_needed('android.hardware.media.c2-V1-ndk.so', 'android.hardware.media.c2-V2-ndk.so'),
        (
            'vendor/lib64/libaudioserviceexampleimpl.so',
        ): blob_fixup()
            .add_needed('libaudioutils_shim.so')
            .add_needed('libbluetooth_audio_session_aidl_shim.so'),
        (
            'vendor/etc/seccomp_policy/syshealthmon.policy'
        ): blob_fixup()
            .add_line_if_missing('lseek: 1'),
        'system_ext/lib64/libwfdmmsrc_system.so': blob_fixup()
            .replace_needed('libaudioclient.so', 'libaudiobase.so'),
        'system_ext/lib64/libwfdservice.so': blob_fixup()
            .add_needed('libaudiobase.so')
            .replace_needed('android.media.audio.common.types-V4-cpp.so', 'android.media.audio.common.types-V5-cpp.so'),
        'vendor/etc/hal_uuid_map_config.xml': blob_fixup()
            .regex_replace(
                r'(\n\n)?\s*<!-- STM KEYMINT[\s\S]*?</uuid_ref_do>',
                '',
            ),
    }  # fmt: skip

    # Preserve both transformations on overlapping upstream tuple entries.
    blob_fixups['odm/lib64/hw/displayfeature.default.so'] = blob_fixup() \
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so') \
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so')
    blob_fixups['odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl'] = blob_fixup() \
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so') \
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so')

    namespace_imports.append('vendor/xiaomi/nezha')
    namespace_imports.append('device/xiaomi/nezha')
    blob_fixups['system_ext/lib64/libwfdnative.so'] = blob_fixup() \
        .add_needed('libnezha_wfd_input_shim.so')
    blob_fixups['system_ext/lib64/libwfdmmsrc_system.so'] = blob_fixup() \
        .replace_needed('libaudioclient.so', 'libaudiobase.so') \
        .add_needed('libgui_shim.so')
    lib_fixups['vendor.qti.qccvndhal_aidl-V2-ndk'] = lib_fixup_vendor_suffix
    lib_fixups['vendor.qti.hardware.wifidisplaysession_aidl-V1-ndk'] = lib_fixup_vendor_suffix

    # C2: Remove only services whose executables are absent in the exact stock407 dump.
    if profile == 'nezha-stock407':
        blob_fixups['system_ext/etc/init/wfdservice.rc'] = blob_fixup() \
            .regex_replace(r'(?ms)^service wfdservice /system_ext/bin/wfdservice\n.*?(?=^(?:service|on) |\Z)', '') \
            .regex_replace(r'(?ms)^on property:vendor\.wfdservice=(?:enable|disable)\n.*?(?=^(?:service|on) |\Z)', '')
        blob_fixups['vendor/etc/init/vendor.xiaomi.hardware.displayfeature_aidl-service.rc'] = blob_fixup() \
            .regex_replace(r'(?m)^    onrestart restart displayfeature\n', '') \
            .regex_replace(r'(?ms)^service displayfeature /vendor/bin/displayfeature\n.*?(?=^(?:service|on) |\Z)', '')

else:
    lib_fixups: lib_fixups_user_type = {
        **lib_fixups,
        (
            'vendor.qti.ImsRtpService-V2-ndk',
            'vendor.qti.diaghal-V1-ndk',
            'vendor.qti.qccsyshal_aidl-V1-ndk',
            'vendor.qti.qccvndhal_aidl-V2-ndk',
        ): lib_fixup_vendor_suffix,
        (
            'libcamxcommonutils',
            'libmialgo',
        ): lib_fixup_remove,
    }

    blob_fixups: blob_fixups_user_type = {
        'odm/etc/init/tee-supplicant.rc': blob_fixup()
            .regex_replace(r'(?m)^    chmod 0666 /dev/kmsg\n', '')
            .regex_replace(
                r'(?m)^(?:#.*\n)?on firmware_mounts_complete[ \t]*\n',
                'on property:vendor.myron.mitee.nodes=1\n',
            )
            .regex_replace(r'(?m)^    setprop vendor\.teefs_state ready\n*', ''),
        'vendor/bin/wfdhdcphalservice': blob_fixup()
            .add_needed('libwfdhdcp_persist.so'),
        # Let the declared VPP AIDL client start the service on demand.
        # Normalize both stock and previously extracted Myron copies.
        'vendor/etc/init/vppservice.rc': blob_fixup()
            .regex_replace(r'(?m)^    oneshot\n    disabled\n', '    oneshot\n')
            .regex_replace(r'(?m)^    # disabled$', '    disabled')
            .regex_replace(
                r'(?m)^on property:init\.svc\.vendor\.cdsprpcd=running\n    start vendor\.vppservice\n?',
                '',
            ),
        'system_ext/etc/init/qspa_system.rc': blob_fixup()
            .regex_replace(r'\$\{ro\.boot\.vendor\.qspa:-default\}', 'default'),
        (
            'odm/lib64/hw/displayfeature.default.so',
            'odm/lib64/libmiXmlParser.so',
            'vendor/bin/hw/audiohalservice.qti',
            'vendor/bin/hw/vendor.qti.hardware.display.composer-service',
            'vendor/lib64/hw/libaudioeffecthal.qti.so',
            'vendor/lib64/libaudiocloudctrl.so',
            'vendor/lib64/libdemura_oem_plugin.so',
            'vendor/lib64/libxlog.so',
            'vendor/lib64/soundfx/libquasar.so',
        ): blob_fixup()
            .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
        'vendor/lib64/libsdmclient.so': blob_fixup()
            .patchelf_version('0_9')
            .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
         (
           'odm/lib64/hw/displayfeature.default.so',
           'odm/lib64/libadaptivehdr.so',
           'odm/lib64/libcolortempmode.so',
           'odm/lib64/libdither.so',
           'odm/lib64/libhistprocess.so',
           'odm/lib64/libmiBrightness.so',
           'odm/lib64/libmiSensorCtrl.so',
           'odm/lib64/libpaperMode.so',
           'odm/lib64/librhytheyecare.so',
           'odm/lib64/libsdr2hdr.so',
           'odm/lib64/libsre.so',
           'odm/lib64/libtruetone.so',
           'odm/lib64/libvideomode.so',
           'odm/lib64/libdynamicelvss.so',
         ): blob_fixup()
            .replace_needed('android.hardware.sensors-V2-ndk.so','android.hardware.sensors-V3-ndk.so'),
         (
           'vendor/lib64/libdolbyui.so',
         ): blob_fixup()
            .replace_needed('android.hardware.graphics.common-V6-ndk.so','android.hardware.graphics.common-V7-ndk.so'),
        (
            'vendor/lib64/libqcodec2_core.so',
        ): blob_fixup()
            .replace_needed('android.hardware.graphics.common-V5-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
        (
            'vendor/bin/hw/vendor.qti.media.c2@1.0-service',
        ): blob_fixup()
            .replace_needed('android.hardware.media.c2-V1-ndk.so', 'android.hardware.media.c2-V2-ndk.so'),
        (
            'vendor/lib64/libaudioserviceexampleimpl.so',
        ): blob_fixup()
            .add_needed('libaudioutils_shim.so')
            .add_needed('libbluetooth_audio_session_aidl_shim.so'),
        # Myron OS4 already links libaudiobase directly.
        'system_ext/lib64/libwfdmmsrc_system.so': blob_fixup()
            .remove_needed('libaudioclient.so'),
        'system_ext/lib64/libwfdservice.so': blob_fixup()
            .add_needed('libaudiobase.so')
            .replace_needed('android.media.audio.common.types-V4-cpp.so', 'android.media.audio.common.types-V5-cpp.so'),
        'vendor/lib64/libmisoundfx_aosp_aidl_ext.so': blob_fixup()
            .call(blob_fixup_misoundfx_close_deadlock),
        (
            'vendor/etc/media_codecs_canoe_sku2.xml',
            'vendor/etc/media_codecs_canoe_sku3.xml',
            'vendor/etc/media_codecs_canoe_v2.xml',
            'vendor/etc/media_codecs_canoe_v3.xml',
        ): blob_fixup()
            .regex_replace('.*media_codecs_(google_audio|google_c2|google_telephony|google_video).*\n', ''),
        'vendor/etc/vintf/manifest/c2_manifest_vendor.xml': blob_fixup()
            .regex_replace(r'(\s*)(<name>android.hardware.media.c2</name>)(?:\s*<version>\d+</version>)?', r'\1\2\1<version>2</version>'),
    }  # fmt: skip

# BEGIN NEZHA STOCK407 PHDR REGENERATION C2
if profile == 'nezha-stock407':
    from importlib.util import spec_from_file_location, module_from_spec
    _sdm_spec = spec_from_file_location(
        'nezha_stock407_runtime_fixups', Path(__file__).with_name('stock407_runtime_fixups.py'))
    _sdm_helper = module_from_spec(_sdm_spec)
    _sdm_spec.loader.exec_module(_sdm_helper)
    _sdm_matches = []
    for _sdm_paths, _sdm_fixup in blob_fixups.items():
        if 'vendor/lib64/libsdmclient.so' in (
                (_sdm_paths,) if isinstance(_sdm_paths, str) else _sdm_paths):
            _sdm_matches.append(_sdm_fixup)
    if len(_sdm_matches) != 1:
        raise RuntimeError('C2: libsdmclient extraction rules need review')
    _sdm_matches[0].call(_sdm_helper.stock407_sdmclient_fixup, need_tmp_dir=False)
# END NEZHA STOCK407 PHDR REGENERATION C2


class CommonVendorModule(ExtractUtilsModule):
    def __init__(self, profile, **kwargs):
        super().__init__('sm8850-common', 'xiaomi', **kwargs)
        # Keep the device path and generated makefile names common to both phones.
        subdir = Path('profiles') / PROFILE_DIRS[profile]
        root = Path(self.vendor_path)
        output = root / subdir
        if output.resolve() != root.resolve() / subdir:
            raise ValueError(f'Refusing to clean an aliased vendor profile: {output}')
        self.vendor_path = str(output)
        self.vendor_rel_path = (Path(self.vendor_rel_path) / subdir).as_posix()
        self.vendor_rro_path = str(output / 'rro_overlays')
        self.staging_only = profile == 'nezha-stock307'

    def write_makefiles(self, legacy, extract_factory):
        output = Path(self.vendor_path)
        if self.staging_only:
            # Keep the archived OS3 inputs out of Soong and Kati discovery.
            (output / '.find-ignore').touch()
        super().write_makefiles(legacy, extract_factory)
        if self.staging_only:
            for name in ('Android.bp', 'Android.mk'):
                (output / name).replace(output / (name + '.in'))


module = CommonVendorModule(
    profile,
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
    skip_main_proprietary_file=is_nezha,
)

if is_nezha:
    module.add_proprietary_file(f'proprietary-files-{profile}.txt')

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
