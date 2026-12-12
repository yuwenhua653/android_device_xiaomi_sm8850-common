# SPDX-License-Identifier: Apache-2.0

# Boot images
BOARD_BOOT_HEADER_VERSION := 4
BOARD_INIT_BOOT_HEADER_VERSION := 4
BOARD_KERNEL_PAGESIZE := 4096
BOARD_KERNEL_CMDLINE := video=vfb:640x400,bpp=32,memsize=3072000 erofs.reserved_pages=64 swinfo.fingerprint=nezha:16/OS4.0.7.0.XPACN:user bootconfig
BOARD_BOOTCONFIG := androidboot.hardware=qcom androidboot.hypervisor.protected_vm.supported=true androidboot.hypervisor.version=gunyah androidboot.load_modules_parallel=true androidboot.memcg=1 androidboot.serialconsole=0 androidboot.usbcontroller=a600000.dwc3 androidboot.vendor.qspa=true

# Kernel
ifeq ($(strip $(TARGET_FORCE_PREBUILT_KERNEL)),)
include $(COMMON_PATH)/kernel/BoardConfigKernel.mk
include $(TARGET_KERNEL_SOURCE)/android/nezha-native/BoardConfigModules.mk

# Kbuild changes directories for each module. Anchor relative outputs at the ROM root.
ifeq ($(filter /%,$(OUT_DIR)),)
override KERNEL_BUILD_OUT_PREFIX := $(abspath .)/
endif

BOARD_KERNEL_SEPARATED_DTBO := true
BOARD_DTBO_CFG := $(DEVICE_PATH)/configs/dtbo.cfg
BOARD_CUSTOM_DTBOIMG_MK := $(COMMON_PATH)/kernel/nezha/dtboimage.mk
BOARD_CUSTOM_DTBIMG_MK := $(COMMON_PATH)/kernel/nezha/dtbimage.mk
else
KERNEL_PATH := $(DEVICE_PATH)-kernel
BOARD_PREBUILT_DTBOIMAGE := $(KERNEL_PATH)/dtbo.img

# The prebuilt DTB is already concatenated into dtb.img.
BOARD_PREBUILT_DTBIMAGE_DIR :=
PRODUCT_COPY_FILES += $(KERNEL_PATH)/dtb/dtb.img:dtb.img
TARGET_NO_KERNEL_OVERRIDE := true

# Use the matching stock UAPI headers for the prebuilt kernel.
TARGET_KERNEL_SOURCE := device/xiaomi/nezha-headers
PRODUCT_COPY_FILES += $(KERNEL_PATH)/kernel:kernel

BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD := $(strip $(shell cat $(KERNEL_PATH)/vendor_ramdisk/modules.load))
BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD := $(strip $(shell cat $(KERNEL_PATH)/vendor_ramdisk/modules.load.recovery))
BOARD_VENDOR_KERNEL_MODULES_LOAD := $(strip $(shell cat $(KERNEL_PATH)/vendor_dlkm/modules.load))

# Keep the versioned system_dlkm directory from the stock image.
PRODUCT_COPY_FILES += \
    $(call find-copy-subdir-files,*,$(KERNEL_PATH)/vendor_ramdisk/,$(TARGET_COPY_OUT_VENDOR_RAMDISK)/lib/modules) \
    $(call find-copy-subdir-files,*,$(KERNEL_PATH)/vendor_dlkm/,$(TARGET_COPY_OUT_VENDOR_DLKM)/lib/modules) \
    $(call find-copy-subdir-files,*,$(KERNEL_PATH)/system_dlkm/,$(TARGET_COPY_OUT_SYSTEM_DLKM)/lib/modules)
endif
