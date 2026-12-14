#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Myron OS4 uses the open-source Sound Trigger HAL. The device tree supplies
# the primary module and both ODM and vendor resource manager configurations.
PRODUCT_PACKAGES += \
    customva_plugin \
    hotword_plugin \
    libmemunreachable.vendor \
    libsoundtriggerhal.qti \
    sva_plugin

PRODUCT_COPY_FILES += $(foreach sku,alor canoe, \
    $(LOCAL_PATH)/configs/audio/myron/audio_effects_config.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/sku_$(sku)/audio_effects_config.xml \
    $(LOCAL_PATH)/configs/audio/audio_policy_configuration.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/sku_$(sku)/audio_policy_configuration.xml)

# Sensors and always-on display. Keep gesture handling in the sensors sub-HAL
# instead of also listening for events in the fingerprint HAL.
$(call soong_config_set,xiaomi_sm8850,target,myron)
PRODUCT_PACKAGES += \
    sensor-notifier \
    sensors.xiaomi.v2

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/keylayout/uinput-xiaomi.kl:$(TARGET_COPY_OUT_ODM)/usr/keylayout/uinput-xiaomi.kl \
    $(LOCAL_PATH)/hals.conf:$(TARGET_COPY_OUT_ODM)/etc/sensors/hals.conf \
    $(LOCAL_PATH)/rootdir/etc/init.sm8850.myron.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/init.sm8850.myron.rc \
    frameworks/native/data/etc/android.hardware.sensor.proximity.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.sensor.proximity.xml

PRODUCT_ODM_PROPERTIES += \
    vendor.display.enable_cwb_notify_sensor=1

PRODUCT_VENDOR_PROPERTIES += \
    ro.vendor.sensors.xiaomi.double_tap=true \
    ro.vendor.sensors.xiaomi.single_tap=true \
    ro.vendor.sensors.xiaomi.udfps=true

# MiTEE
PRODUCT_PACKAGES += myron-mitee-probe

# AVF
PRODUCT_VENDOR_PROPERTIES += \
    ro.vendor.qtvm.auto.start=oemvm \
    vendor.xiaomi.oemvm.version=20250715

# Bluetooth
PRODUCT_PRODUCT_PROPERTIES += persist.vendor.service.bt.adv_transport=true
PRODUCT_VENDOR_PROPERTIES += persist.vendor.qti.btadvaudio.target.support.xpan=true

# KeyMint and secure element
PRODUCT_PACKAGES += \
    android.hardware.hardware_keystore_V4.xml \
    SecureElementOverlayXiaomi

# Media and Wi-Fi Display
PRODUCT_SYSTEM_PROPERTIES += debug.stagefright.c2-poolmask=2424832
PRODUCT_PACKAGES += libwfdhdcp_persist

# OS4 no longer supplies the QTI Perf HAL or the prebuilt perfd client.
PRODUCT_PACKAGES += \
    android.hardware.power-service.lineage-libperfmgr \
    libqti-perfd-client

PRODUCT_SOONG_NAMESPACES += \
    hardware/google/interfaces \
    hardware/google/pixel/pixelstats \
    hardware/google/pixel/power-libperfmgr \
    hardware/lineage/interfaces/power-libperfmgr \
    hardware/qcom-caf/common/libqti-perfd-client

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/perf/powerhint.json:$(TARGET_COPY_OUT_VENDOR)/etc/powerhint.json

# USB
PRODUCT_PACKAGES += usb_compositions.conf
